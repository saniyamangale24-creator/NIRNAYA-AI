"""Fast, cautious matching to official Indian government scheme portals."""

from collections.abc import Mapping


MYSCHEME_URL = "https://www.myscheme.gov.in/find-scheme"
JANSAMARTH_URL = "https://www.jansamarth.in/home"
PMAY_GUIDELINES_URL = "https://pmay-urban.gov.in/pmay-u-2.0-guidelines"

_SCHEME_TERMS = (
    "scheme", "yojana", "subsidy", "government support", "government benefit",
    "government program", "government programme", "welfare program",
    "welfare programme", "welfare scheme", "grant", "mudra", "jan samarth",
    "jansamarth", "myscheme", "pmay", "kisan credit",
)


def is_scheme_question(question_text):
    """Return True for questions about schemes and public financial support."""
    question = str(question_text or "").casefold()
    return any(term in question for term in _SCHEME_TERMS)


def build_scheme_recommendation(question_text, support_area="Help me choose", cashflow=None):
    """Suggest relevant official starting points without claiming eligibility."""
    question = str(question_text or "").strip().casefold()
    support = str(support_area or "Help me choose")

    if any(term in question for term in ("house", "housing", "home loan", "home purchase", "pmay")):
        support = "Housing"
    elif any(term in question for term in ("business", "self employment", "mudra", "startup", "enterprise")):
        support = "Business or self-employment"
    elif any(term in question for term in ("farmer", "farming", "agriculture", "kisan credit")):
        support = "Agriculture"
    elif any(term in question for term in ("education", "student", "college", "scholarship")):
        support = "Education"
    elif any(term in question for term in ("solar", "rooftop")):
        support = "Solar energy"

    lines = [
        "### Scheme options to explore",
        "I checked your selected transaction data for a cash-flow snapshot and matched your question to relevant official scheme routes. The routes below are starting points; a transaction history cannot confirm eligibility.",
    ]

    if support == "Housing":
        lines.append(
            f"- **PMAY-U 2.0 Interest Subsidy Scheme:** may be relevant if you are seeking eligible urban housing support. Review the current household, income, loan, and property conditions in the [official PMAY-U 2.0 guidelines]({PMAY_GUIDELINES_URL})."
        )
    elif support == "Business or self-employment":
        lines.append(
            f"- **Small-business credit:** use [JanSamarth]({JANSAMARTH_URL}) to check routes such as PMMY/MUDRA or PMEGP. The portal and lender assess the activity and applicant against current rules."
        )
    elif support == "Agriculture":
        lines.append(
            f"- **Agriculture credit:** use [JanSamarth]({JANSAMARTH_URL}) to check Kisan Credit Card and other agriculture routes if your work and activity meet current rules."
        )
    elif support == "Education":
        lines.append(
            f"- **Student support:** search central and state scholarships and education support on [myScheme]({MYSCHEME_URL}) using your state, course, and applicant details."
        )
    elif support == "Solar energy":
        lines.append(
            f"- **Rooftop-solar support:** check current financing routes and conditions through [JanSamarth]({JANSAMARTH_URL}) before applying."
        )
    else:
        lines.extend((
            f"- **myScheme:** search central, state, and union-territory programs for housing, education, health, and social support on [the official scheme finder]({MYSCHEME_URL}).",
            f"- **JanSamarth:** compare credit-linked routes for small business, agriculture, housing, and rooftop solar on [the official portal]({JANSAMARTH_URL}).",
            f"- **Housing:** if you are seeking an urban home, review [PMAY-U 2.0's current guidelines]({PMAY_GUIDELINES_URL}).",
        ))

    if isinstance(cashflow, Mapping):
        try:
            income = float(cashflow["income"])
            expenses = float(cashflow["expenses"])
            remainder = float(cashflow["savings"])
            lines.append(
                f"\n**From your selected transactions:** recorded income ₹{income:,.2f}; "
                f"recorded expenses ₹{expenses:,.2f}; cash-flow remainder ₹{remainder:,.2f}. "
                "This is not annual household income or proof of scheme eligibility."
            )
        except (KeyError, TypeError, ValueError):
            lines.append("\nI could not calculate a reliable cash-flow snapshot from the selected transactions.")

    lines.append(
        "\n**To narrow the options:** tell me your state/UT, annual household-income range, "
        "and whether you are a student, farmer, business owner, or seeking housing support. "
        "Do not share Aadhaar, bank-account, or password details."
    )
    return "\n\n".join(lines)
