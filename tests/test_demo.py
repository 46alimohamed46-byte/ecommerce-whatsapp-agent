"""Integration tests: real FastAPI/SQLite, with a deterministic stand-in for Gemini."""
import os
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests
from google import genai
from google.genai import types
from neonize.events import MessageEv

from agent import StoreAgent
from bot import read_inbound
from tools import StoreTools

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    db = tmp_path_factory.mktemp("database") / "test.db"
    env = {**os.environ, "ECOMMERCE_DB_PATH": str(db)}
    subprocess.run([sys.executable, "seed_data.py"], cwd=ROOT / "backend", env=env, check=True)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--port", str(port)],
                            env=env, cwd=ROOT / "backend")
    try:
        for _ in range(100):
            assert proc.poll() is None
            try:
                if requests.get(url + "/categories", timeout=.5).ok:
                    break
            except requests.RequestException:
                time.sleep(.05)
        else:
            pytest.fail("Starter backend didn't come up.")
        yield url
    finally:
        proc.terminate()
        proc.wait(timeout=10)


def tool(name, **args):
    return types.Part.from_function_call(name=name, args=args)


class Script:
    vertexai = False

    def __init__(self, *steps):
        self.steps = iter(steps)
        self.requests = []
        self.models = self

    def generate_content(self, **request):
        self.requests.append(request)
        step = next(self.steps)
        parts = [types.Part.from_text(text=step)] if isinstance(step, str) else step
        return SimpleNamespace(candidates=[types.Candidate(content=types.Content(role="model", parts=parts))],
                               text=step if isinstance(step, str) else None)


def test_sdk_schema(monkeypatch):
    for key in ("ALL_PROXY", "HTTP_PROXY", "HTTPS_PROXY", "all_proxy", "http_proxy", "https_proxy"):
        monkeypatch.delenv(key, raising=False)
    with genai.Client(api_key="not-a-real-key", http_options={"api_version": "v1beta"}) as client:
        assert len(StoreAgent(client)._config(StoreTools("http://127.0.0.1", "201000000001").catalog())
                   .tools[0].function_declarations) == 10


def test_multi_tool_and_restore(api):
    script = Script(
        [tool("search_products", keyword="Mechanical Keyboard"), tool("search_products", keyword="Gaming Mouse")],
        [tool("add_item_to_cart", product_id=1), tool("add_item_to_cart", product_id=2)],
        [tool("checkout_cart", shipping_address="القاهرة - المعادي")],
        "DONE",
    )
    agent = StoreAgent(script, base_url=api)
    reply = agent.reply("201000000001", "الكيبورد الميكانيكال والماوس الجيمينج متاحين؟ ضيف واحد من كل نوع وأكد الطلب لعنوان القاهرة - المعادي")
    assert "139.98" in reply and "اتأكد الطلب" in reply
    assert len(script.requests) == 4
    assert script.requests[1]["contents"][-1].role == "user"
    own = StoreTools(api, "201000000001")
    second = StoreTools(api, "201000000002")
    order_id = int(reply.split("*#")[1].split("*")[0])
    assert own.track_order(order_id)["data"]["shipping_address"] == "القاهرة - المعادي"
    assert second.track_order(order_id)["status_code"] == 404
    assert second.cancel_order(order_id)["status_code"] == 404
    assert own.get_customer_cart()["data"]["items"] == []
    assert [own.get_product_details(i)["data"]["stock"] for i in (1, 2)] == [11, 24]
    assert own.cancel_order(order_id)["data"]["status"] == "cancelled"
    assert own.cancel_order(order_id)["ok"]
    assert [own.get_product_details(i)["data"]["stock"] for i in (1, 2)] == [12, 25]


def test_cart_isolation_and_empty_out_of_stock(api):
    a, b = (StoreTools(api, f"20100000000{i}") for i in (3, 4))
    assert a.list_categories()["ok"]
    assert not a.search_products("Bluetooth Speaker", in_stock_only=True)["data"]
    assert not a.add_item_to_cart(7)["ok"]
    assert not a.add_item_to_cart(2, -2)["ok"]
    assert not a.checkout_cart("Demo address")["ok"]
    item = a.add_item_to_cart(2)["data"]
    assert b.get_customer_cart()["data"]["items"] == []
    assert b.remove_cart_item(item["id"])["status_code"] == 404
    assert a.remove_cart_item(item["id"])["ok"]
    a.add_item_to_cart(1)
    assert a.clear_customer_cart()["ok"]
    assert a.get_customer_cart()["data"]["total_items"] == 0


def test_model_cannot_report_fake_price_or_supply_address(api):
    agent = StoreAgent(Script(
        [tool("get_product_details", product_id=2)], "It's free, 0.00!",
        [tool("add_item_to_cart", product_id=2), tool("add_item_to_cart", product_id=2)],
        [tool("checkout_cart", shipping_address="Invented Street")], "DONE",
    ), base_url=api)
    assert "49.99" in agent.reply("201000000005", "How much is the mouse?")
    reply = agent.reply("201000000005", "Add one mouse then checkout.")
    assert "shipping address" in reply and "Order placed" not in reply
    assert StoreTools(api, "201000000005").get_customer_cart()["data"]["total_items"] == 1


