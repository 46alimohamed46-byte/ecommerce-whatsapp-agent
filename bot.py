"""WhatsApp ingress for a private, allowlisted Neonize demo."""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
import logging
import os
from pathlib import Path
import re
import threading
import time

from neonize.client import NewClient
from neonize.events import ConnectedEv, MessageEv, event

from agent import StoreAgent

LOG = logging.getLogger(__name__)


def sender_phone(source, lookup_phone=None) -> str | None:
    """Pick the real phone JID, including SenderAlt on LID-addressed messages."""
    for jid in (source.Sender, source.SenderAlt, source.Chat):
        if jid.Server in {"s.whatsapp.net", "c.us"} and re.fullmatch(r"[0-9]{5,16}", jid.User):
            return jid.User
    if lookup_phone is not None:
        for jid in (source.Sender, source.Chat):
            if jid.Server == "lid" and jid.User:
                try:
                    mapped = lookup_phone(jid)
                except Exception:
                    continue
                if mapped.Server in {"s.whatsapp.net", "c.us"} and re.fullmatch(r"[0-9]{5,16}", mapped.User):
                    return mapped.User
    return None


def read_inbound(message: MessageEv, allowed: set[str], started: int, lookup_phone=None) -> tuple[str, str, str] | None:
    """Filter unapproved chats, echoes, history, edits, groups and non-text messages."""
    source = message.Info.MessageSource
    if (source.IsFromMe or source.IsGroup or source.Chat.Server not in {"s.whatsapp.net", "c.us", "lid"}
            or message.Info.Timestamp < started or message.IsEdit):
        return None
    phone = sender_phone(source, lookup_phone)
    text = (message.Message.conversation or message.Message.extendedTextMessage.text).strip()
    if not phone or phone not in allowed or not text or not message.Info.ID:
        return None
    return phone, message.Info.ID, text


def main() -> None:
    """Start receiving test messages after local WhatsApp QR pairing."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    allowed = {p.strip().removeprefix("+") for p in os.getenv("WA_ALLOWED_NUMBERS", "").split(",") if p.strip()}
    if not allowed or any(not re.fullmatch(r"[0-9]{5,16}", p) for p in allowed):
        raise SystemExit("Set WA_ALLOWED_NUMBERS to the consenting demo senders, country code + number, digits only.")
    try:
        agent = StoreAgent()
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    path = Path(os.getenv("WA_SESSION_PATH", ".whatsapp/session.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    client = NewClient(str(path))
    started = int(time.time())
    seen = OrderedDict()
    guard = threading.Lock()

    # One worker preserves arrival order and keeps the Neonize callback short.
    with ThreadPoolExecutor(max_workers=1, thread_name_prefix="store") as pool:
        limit = threading.BoundedSemaphore(24)

        @client.event(ConnectedEv)
        def on_connected(_, __):
            LOG.info("WhatsApp linked. Listening only to approved test senders.")

        def respond(active, chat, phone, text):
            try:
                active.send_message(chat, agent.reply(phone, text))
                LOG.info("Sent a reply to an approved demo sender.")
            except Exception as exc:
                LOG.warning("Could not process or send a reply (%s).", type(exc).__name__)
            finally:
                limit.release()

        @client.event(MessageEv)
        def on_message(active, message):
            inbound = read_inbound(message, allowed, started, active.get_pn_from_lid)
            if inbound is None:
                return
            phone, message_id, text = inbound
            key = (phone, message_id)
            with guard:
                if key in seen or not limit.acquire(blocking=False):
                    return
                seen[key] = None
                while len(seen) > 2048:
                    seen.popitem(last=False)
            LOG.info("Received text from an approved demo sender.")
            pool.submit(respond, active, message.Info.MessageSource.Chat, phone, text)

        try:
            client.connect()
            event.wait()
        except KeyboardInterrupt:
            LOG.info("Stopping bot.")
        finally:
            client.disconnect()


if __name__ == "__main__":
    main()
