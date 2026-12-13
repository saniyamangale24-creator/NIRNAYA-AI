"""Conservative keyword suggestions for transactions without a category."""

import re


CATEGORY_KEYWORDS = {
    "Housing": ("rent", "landlord", "society maintenance", "home maintenance"),
    "Utilities": ("electricity", "water bill", "gas bill", "broadband", "internet", "mobile recharge"),
    "Transport": ("uber", "ola", "metro", "petrol", "diesel", "fuel", "taxi", "bus fare", "train ticket"),
    "Healthcare": ("pharmacy", "hospital", "clinic", "doctor", "medicine", "medical"),
    "Dining": ("restaurant", "cafe", "swiggy", "zomato", "food delivery"),
    "Groceries": ("grocery", "groceries", "supermarket", "bigbasket", "dmart", "blinkit", "zepto"),
    "Shopping": ("amazon", "flipkart", "clothing", "apparel", "retail purchase"),
    "Subscriptions": ("netflix", "spotify", "subscription", "prime video", "youtube premium"),
    "Education": ("school fee", "tuition", "college fee", "course fee", "books"),
    "Insurance": ("insurance premium", "policy premium", "lic premium"),
}


def suggest_category(description):
    """Suggest a category from clear description keywords; otherwise return Other."""
    text = str(description or "").strip().lower()
    if not text:
        return "Other"
    for category, keywords in CATEGORY_KEYWORDS.items():
        for keyword in keywords:
            if re.search(r"(?<!\w)" + re.escape(keyword) + r"(?!\w)", text):
                return category
    if re.search(r"(?<!\w)(salary|payroll)(?!\w)", text):
        return "Salary"
    return "Other"
