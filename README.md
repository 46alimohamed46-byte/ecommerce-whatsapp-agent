# Ecommerce WhatsApp Agent | CodeMZ

A local training store with bilingual WhatsApp replies. It uses the original [CodeMZ starter backend](https://drive.google.com/file/d/1skKVcIeQBV9izv9IkNTa1QYHQmhRI2gW/view), FastAPI, SQLite, Gemini function calling and Neonize. This is a demo, not a public storefront; it does not charge money or arrange real shipping.

## 1. Install (Windows PowerShell)

Unzip into a **new folder**, then open the inner `ecommerce-whatsapp-agent` folder in VS Code. Open a terminal in that folder.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

In `.env`, insert a [Google AI Studio key](https://aistudio.google.com/app/apikey) for your own project at `GEMINI_API_KEY=`. **Do not send the key in chat, include it in a screen recording, or push it to GitHub.** A Gemini request may use quota or incur charges, depending on the account.

The course brief names Gemini 2.5 Flash. [Google's deprecation notice](https://ai.google.dev/gemini-api/docs/deprecations#gemini-2.5-flash-models) says that from December 1, 2026 the old ID routes to Gemini 3.5 Flash-Lite. The default is therefore `gemini-3.5-flash-lite`, configurable with `GEMINI_MODEL`. The required API version remains `v1beta`.

On macOS/Linux use `python3.12 -m venv .venv`, then replace the Windows Python path below with `./.venv/bin/python` (when in the root) or `../.venv/bin/python` (when in `backend`).

## 2. Start the store

In terminal 1 from the project root:

```powershell
cd backend
..\.venv\Scripts\python.exe seed_data.py
..\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Open [API docs](http://127.0.0.1:8000/docs). Try `GET /products`; the seed adds seven products including the keyboard, mouse and an out-of-stock speaker. Running the seed again preserves existing stock and orders.

For recording, use the [live inventory screen](http://127.0.0.1:8000/demo) instead of Swagger. Open it before the test order, leave it open, then click **Refresh stock** after checkout to show the difference.

Keep the API bound to localhost. The course starter's administrative endpoints have no authentication. Ownership checks in the agent are not a replacement for API authentication on a public server.

## 3. Try the chat without a phone

Open terminal 2 in the **project root**, leaving terminal 1 running.

```powershell
.\.venv\Scripts\python.exe simulate_chat.py
```

Example multi-tool message (use fictional addresses only):

> الكيبورد الميكانيكال والماوس الجيمينج متاحين؟ ضيف واحد من كل نوع للسلة وأكد الطلب لعنوان القاهرة - المعادي

From a fresh database, the two products cost 139.98 EGP together. The response shows the actual order number. Use it in “إيه حالة الطلب رقم N؟” and then “إلغي الطلب رقم N”، replacing N with that number. Check stock before and after using `GET /products`. Use `/as 201000000002` to switch the simulator to another fictional customer and verify that the cart and orders are separate. Use `/quit` to exit.

Other examples: “Show my cart”, “Clear my cart”, “شوف السماعة Waterproof Bluetooth Speaker متاحة؟”. An empty cart or unavailable quantity must not create an order. This simulator calls live Gemini; the tests below don't require a key.

## 4. Pair the WhatsApp bot for the demo

1. Use a **dedicated test WhatsApp account** for the bot and a separate, consenting sender for testing. Do not use real customer data. Set `WA_ALLOWED_NUMBERS` in local `.env` to the test **sender's** number, including country code, digits only. Multiple test senders can be comma-separated. Other private chats, groups, echoes and older messages are ignored.
2. Install [FFmpeg](https://ffmpeg.org/download.html) and verify `ffmpeg -version` in your terminal before pairing. The pinned Neonize package has a Windows x64 wheel for Python 3.12. If its native dependency reports a missing libmagic library, see [Neonize's installation docs](https://krypton-byte.my.id/neonize/dev/getting-started/installation/).
3. With the API running, start the bot from the root:

   ```powershell
   .\.venv\Scripts\python.exe bot.py
   ```

4. On the **bot phone**, open WhatsApp → **Linked devices** → **Link a device** and scan the QR from the terminal. Do this yourself and do not share an active QR. Wait for “WhatsApp linked”, then send the sample text from the **second** account. Confirm one response, a new order, and the stock change.
5. Stop the bot with Ctrl+C; if the demo is finished, unlink this device in WhatsApp on the bot phone. Pairing state is stored privately under `.whatsapp/`. Don’t share that folder.

## Design and tests

- `agent.py` preserves separate per-sender histories, executes dependent calls in one turn and bounds the number of model/tool calls. It uses the original Gemini function-call messages for subsequent requests.
- `tools.py` exposes exactly ten documented, typed tools. The authenticated transport context binds the sender to each cart/order query; the model cannot choose the sender ID. Only the provided REST backend can report prices, stock or a successful transaction.
- `replies.py` renders replies directly from API responses. Arabic and English are supported, with WhatsApp-style emphasis.
- `backend/` preserves the official seed and endpoints; checkout now persists the address required by the brief. The stock-changing transactions are serialized by SQLite, and repeating cancellation does not restore stock twice.
- `bot.py` processes only approved incoming demo messages; there is no background outreach.
- Automated integration tests run through HTTP against the seeded FastAPI/SQLite backend. They use scripted model responses for the multi-tool loop, and inspect Neonize's message event type without pairing. They do **not** prove live Gemini or WhatsApp connectivity.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

## Submission checklist

- Create a GitHub repository using the contents of this folder. Before committing, run `git status --short`; exclude `.env`, `.whatsapp/`, virtual environments, and all `*.db` / `*.sqlite3` files. The seed script recreates the demo database.
- Record a **3–5 minute live demo** following [DEMO.md](DEMO.md). Do not include secrets or an active QR.
- Submit the repo and the live demo according to the course's instructions. This source bundle is not itself a published repository or a recorded video.
