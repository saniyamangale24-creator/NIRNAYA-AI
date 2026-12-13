from io import BytesIO
from types import SimpleNamespace
from uuid import uuid4

import pandas as pd

from supabase_storage import (
    delete_goal,
    load_goals,
    save_document_chunks,
    save_goals,
    save_transactions,
)
from transaction_categorizer import suggest_category
from transaction_extractor import extract_transactions_from_pdf


class FakeQuery:
    def __init__(self, response_data=None):
        self.response_data = response_data or []
        self.payload = None
        self.filters = []
        self.conflict = None
        self.deleted = False

    def select(self, *_args):
        return self

    def eq(self, *args):
        self.filters.append(args)
        return self

    def order(self, *_args):
        return self

    def upsert(self, payload, on_conflict):
        self.payload = payload
        self.conflict = on_conflict
        return self

    def delete(self):
        self.deleted = True
        return self

    def execute(self):
        return SimpleNamespace(data=self.response_data)


class FakeClient:
    def __init__(self, table_name, response_data=None):
        self.table_name = table_name
        self.query = FakeQuery(response_data)

    def table(self, name):
        assert name == self.table_name
        return self.query


def test_conservative_transaction_categories():
    assert suggest_category("UPI to Zomato") == "Dining"
    assert suggest_category("Unrecognized merchant") == "Other"
    assert suggest_category("") == "Other"


def test_transaction_upsert_is_user_scoped_and_idempotent():
    client = FakeClient("nirnaya_transactions")
    rows = pd.DataFrame([{
        "date": pd.Timestamp("2026-04-05"),
        "description": "Groceries",
        "category": "Groceries",
        "type": "Expense",
        "amount": 123.45,
    }])

    assert save_transactions(client, "user-1", "import-1", "bank.csv", rows) == 1
    assert client.query.conflict == "user_id,import_id,source_row"
    assert client.query.payload[0]["user_id"] == "user-1"
    assert client.query.payload[0]["transaction_date"] == "2026-04-05"


def test_document_chunk_upsert_is_scoped():
    client = FakeClient("nirnaya_document_chunks")
    count = save_document_chunks(
        client,
        "user-1",
        str(uuid4()),
        [{"chunk_id": 1, "page": 3, "text": "Statement text", "source_file": "bank.pdf"}],
    )
    assert count == 1
    assert client.query.conflict == "document_id,chunk_number"
    assert client.query.payload[0]["user_id"] == "user-1"
    assert client.query.payload[0]["page_number"] == 3


def test_goal_upsert_and_delete_are_scoped():
    client = FakeClient("nirnaya_financial_goals", [{
        "goal_name": "Emergency Fund",
        "target_amount": "1000",
        "saved_amount": "250",
        "monthly_contribution": "50",
    }])
    assert load_goals(client, "user-1")[0]["saved"] == 250.0
    assert save_goals(client, "user-1", [{
        "name": "Trip", "target": 2000, "saved": 100, "monthly": 75,
    }]) == 1
    assert client.query.conflict == "user_id,goal_name"
    delete_goal(client, "user-1", "Trip")
    assert client.query.deleted
    assert ("user_id", "user-1") in client.query.filters
    assert ("goal_name", "Trip") in client.query.filters


def test_pdf_extractor_parses_iso_numeric_and_text_month_dates(monkeypatch):
    class Page:
        def extract_tables(self):
            return [[
                ["Date", "Description", "Debit", "Credit"],
                ["2026-01-02", "ISO transaction", "25", ""],
                ["03/01/2026", "Numeric transaction", "10", ""],
                ["04-Jan-2026", "Text month transaction", "5", ""],
            ]]

    class Pdf:
        pages = [Page()]

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

    monkeypatch.setattr("transaction_extractor.pdfplumber.open", lambda *_args: Pdf())
    rows = extract_transactions_from_pdf(BytesIO(b"synthetic fixture"))
    assert rows["date"].dt.strftime("%Y-%m-%d").tolist() == [
        "2026-01-02", "2026-01-03", "2026-01-04",
    ]