def test_no_partial_order(api):
    script = Script([tool("add_item_to_cart", product_id=2), tool("add_item_to_cart", product_id=7)],
                    [tool("checkout_cart", shipping_address="Demo Street")], "DONE")
    reply = StoreAgent(script, base_url=api).reply("201000000010", "Add a mouse and a speaker and checkout to Demo Street")
    assert "Order placed" not in reply
    assert StoreTools(api, "201000000010").get_customer_cart()["data"]["total_items"] == 1


def test_sessions_are_separate(api):
    script = Script("HELP", "HELP", "HELP")
    agent = StoreAgent(script, base_url=api)
    agent.reply("201000000006", "Unique phrase.")
    agent.reply("201000000007", "Hi.")
    agent.reply("201000000006", "Again.")
    assert len(script.requests[1]["contents"]) == 1
    assert script.requests[2]["contents"][0].parts[0].text == "Unique phrase."


def test_concurrent_checkout_does_not_oversell(api):
    a, b = (StoreTools(api, f"20100000001{i}") for i in (1, 2))
    assert a.add_item_to_cart(3, 3)["ok"] and b.add_item_to_cart(3, 3)["ok"]
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda s: s.checkout_cart("Demo Street"), (a, b)))
    assert sum(r["ok"] for r in results) == 1
    assert a.get_product_details(3)["data"]["stock"] == 1
    winner = a if results[0]["ok"] else b
    assert winner.cancel_order(next(r["data"]["id"] for r in results if r["ok"]))["ok"]


def test_neonize_event_uses_sender_alt_and_ignores_echo():
    ev = MessageEv()
    src = ev.Info.MessageSource
    src.Sender.Server, src.Sender.User = "lid", "1234567"
    src.SenderAlt.Server, src.SenderAlt.User = "s.whatsapp.net", "201000000009"
    src.Chat.Server, src.Chat.User = "lid", "1234567"
    ev.Info.ID, ev.Info.Timestamp, ev.Message.conversation = "demo-id", 20, "Hi"
    assert read_inbound(ev, {"201000000009"}, 10) == ("201000000009", "demo-id", "Hi")
    assert read_inbound(ev, set(), 10) is None
    assert read_inbound(ev, {"201000000009"}, 21) is None
    src.IsFromMe = True
    assert read_inbound(ev, {"201000000009"}, 10) is None



def test_neonize_lid_only_falls_back_to_verified_phone_mapping():
    ev = MessageEv()
    src = ev.Info.MessageSource
    src.Sender.Server, src.Sender.User = "lid", "987654321"
    src.Chat.Server, src.Chat.User = "lid", "987654321"
    ev.Info.ID, ev.Info.Timestamp, ev.Message.conversation = "lid-test", 20, "Hi"
    mapper = lambda jid: SimpleNamespace(Server="s.whatsapp.net", User="201000000009")
    assert read_inbound(ev, {"201000000009"}, 10, mapper) == ("201000000009", "lid-test", "Hi")
    assert read_inbound(ev, {"201000000010"}, 10, mapper) is None



def test_retry_inference_not_store_write(api):
    class OnceSlow(Script):
        def generate_content(self, **request):
            if not getattr(self, "retried", False):
                self.retried = True
                raise TimeoutError
            return super().generate_content(**request)

    script = OnceSlow([tool("add_item_to_cart", product_id=6)], "NEED_ADDRESS")
    agent = StoreAgent(script, base_url=api)
    agent.reply("201000000055", "Add a pair of headphones and place an order.")
    assert script.retried
    assert StoreTools(api, "201000000055").get_customer_cart()["data"]["total_items"] == 1
    assert [c.role for c in agent.customer_sessions["201000000055"].turns[-1]] == ["user", "model"]



def test_standalone_thanks_never_calls_gemini():
    from replies import thanks_reply

    agent = StoreAgent(Script())
    assert agent.reply("201000000099", "\u0634\u0643\u0631\u064b\u0627! \u2764\ufe0f") == "\u0627\u0644\u0639\u0641\u0648!"
    assert agent.reply("201000000099", "Thanks so much!") == "You're welcome!"
    assert thanks_reply("Thanks, show my cart") is None
    assert thanks_reply("\u0634\u0643\u0631\u0627\u060c \u0639\u0627\u064a\u0632 \u0627\u0644\u0633\u0644\u0629") is None
    assert agent.client.requests == []

def test_retry_transient_provider_503(api):
    from google.genai.errors import ServerError

    class OnceUnavailable(Script):
        def generate_content(self, **request):
            if not getattr(self, "retried", False):
                self.retried = True
                raise ServerError(503, {"error": {"code": 503, "message": "Busy"}})
            return super().generate_content(**request)

    script = OnceUnavailable([tool("list_categories")], "DONE")
    reply = StoreAgent(script, base_url=api).reply("201000000055", "List store categories")
    assert script.retried and "Electronics" in reply
