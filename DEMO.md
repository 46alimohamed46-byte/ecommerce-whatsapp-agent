# Live demo | 3–5 minutes

Use test accounts and a fictional shipping address. Do not record your API key, WhatsApp session file, full phone numbers, or a readable active QR. To demonstrate pairing, mask the QR area while recording, show the Link a device screen, then show the terminal's connected message. Mask identifiers in any shared footage.

| Time | Show | Explain |
| --- | --- | --- |
| 0:00–0:35 | Backend terminal and [live inventory](http://127.0.0.1:8000/demo); note the keyboard and mouse stock | “ده باك إند الكورس بـFastAPI وSQLite. الأسعار والمخزون جايين منه، مش من تخمين الموديل.” |
| 0:35–1:15 | Start the bot, pair on the test phone, and show the connected confirmation | “Neonize بيستقبل الرسالة، وكل رقم له محادثة وسلة لوحده.” |
| 1:15–2:15 | Send one compound message below and show the reply, ID and total | “من نفس الرسالة، Gemini بحث عن المنتجين، ضاف كل واحد، وبعدها أكد الطلب.” |
| 2:15–3:00 | Click **Refresh stock** in the same inventory tab; each stock count should be one lower. Track that order in WhatsApp | “رجعت للـAPI واتأكدت إن المخزون اتخصم فعلًا، وحالة الطلب اتحفظت.” |
| 3:00–4:00 | Cancel the actual order; recheck stock and optionally show an out-of-stock response | “الإلغاء رجّع الكميات، والوكيل ما بيأكدش طلب ما اتعملش.” |

Copyable test messages:

- **Compound:** الكيبورد الميكانيكال والماوس الجيمينج متاحين؟ ضيفلي واحد من كل نوع للسلة وأكد الطلب لعنوان القاهرة - المعادي
- **Tracking:** إيه حالة الطلب رقم N؟
- **Cancellation:** إلغي الطلب رقم N
- **Out of stock:** هل Waterproof Bluetooth Speaker متاح؟

Replace N with the **actual** order number in the reply. If you rehearse with the terminal first, cancel that rehearsal order before recording, so you start from the expected stock. If you did not pair and test a real WhatsApp connection, label any recording as a simulator demo; it does not satisfy the live WhatsApp requirement.
