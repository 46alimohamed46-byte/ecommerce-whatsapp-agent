"""Render commerce facts from HTTP tool results instead of model-written claims."""
from decimal import Decimal
import re

ARABIC = re.compile(r"[\u0621-\u064a]")
STATUS_AR = {"pending": "قيد التجهيز", "confirmed": "مؤكد", "processing": "قيد المعالجة",
             "shipped": "اتشحن", "delivered": "تم التوصيل", "cancelled": "ملغي"}


def choose(ar: bool, arabic: str, english: str) -> str:
    return arabic if ar else english


def render(records: list[tuple[str, dict]], model_hint: str, ar: bool) -> str:
    """Return a single reply containing only store-backed commerce facts."""
    def lang(a, e):
        return choose(ar, a, e)

    def price(amount):
        return f"*{Decimal(str(amount)):.2f} {lang('ج.م', 'EGP')}*"

    def product(item):
        availability = lang(f"متاح: {item['stock']}", f"In stock: {item['stock']}")
        return f"*{item['name']}* · {price(item['price'])} · {availability}"

    lines = []
    for name, result in records:
        if not result["ok"]:
            detail = str(result.get("error", "")).lower()
            if "empty" in detail:
                lines.append(lang("السلة فاضية. ضيف منتج قبل تأكيد الطلب.", "Your cart is empty. Add an item before checkout."))
            elif "stock" in detail or "items left" in detail:
                lines.append(lang("الكمية المطلوبة مش متاحة. راجع المخزون أو قلّل الكمية.", "The requested quantity isn't available. Check stock or choose fewer items."))
            elif "shipping address" in detail:
                lines.append(lang("اكتب عنوان الشحن في رسالة التأكيد.", "Include your shipping address in the checkout message."))
            elif result.get("status_code") == 404:
                lines.append(lang("العنصر أو الطلب مش موجود عندك.", "That item or order couldn't be found for you."))
            elif result.get("status_code") == 409:
                lines.append(lang("حالة الطلب الحالية لا تسمح بالإلغاء.", "The current order status doesn't allow cancellation."))
            else:
                lines.append(lang("ماقدرتش أتأكد إن العملية تمت. راجع السلة أو الطلب قبل إعادة المحاولة.", "I couldn't confirm the operation. Check your cart or order before retrying."))
            continue
        data = result["data"]
        if name == "list_categories":
            lines.append(lang("الأقسام: ", "Categories: ") + ", ".join(x["name"] for x in data)
                         if data else lang("مفيش أقسام متاحة.", "No categories are available."))
        elif name == "search_products":
            lines.extend(product(x) for x in data[:8])
            if not data:
                lines.append(lang("مفيش نتيجة للبحث ده.", "No products matched that search."))
            elif len(data) > 8:
                lines.append(lang("دي أول ٨ نتائج. قولّي اسم أدق للبحث.", "These are the first 8 matches. Try a more specific name."))
        elif name == "get_product_details":
            lines.append(product(data))
            if data.get("description"):
                lines.append(data["description"])
        elif name == "get_customer_cart":
            if not data["items"]:
                lines.append(lang("السلة فاضية.", "Your cart is empty."))
            else:
                lines.extend(f"{x['product_name']} × {x['quantity']} · {price(x['subtotal'])}" for x in data["items"])
                lines.append(lang("إجمالي السلة: ", "Cart total: ") + price(data["total_price"]))
        elif name == "add_item_to_cart":
            lines.append(lang("الكمية في السلة دلوقتي: ", "Quantity now in cart: ")
                         + f"{data['product_name']} × {data['quantity']}")
        elif name == "remove_cart_item":
            lines.append(lang("البند اتمسح من السلة.", "The item was removed from your cart."))
        elif name == "clear_customer_cart":
            lines.append(lang("السلة اتفرغت.", "Your cart was cleared."))
        else:
            number = f"*#{data['id']}*"
            status = STATUS_AR.get(data["status"], data["status"]) if ar else data["status"]
            if name == "checkout_cart":
                suffix = "\n" + lang("عنوان الشحن: ", "Shipping address: ") + data["shipping_address"] if data.get("shipping_address") else ""
                lines.append(lang("اتأكد الطلب ", "Order placed: ") + number + " · " + price(data["total_price"]) + suffix)
            elif name == "cancel_order":
                lines.append(lang("الطلب ", "Order ") + number + lang(" ملغي.", " is cancelled."))
            elif name == "track_order":
                lines.append(lang("حالة الطلب ", "Order ") + number + ": " + status)
    if model_hint.strip().upper() == "NEED_ADDRESS":
        lines.append(lang("اكتب عنوان الشحن في رسالة تأكيد الطلب.", "Include the shipping address in your checkout message."))
    elif model_hint.strip().upper() == "NEED_ITEM":
        lines.append(lang("تقصد أنهي منتج؟", "Which product do you mean?"))
    elif model_hint.strip().upper() == "NEED_ORDER":
        lines.append(lang("ممكن رقم الطلب؟", "What's your order number?"))
    if not lines:
        lines.append(lang("أقدر أساعدك في البحث عن منتج أو السلة أو متابعة طلب. محتاج إيه؟",
                          "I can help you find products, manage your cart or track an order. What do you need?"))
    return "\n".join(dict.fromkeys(lines))



def thanks_reply(message: str) -> str | None:
    """Acknowledge standalone thanks; leave messages with actual requests alone."""
    message = re.sub(r"[\u0640\u064b-\u065f\u0670]", "", message.casefold())
    phrase = " ".join(re.findall(r"[^\W_]+", message))
    arabic = {
        "\u0634\u0643\u0631", "\u0634\u0643\u0631\u0627", "\u0634\u0643\u0631\u0627 \u0644\u0643",
        "\u0634\u0643\u0631\u0627 \u062c\u0632\u064a\u0644\u0627", "\u0645\u062a\u0634\u0643\u0631",
        "\u0645\u062a\u0634\u0643\u0631 \u062c\u062f\u0627", "\u062a\u0633\u0644\u0645",
        "\u062a\u0645\u0627\u0645 \u0634\u0643\u0631\u0627", "\u0634\u0643\u0631\u0627 \u064a\u0627 \u0628\u0648\u062a",
    }
    english = {"thank you", "thanks", "thanks a lot", "thanks so much", "thank you so much",
               "thx", "ty", "ok thanks", "okay thanks"}
    if phrase in arabic:
        return "\u0627\u0644\u0639\u0641\u0648!"
    if phrase in english:
        return "You're welcome!"
    return None
