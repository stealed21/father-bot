"""
Bilingual string registry — Hindi (hi) / English (en).
Usage:  t("buy_access", lang)
"""
from __future__ import annotations

STRINGS: dict[str, dict[str, str]] = {
    # ── Storefront ────────────────────────────────────────────────────────
    "buy_access": {
        "en": "🛍 Buy Access",
        "hi": "🛍 एक्सेस खरीदें",
    },
    "my_orders": {
        "en": "📦 My Orders",
        "hi": "📦 मेरे ऑर्डर",
    },
    "help": {
        "en": "ℹ️ Help",
        "hi": "ℹ️ सहायता",
    },
    "language": {
        "en": "🌐 Language",
        "hi": "🌐 भाषा",
    },
    "back": {
        "en": "⬅️ Back",
        "hi": "⬅️ वापस",
    },
    "buy_now": {
        "en": "✅ Buy Now",
        "hi": "✅ अभी खरीदें",
    },
    "see_demo": {
        "en": "👀 See Demo",
        "hi": "👀 डेमो देखें",
    },
    "ive_paid": {
        "en": "✅ I've Paid",
        "hi": "✅ मैंने पेमेंट कर दी",
    },
    "try_again": {
        "en": "🔁 Try Again",
        "hi": "🔁 फिर से कोशिश करें",
    },
    # ── Store header ──────────────────────────────────────────────────────
    "store_header": {
        "en": (
            "🛍️ *Welcome to the Store!*\n\n"
            "🔥 {recent_purchases} people purchased in the last 24 hours\n\n"
            "👀 Not sure yet? Check our free demo first!\n\n"
            "Choose a package below 👇"
        ),
        "hi": (
            "🛍️ *स्टोर में आपका स्वागत है!*\n\n"
            "🔥 पिछले 24 घंटों में {recent_purchases} लोगों ने खरीदा\n\n"
            "👀 अभी पक्का नहीं? पहले हमारा फ्री डेमो देखें!\n\n"
            "नीचे से पैकेज चुनें 👇"
        ),
    },
    # ── Package detail ────────────────────────────────────────────────────
    "package_detail": {
        "en": (
            "📦 *{name}* — ₹{price}"
            "{discount_line}\n\n"
            "*✨ What you get:*\n{description}\n\n"
            "⏳ Validity: {duration} days"
        ),
        "hi": (
            "📦 *{name}* — ₹{price}"
            "{discount_line}\n\n"
            "*✨ आपको क्या मिलेगा:*\n{description}\n\n"
            "⏳ वैधता: {duration} दिन"
        ),
    },
    # ── Payment ───────────────────────────────────────────────────────────
    "select_payment": {
        "en": "💳 *Select Payment Method*",
        "hi": "💳 *पेमेंट का तरीका चुनें*",
    },
    "upi_instructions": {
        "en": (
            "💵 *Pay via UPI*\n\n"
            "`{upi_id}`   👆 Tap to copy\n\n"
            "📱 Or scan QR below (amount ₹{amount} pre-filled)\n\n"
            "⏳ Complete payment within 15 minutes"
        ),
        "hi": (
            "💵 *UPI से पेमेंट करें*\n\n"
            "`{upi_id}`   👆 कॉपी करें\n\n"
            "📱 या नीचे QR स्कैन करें (राशि ₹{amount} पहले से भरी)\n\n"
            "⏳ 15 मिनट में पेमेंट पूरी करें"
        ),
    },
    "generic_payment": {
        "en": (
            "💳 *Pay via {method}*\n\n"
            "{details}\n\n"
            "Amount: ₹{amount}\n\n"
            "⏳ Complete payment within 15 minutes"
        ),
        "hi": (
            "💳 *{method} से पेमेंट करें*\n\n"
            "{details}\n\n"
            "राशि: ₹{amount}\n\n"
            "⏳ 15 मिनट में पेमेंट पूरी करें"
        ),
    },
    "send_screenshot": {
        "en": "📤 *Send a screenshot of your payment*",
        "hi": "📤 *पेमेंट का स्क्रीनशॉट भेजें*",
    },
    "screenshot_received": {
        "en": "✅ *Screenshot received!*\n\n🔢 Now enter your *UTR / Transaction ID*",
        "hi": "✅ *स्क्रीनशॉट मिला!*\n\n🔢 अब अपना *UTR / Transaction ID* दर्ज करें",
    },
    "duplicate_utr": {
        "en": "❌ This UTR has already been used. Please enter a valid unique Transaction ID.",
        "hi": "❌ यह UTR पहले से उपयोग हो चुका है। कृपया एक वैध अनूठा Transaction ID दर्ज करें।",
    },
    "order_submitted": {
        "en": (
            "✅ *Order submitted!*\n\n"
            "🧾 Order #{order_num}\n"
            "📦 {package} — ₹{amount}\n"
            "💵 Method: {method}\n"
            "⏳ Status: Pending Approval\n\n"
            "You'll be notified here the moment it's confirmed."
        ),
        "hi": (
            "✅ *ऑर्डर जमा हो गया!*\n\n"
            "🧾 Order #{order_num}\n"
            "📦 {package} — ₹{amount}\n"
            "💵 तरीका: {method}\n"
            "⏳ स्थिति: Pending Approval\n\n"
            "जैसे ही कन्फर्म होगा, आपको यहाँ सूचना मिलेगी।"
        ),
    },
    # ── Order status ──────────────────────────────────────────────────────
    "order_approved": {
        "en": (
            "🎉 *Your order is confirmed!*\n\n"
            "{delivery_message}"
        ),
        "hi": (
            "🎉 *आपका ऑर्डर कन्फर्म हो गया!*\n\n"
            "{delivery_message}"
        ),
    },
    "order_rejected": {
        "en": (
            "❌ *Your order was rejected.*\n\n"
            "{reason}\n\n"
            "Please contact support if you believe this is an error."
        ),
        "hi": (
            "❌ *आपका ऑर्डर अस्वीकार कर दिया गया।*\n\n"
            "{reason}\n\n"
            "यदि आपको लगता है कि यह गलती है तो सपोर्ट से संपर्क करें।"
        ),
    },
    # ── Nudges ───────────────────────────────────────────────────────────
    "demo_nudge": {
        "en": "👋 Liked what you saw? Unlock full access now 🔥",
        "hi": "👋 देखा पसंद आया? अभी पूरा एक्सेस अनलॉक करें 🔥",
    },
    "abandoned_cart_nudge": {
        "en": "⏰ Your payment is still pending! Complete it now and get instant access 🚀",
        "hi": "⏰ आपकी पेमेंट अभी बाकी है! अभी पूरी करें और तुरंत एक्सेस पाएं 🚀",
    },
    # ── Feedback ─────────────────────────────────────────────────────────
    "feedback_prompt": {
        "en": "⭐ How was your experience? Rate us (1-5):",
        "hi": "⭐ आपका अनुभव कैसा रहा? हमें रेट करें (1-5):",
    },
    # ── Verify & join ─────────────────────────────────────────────────────
    "verify_prompt": {
        "en": "👋 *Welcome!* Tap below to verify and unlock access.",
        "hi": "👋 *स्वागत है!* नीचे टैप करके वेरीफाई करें और एक्सेस पाएं।",
    },
    "verify_button": {
        "en": "✅ Verify & Join",
        "hi": "✅ वेरीफाई करें और जुड़ें",
    },
    # ── Language picker ───────────────────────────────────────────────────
    "choose_language": {
        "en": "🌐 Choose your language:",
        "hi": "🌐 अपनी भाषा चुनें:",
    },
    "language_set": {
        "en": "✅ Language set to English.",
        "hi": "✅ भाषा हिंदी में सेट हो गई।",
    },
    # ── Help ─────────────────────────────────────────────────────────────
    "help_text": {
        "en": (
            "ℹ️ *Help*\n\n"
            "• Tap *🛍 Buy Access* to browse packages and make a payment.\n"
            "• Tap *📦 My Orders* to track your order status.\n"
            "• Contact support: {support_contact}"
        ),
        "hi": (
            "ℹ️ *सहायता*\n\n"
            "• पैकेज देखने और पेमेंट करने के लिए *🛍 एक्सेस खरीदें* पर टैप करें।\n"
            "• अपने ऑर्डर की स्थिति देखने के लिए *📦 मेरे ऑर्डर* पर टैप करें।\n"
            "• सपोर्ट से संपर्क करें: {support_contact}"
        ),
    },
    # ── Coupon ───────────────────────────────────────────────────────────
    "enter_coupon": {
        "en": "🎟 Enter your coupon code:",
        "hi": "🎟 अपना कूपन कोड दर्ज करें:",
    },
    "coupon_applied": {
        "en": "✅ Coupon *{code}* applied! Discount: ₹{discount}. New total: ₹{total}",
        "hi": "✅ कूपन *{code}* लागू! छूट: ₹{discount}. नया कुल: ₹{total}",
    },
    "coupon_invalid": {
        "en": "❌ Invalid or expired coupon code.",
        "hi": "❌ अमान्य या समाप्त कूपन कोड।",
    },
}


def t(key: str, lang: str = "en", **kwargs: object) -> str:
    """Return localised string, falling back to English."""
    lang = lang if lang in ("en", "hi") else "en"
    template = STRINGS.get(key, {}).get(lang) or STRINGS.get(key, {}).get("en", key)
    try:
        return template.format(**kwargs)
    except KeyError:
        return template
