from uuid import uuid4

import pytest

from supabase_storage import (
    load_document_chunks,
    load_goal_milestones,
    load_transactions,
    save_document_chunks,
    save_goal_milestone,
)


class FakeQuery:
    def __init__(self):
        self.payload = None
        self.conflict = None

    def upsert(self, payload, on_conflict):
        self.payload = payload
        self.conflict = on_conflict
        return self

    def execute(self):
        return self


class FakeClient:
    def __init__(self):
        self.queries = []

    def table(self, table_name):
        query = FakeQuery()
        query.table_name = table_name
        self.queries.append(query)
        return query


class FakeReadQuery:
    def __init__(self, rows):
        self.rows = rows
        self.filters = []
        self.order_columns = []
        self.page_range = (0, 499)
        self.payload = None
        self.conflict = None

    def select(self, _columns):
        return self

    def eq(self, column, value):
        self.filters.append((column, value))
        return self

    def order(self, column):
        self.order_columns.append(column)
        return self

    def range(self, start, end):
        self.page_range = (start, end)
        return self

    def upsert(self, payload, on_conflict):
        self.payload = payload
        self.conflict = on_conflict
        return self

    def execute(self):
        if self.payload is not None:
            return type("Response", (), {"data": self.payload})()
        rows = list(self.rows)
        for column, value in self.filters:
            rows = [row for row in rows if str(row.get(column)) == str(value)]
        for column in reversed(self.order_columns):
            rows.sort(key=lambda row: row.get(column) or "")
        start, end = self.page_range
        return type("Response", (), {"data": rows[start : end + 1]})()


class FakeReadClient:
    def __init__(self, rows_by_table):
        self.rows_by_table = rows_by_table
        self.queries = []

    def table(self, table_name):
        query = FakeReadQuery(self.rows_by_table.get(table_name, []))
        self.queries.append((table_name, query))
        return query


def _chunk(source_id, source_file="statement.pdf", chunk_id=1):
    return {
        "source_id": source_id,
        "source_file": source_file,
        "chunk_id": chunk_id,
        "page": 1,
        "text": "Synthetic statement content for an adapter test.",
    }


def test_document_ids_are_scoped_to_the_user_for_same_uploaded_file():
    import_id = str(uuid4())
    chunk = _chunk("same-file-content-hash")
    first_client = FakeClient()
    second_client = FakeClient()

    save_document_chunks(first_client, "user-one", import_id, [chunk])
    save_document_chunks(second_client, "user-two", import_id, [chunk])

    first_id = first_client.queries[0].payload[0]["document_id"]
    second_id = second_client.queries[0].payload[0]["document_id"]
    assert first_id != second_id
    assert first_client.queries[0].payload[0]["user_id"] == "user-one"
    assert second_client.queries[0].payload[0]["user_id"] == "user-two"


def test_same_named_files_with_different_contents_get_distinct_document_ids():
    client = FakeClient()

    save_document_chunks(
        client,
        "user-one",
        str(uuid4()),
        [
            _chunk("content-hash-a", chunk_id=1),
            _chunk("content-hash-b", chunk_id=1),
        ],
    )

    payload = client.queries[0].payload
    assert payload[0]["filename"] == payload[1]["filename"]
    assert payload[0]["document_id"] != payload[1]["document_id"]
    assert client.queries[0].conflict == "document_id,chunk_number"


def test_same_user_and_file_reuses_document_id_on_repeat_save():
    import_id = str(uuid4())
    chunk = _chunk("stable-content-hash")
    first_client = FakeClient()
    second_client = FakeClient()

    save_document_chunks(first_client, "user-one", import_id, [chunk])
    save_document_chunks(second_client, "user-one", import_id, [chunk])

    assert (
        first_client.queries[0].payload[0]["document_id"]
        == second_client.queries[0].payload[0]["document_id"]
    )


def test_document_save_requires_a_signed_in_user():
    client = FakeClient()

    with pytest.raises(ValueError, match="signed-in user"):
        save_document_chunks(client, None, str(uuid4()), [_chunk("hash")])

    assert client.queries == []


def test_load_transactions_filters_to_user_and_fetches_all_pages():
    client = FakeReadClient({
        "nirnaya_transactions": [
            {
                "user_id": "owner-a",
                "transaction_date": "2026-02-02",
                "description": "Rent",
                "category": "Housing",
                "transaction_type": "Expense",
                "amount": "1200.50",
                "source_file": "feb.csv",
                "import_id": "batch-b",
                "source_row": 2,
            },
            {
                "user_id": "owner-b",
                "transaction_date": "2026-01-01",
                "description": "Private row",
                "category": "Other",
                "transaction_type": "Expense",
                "amount": "9999.00",
                "source_file": "private.csv",
                "import_id": "private-batch",
                "source_row": 1,
            },
            {
                "user_id": "owner-a",
                "transaction_date": "2026-02-01",
                "description": "Salary",
                "category": "Income",
                "transaction_type": "Income",
                "amount": "2400.00",
                "source_file": None,
                "import_id": "batch-a",
                "source_row": 1,
            },
        ]
    })

    rows = load_transactions(client, "owner-a", page_size=1)

    assert [row["description"] for row in rows] == ["Salary", "Rent"]
    assert [row["amount"] for row in rows] == [2400.0, 1200.5]
    assert rows[0]["source_file"] == "Saved transactions"
    assert len(client.queries) == 3  # two full pages, then the empty final page
    assert all(query.filters == [("user_id", "owner-a")] for _, query in client.queries)


