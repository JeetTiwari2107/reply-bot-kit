"""Synthetic account and order fixtures. This is not an identity provider."""

from faq import words

PROFILES = {
    "meera": {"name": "Meera (demo)", "orders": [
        {"reference": "PP-1042", "product": "Apple Cinnamon Oat Bites", "ordered_on": "2026-11-20", "status": "Shipped"},
        {"reference": "PP-1031", "product": "Sea Salt Millet Crisps", "ordered_on": "2026-11-11", "status": "Delivered"},
    ]},
    "arun": {"name": "Arun (demo)", "orders": [
        {"reference": "PP-2088", "product": "Sea Salt Millet Crisps", "ordered_on": "2026-11-26", "status": "Preparing"},
    ]},
}
PRODUCTS = {
    "oat-bites": {"name": "Apple Cinnamon Oat Bites", "description": "Sweet apple and cinnamon", "price": "Rs 180"},
    "millet-crisps": {"name": "Sea Salt Millet Crisps", "description": "A savoury, crunchy snack", "price": "Rs 140"},
}


def demo_options():
    return {
        "profiles": [{"id": key, "name": profile["name"]} for key, profile in PROFILES.items()],
        "products": [{"id": key, **product} for key, product in PRODUCTS.items()],
    }


def context(profile_id, topic):
    """Resolve untrusted selections against the chosen fictional profile."""
    profile = PROFILES.get(profile_id, {})
    order = next((item for item in profile.get("orders", []) if item["reference"] == topic), None)
    product = PRODUCTS.get(topic)
    if topic and order is None and product is None:
        raise ValueError("Choose an order that belongs to your demo profile, or choose a product.")
    return {
        "customer_name": profile.get("name", "Guest"),
        "order_reference": order["reference"] if order else "",
        "product": order["product"] if order else product["name"] if product else "",
        "order_status": order["status"] if order else "",
    }


def recommendations(message):
    if any(phrase in message for phrase in ("nut free", "nut-free", "peanut", "dairy free",
                                            "gluten free", "gluten-free", "allergen", "celiac", "coeliac", "एलर्जी",
                                            "অ্যালার্জি", "ஒவ்வாமை")):
        return []
    exact_search = {"oat bites": "oat-bites", "apple cinnamon oat bites": "oat-bites",
                    "millet crisps": "millet-crisps", "sea salt millet crisps": "millet-crisps"}
    exact = exact_search.get(" ".join(words(message)))
    if exact:
        return [{"id": exact, **PRODUCTS[exact]}]
    if not any(cue in message for cue in ("recommend", "suggest", "looking for", "search for",
                                          "सुझा", "ढूंढ", "সাজেস্ট", "খুঁজছি", "பரிந்துரை", "தேடுகிறேன்")):
        return []
    sweet = any(cue in message for cue in ("sweet", "apple", "cinnamon", "मीठा", "মিষ্টি", "இனிப்பு"))
    savoury = any(cue in message for cue in ("salty", "savoury", "savory", "crispy", "crunchy", "millet",
                                            "नमकीन", "নোনতা", "உப்பு"))
    relevant = set(words(message)) & {"snack", "snacks", "bites", "crisps", "स्नैक", "स्नैक्स",
                                      "স্ন্যাকস", "தின்பண்டங்கள்", "ஸ்நாக்ஸ்"}
    if not (relevant or sweet or savoury):
        return []
    keys = ("oat-bites",) if sweet and not savoury else (
        ("millet-crisps",) if savoury and not sweet else tuple(PRODUCTS))
    return [{"id": key, **PRODUCTS[key]} for key in keys]


def is_tracking_question(message):
    tokens = set(words(message))
    if tokens & {"my", "our", "mine", "i"} and tokens & {"order", "parcel", "package", "shipment"}:
        return bool(tokens & {"track", "tracking", "where", "status", "update", "arrive"})
    return any(phrase in message.casefold() for phrase in (
        "मेरा ऑर्डर कहाँ", "मेरे ऑर्डर की स्थिति", "mera order kahan", "mere order ka status",
    ))


def contextual_question(message, details):
    terms = set(words(message))
    if not (terms & {"ingredient", "ingredients"} or "what is in it" in message.casefold()):
        return None
    if details["product"] == PRODUCTS["oat-bites"]["name"]:
        return "What is in the oat bites?"
    if details["product"] == PRODUCTS["millet-crisps"]["name"]:
        return "What is in the millet crisps?"
    return None


def order_status(status, language):
    translations = {
        "hi": {"Shipped": "भेज दिया गया", "Delivered": "पहुँच गया", "Preparing": "तैयार किया जा रहा है"},
        "ta": {"Shipped": "அனுப்பப்பட்டது", "Delivered": "வழங்கப்பட்டது", "Preparing": "தயாராகிறது"},
        "bn": {"Shipped": "পাঠানো হয়েছে", "Delivered": "পৌঁছে গেছে", "Preparing": "প্রস্তুত হচ্ছে"},
    }
    return translations.get(language, {}).get(status, status)
