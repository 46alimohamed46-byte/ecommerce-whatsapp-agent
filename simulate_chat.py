"""Try the same Gemini store agent in a terminal, with no WhatsApp login."""
import argparse

from agent import StoreAgent


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phone", default="201000000001", help="Fictional sender ID for the demo")
    args = parser.parse_args()
    try:
        agent = StoreAgent()
    except ValueError as exc:
        parser.exit(2, f"{exc}\n")
    print("Store simulator | /as PHONE to switch sessions | /quit to exit")
    phone = args.phone
    while True:
        try:
            message = input(f"You [{phone}] > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if message == "/quit":
            break
        if message.startswith("/as "):
            phone = message[4:].strip()
        elif message:
            try:
                print("Agent >", agent.reply(phone, message))
            except ValueError as exc:
                print(exc)


if __name__ == "__main__":
    main()
