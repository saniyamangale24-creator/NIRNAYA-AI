"""Deterministic planning for short-term, high-value purchase goals."""

import re


_PURCHASE_ASSET_RE = re.compile(
    r"\b(?:car|cars|vehicle|vehicles|bike|motorcycle|scooter|house|home|"
    r"laptop|phone|computer|appliance)\b",
    re.IGNORECASE,
)
_PURCHASE_ACTION_RE = re.compile(
    r"\b(?:buy|purchase|get|afford|save|saving|plan|goal)\b",
    re.IGNORECASE,
)
_CURRENCY_AMOUNT_RE = re.compile(
    r"(?:₹|rs\.?|inr)\s*(\d[\d,]*(?:\.\d+)?)\s*(crores?|cr|lakhs?|lacs?|lac|k|l)?"
    r"|(\d[\d,]*(?:\.\d+)?)\s*(crores?|cr|lakhs?|lacs?|lac|k|l)\b",
    re.IGNORECASE,
)
_MULTIPLIERS = {
    "k": 1_000,
    "lac": 100_000,
    "lacs": 100_000,
    "lakh": 100_000,
    "lakhs": 100_000,
    "l": 100_000,
    "cr": 10_000_000,
    "crore": 10_000_000,
    "crores": 10_000_000,
}
_NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "twelve": 12,
}


def is_purchase_goal_question(question_text):
    """Recognize plans to buy a major item without treating every mention as finance."""
    question = str(question_text or "")
    return bool(
        _PURCHASE_ASSET_RE.search(question)
        and _PURCHASE_ACTION_RE.search(question)
    )


def _amount_matches(question):
    for match in _CURRENCY_AMOUNT_RE.finditer(question):
        raw_amount = match.group(1) or match.group(3)
        suffix = (match.group(2) or match.group(4) or "").casefold()
        try:
            value = float(raw_amount.replace(",", "")) * _MULTIPLIERS.get(suffix, 1)
        except ValueError:
            continue
        if value > 0:
            yield match.start(), match.end(), value


def _goal_amounts(question):
    matches = list(_amount_matches(question))
    saved_amount = None
    saved_index = None
    for index, (start, end, value) in enumerate(matches):
        before = question[max(0, start - 28):start].casefold()
        after = question[end:min(len(question), end + 18)].casefold()
        saved_before = re.search(
            r"(?:saved|savings|set aside|put aside)\s+(?:(?:₹|rs\.?|inr)\s*)?$|"
            r"already have\s+(?:(?:₹|rs\.?|inr)\s*)?$",
            before,
        )
        saved_after = re.match(
            r"\s*(?:saved|set aside|put aside)\b",
            after,
        )
        if saved_before or saved_after:
            saved_amount = value
            saved_index = index
            break

    target_amount = next(
        (value for index, (_, _, value) in enumerate(matches) if index != saved_index),
        None,
    )
    return target_amount, saved_amount


def _duration_months(question):
    words = "|".join(sorted(_NUMBER_WORDS, key=len, reverse=True))
    match = re.search(
        rf"\b(\d+|{words})\s*(?:months?|mos?)\b",
        question,
        flags=re.IGNORECASE,
    )
    if match:
        token = match.group(1).casefold()
        return int(token) if token.isdigit() else _NUMBER_WORDS[token]
    if re.search(r"\b(?:quarter|quarterly)\b", question, flags=re.IGNORECASE):
        return 3
    return None


def _format_inr(value):
    return f"INR {value:,.0f}"


