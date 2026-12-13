
import re
from io import BytesIO

import pandas as pd
import pdfplumber


def clean_amount(value):
    """Convert bank statement amounts into numeric values."""
    if value is None:
        return 0.0

    text = str(value).strip()

    if not text or text in {"—", "–", "-", "NA", "N/A"}:
        return 0.0

    text = re.sub(r"[^\d.\-]", "", text)

    try:
        return float(text) if text else 0.0
    except ValueError:
        return 0.0


def normalize_header(value):
    return re.sub(r"[^a-z]", "", str(value or "").lower())


def extract_transactions_from_pdf(pdf_file):
    """
    Extract transactions from a text-based bank statement PDF.

    Output columns:
    date, description, type, category,
    debit, credit, balance, source_page
    """

    if hasattr(pdf_file, "getvalue"):
        pdf_bytes = pdf_file.getvalue()
    elif isinstance(pdf_file, (bytes, bytearray)):
        pdf_bytes = bytes(pdf_file)
    else:
        with open(pdf_file, "rb") as file:
            pdf_bytes = file.read()

    extracted_rows = []

    with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:

        for page_number, page in enumerate(pdf.pages, start=1):

            tables = page.extract_tables() or []

            for table in tables:

                if not table:
                    continue

                header_index = None
                columns = {}

                for row_index, row in enumerate(table[:5]):

                    headers = [
                        normalize_header(cell)
                        for cell in row
                    ]

                    date_col = next(
                        (i for i, h in enumerate(headers)
                         if h == "date"),
                        None
                    )

                    desc_col = next(
                        (i for i, h in enumerate(headers)
                         if "description" in h
                         or "merchant" in h
                         or "narration" in h),
                        None
                    )

                    debit_col = next(
                        (i for i, h in enumerate(headers)
                         if "debit" in h or h in {"dr", "withdrawal"}),
                        None
                    )

                    credit_col = next(
                        (i for i, h in enumerate(headers)
                         if "credit" in h or h in {"cr", "deposit"}),
                        None
                    )

                    if None not in (
                        date_col, desc_col, debit_col, credit_col
                    ):
                        header_index = row_index

                        columns = {
                            "date": date_col,
                            "description": desc_col,
                            "debit": debit_col,
                            "credit": credit_col,
                            "type": next(
                                (i for i, h in enumerate(headers)
                                 if h == "type"),
                                None
                            ),
                            "category": next(
                                (i for i, h in enumerate(headers)
                                 if "category" in h),
                                None
                            ),
                        }
                        break

                if header_index is None:
                    continue

                for row in table[header_index + 1:]:

                    def get_cell(name):
                        index = columns[name]

                        if index is None or index >= len(row):
                            return None

                        return row[index]

                    date_text = str(get_cell("date") or "").strip()
                    description = str(
                        get_cell("description") or ""
                    ).strip()

                    if not description:
                        continue

                    is_iso_date = bool(
                        re.fullmatch(r"\d{4}[-/]\d{1,2}[-/]\d{1,2}", date_text)
                    )
                    is_numeric_date = bool(
                        re.fullmatch(r"\d{1,2}[-/]\d{1,2}[-/]\d{2,4}", date_text)
                    )
                    is_text_month_date = bool(
                        re.fullmatch(r"\d{1,2}[-/ ]\w{3}[-/ ]\d{2,4}", date_text)
                    )
                    if not (is_iso_date or is_numeric_date or is_text_month_date):
                        continue

                    date = pd.to_datetime(
                        date_text,
                        errors="coerce",
                        yearfirst=is_iso_date,
                        dayfirst=not is_iso_date,
                    )

                    if pd.isna(date):
                        continue

                    debit = clean_amount(get_cell("debit"))
                    credit = clean_amount(get_cell("credit"))

                    raw_type = str(
                        get_cell("type") or ""
                    ).strip().lower()

                    category = str(
                        get_cell("category") or "Other"
                    ).strip()

                    if "opening balance" in description.lower():
                        transaction_type = "Balance"
                    elif raw_type == "balance":
                        transaction_type = "Balance"
                    elif credit > 0:
                        transaction_type = "Income"
                    elif debit > 0:
                        transaction_type = "Expense"
                    else:
                        transaction_type = "Unknown"

                    extracted_rows.append({
                        "date": date,
                        "description": description,
                        "type": transaction_type,
                        "category": category,
                        "debit": debit,
                        "credit": credit,
                        "source_page": page_number
                    })

    if not extracted_rows:
        raise ValueError(
            "No transaction table detected. "
            "This PDF format may not be supported by the current parser."
        )

    df = pd.DataFrame(extracted_rows)

    df = df.drop_duplicates(
        subset=[
            "date", "description",
            "debit", "credit", "source_page"
        ]
    )

    df = df.sort_values(
        ["date", "source_page"]
    ).reset_index(drop=True)

    # Calculate running balance.
    opening_rows = df[df["type"] == "Balance"]

    running_balance = (
        opening_rows.iloc[0]["credit"]
        - opening_rows.iloc[0]["debit"]
        if not opening_rows.empty
        else 0.0
    )

    balances = []

    for row in df.itertuples(index=False):

        if row.type == "Balance":
            running_balance = row.credit - row.debit
        else:
            running_balance += row.credit - row.debit

        balances.append(round(running_balance, 2))

    df["balance"] = balances

    return df[
        [
            "date",
            "description",
            "type",
            "category",
            "debit",
            "credit",
            "balance",
            "source_page"
        ]
    ]


def summarize_extracted_transactions(df):

    income = df.loc[
        df["type"] == "Income", "credit"
    ].sum()

    expenses = df.loc[
        df["type"] == "Expense", "debit"
    ].sum()

    opening = df.loc[
        df["type"] == "Balance", "credit"
    ].sum()

    closing = (
        float(df.iloc[-1]["balance"])
        if not df.empty else 0.0
    )

    return {
        "transaction_count": len(df),
        "total_credits": round(float(income), 2),
        "total_debits": round(float(expenses), 2),
        "opening_balance": round(float(opening), 2),
        "closing_balance": round(closing, 2)
    }