def test_load_document_chunks_keeps_owner_filter_and_restores_metadata():
    client = FakeReadClient({
        "nirnaya_document_chunks": [
            {
                "user_id": "owner-a",
                "document_id": "doc-a",
                "filename": "statement.pdf",
                "chunk_number": 1,
                "page_number": 3,
                "content": "Synthetic transaction summary.",
            },
            {
                "user_id": "owner-a",
                "document_id": "doc-b",
                "filename": "account.pdf",
                "chunk_number": 2,
                "page_number": None,
                "content": "Synthetic account metadata.",
            },
            {
                "user_id": "owner-b",
                "document_id": "private-doc",
                "filename": "private.pdf",
                "chunk_number": 1,
                "page_number": 1,
                "content": "Another user's text.",
            },
        ]
    })

    chunks = load_document_chunks(client, "owner-a")

    assert len(chunks) == 2
    assert all("Another user's text" not in chunk["text"] for chunk in chunks)
    assert chunks[0]["chunk_id"] == 1
    assert chunks[0]["page"] == 3
    assert chunks[0]["chunk_type"] == "page_content"
    assert chunks[1]["page"] == "Multiple"
    assert chunks[1]["chunk_type"] == "account_metadata"
    assert client.queries[0][1].filters == [("user_id", "owner-a")]


@pytest.mark.parametrize("loader", [load_transactions, load_document_chunks])
def test_loaders_reject_missing_user_before_querying(loader):
    client = FakeReadClient({})

    with pytest.raises(ValueError, match="signed-in user"):
        loader(client, None)

    assert client.queries == []


def test_load_goal_milestones_groups_only_rows_owned_by_user():
    client = FakeReadClient({
        "nirnaya_financial_goals": [
            {"user_id": "owner-a", "id": "goal-a", "goal_name": "Car"},
            {"user_id": "owner-b", "id": "goal-b", "goal_name": "Car"},
        ],
        "nirnaya_goal_milestones": [
            {"user_id": "owner-a", "goal_id": "goal-a", "milestone_percent": 25},
            {"user_id": "owner-a", "goal_id": "goal-a", "milestone_percent": 50},
            {"user_id": "owner-b", "goal_id": "goal-b", "milestone_percent": 75},
        ],
    })

    milestones = load_goal_milestones(client, "owner-a")

    assert milestones == {"Car": {25, 50}}
    assert [query.filters for _, query in client.queries] == [
        [("user_id", "owner-a")],
        [("user_id", "owner-a")],
    ]


def test_save_goal_milestone_uses_owned_goal_and_conflict_key():
    client = FakeReadClient({
        "nirnaya_financial_goals": [
            {"user_id": "owner-a", "id": "goal-a", "goal_name": "Car"},
            {"user_id": "owner-b", "id": "goal-b", "goal_name": "Home"},
        ]
    })

    assert save_goal_milestone(client, "owner-a", "car", 50) is True

    table_name, query = client.queries[-1]
    assert table_name == "nirnaya_goal_milestones"
    assert query.payload == [{
        "user_id": "owner-a",
        "goal_id": "goal-a",
        "milestone_percent": 50,
    }]
    assert query.conflict == "goal_id,milestone_percent"
    assert client.queries[0][1].filters == [("user_id", "owner-a")]


def test_save_goal_milestone_does_not_write_for_missing_goal_or_invalid_value():
    client = FakeReadClient({
        "nirnaya_financial_goals": [
            {"user_id": "owner-a", "id": "goal-a", "goal_name": "Car"},
        ]
    })

    assert save_goal_milestone(client, "owner-a", "Missing", 25) is False
    with pytest.raises(ValueError, match="between 1 and 100"):
        save_goal_milestone(client, "owner-a", "Car", 101)
    assert all(table != "nirnaya_goal_milestones" for table, _ in client.queries)


def test_goal_milestone_storage_requires_a_signed_in_user():
    client = FakeReadClient({})

    with pytest.raises(ValueError, match="signed-in user"):
        load_goal_milestones(client, None)
    with pytest.raises(ValueError, match="signed-in user"):
        save_goal_milestone(client, None, "Car", 25)

    assert client.queries == []