def build_purchase_goal_plan(
    question_text,
    *,
    monthly_cashflow_remainder=None,
    history_days=None,
):
    """Return a grounded purchase plan, or None if the question is another intent."""
    question = str(question_text or "").strip()
    if not is_purchase_goal_question(question):
        return None

    months = _duration_months(question)
    if months is not None and not 1 <= months <= 120:
        return "Please choose a purchase timeline between 1 and 120 months."
    target_amount, saved_amount = _goal_amounts(question)
    item_match = _PURCHASE_ASSET_RE.search(question)
    item = item_match.group(0).casefold() if item_match else "purchase"
    if item in {"cars", "vehicles"}:
        item = item[:-1]

    duration_label = f"{months}-month" if months else "purchase"
    lines = [f"### Your {duration_label} {item} plan"]
    if target_amount is not None:
        lines.append(f"- Stated all-in purchase budget: **{_format_inr(target_amount)}**")
        if saved_amount is not None:
            lines.append(f"- Savings already set aside: **{_format_inr(saved_amount)}**")
        if months:
            remaining = max(0.0, target_amount - (saved_amount or 0.0))
            monthly_target = remaining / months
            lines.append(
                f"- For a cash purchase, amount still to save: **{_format_inr(remaining)}** "
                f"(about **{_format_inr(monthly_target)} per month** for {months} months)."
            )
            lines.append(
                "- If financing, use the down payment plus upfront charges as the savings target; "
                "check the EMI separately against your monthly budget."
            )
    else:
        lines.append(
            "I can lay out the steps, but I can’t calculate a savings target until I know "
            "the all-in budget and how much you have already saved."
        )
        if months:
            lines.append(
                f"- For a cash purchase, divide (on-road budget minus current car savings) by {months} "
                "to get the monthly target. If financing, use the down payment plus upfront charges instead of the full car price."
            )

    if monthly_cashflow_remainder is not None and history_days and history_days >= 25:
        monthly_cashflow_remainder = float(monthly_cashflow_remainder)
        lines.extend([
            "",
            "### What your selected transaction history suggests",
            f"- Recorded income minus expenses averages about **{_format_inr(monthly_cashflow_remainder)} per month** "
            f"across {history_days} days of records.",
            "- Treat this as a rough cash-flow signal, not money that is automatically safe to spend; "
            "unrecorded bills, debt payments, and emergency savings still matter.",
        ])
        if target_amount is not None and months:
            required = max(0.0, target_amount - (saved_amount or 0.0)) / months
            if monthly_cashflow_remainder >= required:
                lines.append(
                    "- The required monthly contribution is within that recorded average, but check "
                    "your actual upcoming commitments before setting it."
                )
            else:
                gap = required - monthly_cashflow_remainder
                lines.append(
                    f"- The target is about **{_format_inr(gap)} per month above** that recorded average. "
                    "Consider a lower budget, a larger down payment from existing savings, or a later date."
                )

    if months == 3:
        lines.extend([
            "",
            "### Three-month action plan",
            "**Month 1 — Set a safe ceiling.** Get written on-road quotes for the model and a practical lower-cost alternative. Include registration, insurance, accessories, fuel, parking, and first service. Decide how much cash must remain untouched for emergencies.",
            "**Month 2 — Build the purchase fund.** Set a monthly transfer only after bills, debt payments, and emergency savings. If financing, compare the annual rate, fees, total repayment, and EMI across offers; don’t choose by EMI alone.",
            "**Month 3 — Recheck before committing.** Confirm the final on-road price and running costs. Buy only if the down payment or cash price and ongoing EMI fit your budget while your emergency reserve remains intact. Otherwise, extend the timeline rather than taking expensive debt.",
        ])
    elif months:
        lines.extend([
            "",
            f"### Plan for the next {months} months",
            "1. In the first month, confirm the all-in price and decide whether this is a cash or financed purchase.",
            "2. Divide the amount still to fund by the number of months and review that contribution against bills, debt, and emergency savings each month.",
            f"3. In month {months}, recheck the final price and affordability; delay if the payment would strain essential expenses.",
        ])
    else:
        lines.extend([
            "",
            "### First steps",
            "1. Confirm the all-in price and the amount you can use without touching your emergency reserve.",
            "2. Decide whether you plan to pay cash or finance, then compare total cost and monthly payment.",
            "3. Choose a deadline only after checking the monthly contribution against bills and debt payments.",
        ])

    lines.extend([
        "",
        "For a three-month goal, keep the purchase money accessible and avoid relying on volatile investments for a fixed near-term deadline.",
        "",
        "**To calculate your exact plan, reply with:** the car’s on-road budget, how much you have saved for it, and the monthly amount you can safely set aside after bills and EMIs. If you plan to finance, include the expected down payment and loan offer details.",
    ])
    return "\n".join(lines)
