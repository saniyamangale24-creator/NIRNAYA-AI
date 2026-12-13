"""User-scoped, additive Supabase persistence for NIRNAYA transactions."""

from datetime import date, datetime
from uuid import UUID, uuid5


def _fetch_user_rows(client, table_name, columns, user_id, order_by, page_size=500):
    """Fetch every row for one owner using explicit filters and pagination."""
    if not user_id:
        raise ValueError("A signed-in user is required.")
    if page_size <= 0:
        raise ValueError("Page size must be greater than zero.")

    rows = []
    offset = 0
    while True:
        query = (
            client.table(table_name)
            .select(columns)
            .eq("user_id", str(user_id))
        )
        for column in order_by:
            query = query.order(column)
        response = query.range(offset, offset + page_size - 1).execute()
        page = response.data or []
        rows.extend(page)
        if len(page) < page_size:
            return rows
        offset += page_size


def load_transactions(client, user_id, page_size=500):
    """Load normalized transaction rows belonging to the signed-in user."""
    rows = _fetch_user_rows(
        client,
        "nirnaya_transactions",
        "transaction_date,description,category,transaction_type,amount,source_file,import_id,source_row",
        user_id,
        ("transaction_date", "import_id", "source_row"),
        page_size=page_size,
    )
    return [
        {
            "date": row["transaction_date"],
            "description": row["description"],
            "category": row["category"],
            "type": row["transaction_type"],
            "amount": float(row["amount"]),
            "source_file": row.get("source_file") or "Saved transactions",
            "import_id": str(row["import_id"]),
            "source_row": int(row["source_row"]),
        }
        for row in rows
    ]


def load_document_chunks(client, user_id, page_size=500):
    """Load saved document text only for the signed-in user."""
    rows = _fetch_user_rows(
        client,
        "nirnaya_document_chunks",
        "document_id,filename,chunk_number,page_number,content",
        user_id,
        ("document_id", "chunk_number"),
        page_size=page_size,
    )
    return [
        {
            "document_id": str(row["document_id"]),
            "source_file": row["filename"],
            "chunk_id": int(row["chunk_number"]),
            "page": row["page_number"] if row["page_number"] is not None else "Multiple",
            "chunk_type": "page_content" if row["page_number"] is not None else "account_metadata",
            "text": row["content"],
        }
        for row in rows
    ]


def save_transactions(client, user_id, import_id, source_file, transactions):
    """Upsert one normalized upload; RLS remains the database security boundary."""
    if not user_id or not import_id:
        raise ValueError("A signed-in user and upload identifier are required.")
    if transactions is None or transactions.empty:
        return 0

    payload = []
    for source_row, row in enumerate(transactions.itertuples(index=False), start=1):
        tx_date = row.date
        if hasattr(tx_date, "to_pydatetime"):
            tx_date = tx_date.to_pydatetime()
        if isinstance(tx_date, (datetime, date)):
            tx_date = tx_date.date().isoformat() if isinstance(tx_date, datetime) else tx_date.isoformat()
        else:
            tx_date = str(tx_date)[:10]
        payload.append({
            "user_id": str(user_id),
            "import_id": str(import_id),
            "source_row": source_row,
            "source_file": str(source_file),
            "transaction_date": tx_date,
            "description": str(row.description),
            "category": str(row.category),
            "transaction_type": str(row.type),
            "amount": float(row.amount),
        })

    client.table("nirnaya_transactions").upsert(
        payload,
        on_conflict="user_id,import_id,source_row",
    ).execute()
    return len(payload)


def save_document_chunks(client, user_id, import_id, chunks):
    """Upsert extracted document text; call only after explicit user action."""
    if not user_id or not import_id:
        raise ValueError("A signed-in user and upload identifier are required.")
    if not chunks:
        return 0

    batch_id = UUID(str(import_id))
    payload = []
    for chunk in chunks:
        filename = str(chunk.get("source_file", "Uploaded document"))
        # The table's document_id/chunk_number uniqueness is global. Include
        # both the owner and file-content fingerprint to avoid collisions
        # across users and with same-named files in one upload batch.
        source_id = str(chunk.get("source_id") or filename)
        document_id = str(uuid5(batch_id, f"{user_id}:{source_id}"))
        page = chunk.get("page")
        try:
            page_number = int(page)
        except (TypeError, ValueError):
            page_number = None
        payload.append({
            "user_id": str(user_id),
            "document_id": document_id,
            "filename": filename,
            "chunk_number": int(chunk["chunk_id"]),
            "page_number": page_number,
            "content": str(chunk["text"]),
        })

    client.table("nirnaya_document_chunks").upsert(
        payload,
        on_conflict="document_id,chunk_number",
    ).execute()
    return len(payload)


def load_goals(client, user_id):
    if not user_id:
        raise ValueError("A signed-in user is required.")
    response = (
        client.table("nirnaya_financial_goals")
        .select("goal_name,target_amount,saved_amount,monthly_contribution")
        .eq("user_id", str(user_id))
        .order("created_at")
        .execute()
    )
    return [
        {
            "name": row["goal_name"],
            "target": float(row["target_amount"]),
            "saved": float(row["saved_amount"]),
            "monthly": float(row["monthly_contribution"]),
        }
        for row in (response.data or [])
    ]


def load_goal_milestones(client, user_id, page_size=500):
    """Load milestone percentages grouped by the signed-in user's goal names."""
    goals = _fetch_user_rows(
        client,
        "nirnaya_financial_goals",
        "id,goal_name",
        user_id,
        ("goal_name", "id"),
        page_size=page_size,
    )
    milestones = _fetch_user_rows(
        client,
        "nirnaya_goal_milestones",
        "goal_id,milestone_percent",
        user_id,
        ("goal_id", "milestone_percent"),
        page_size=page_size,
    )

    goal_names = {str(goal["id"]): str(goal["goal_name"]) for goal in goals}
    result = {goal_name: set() for goal_name in goal_names.values()}
    for row in milestones:
        goal_name = goal_names.get(str(row["goal_id"]))
        if goal_name is not None:
            result[goal_name].add(int(row["milestone_percent"]))
    return result


def save_goal_milestone(client, user_id, goal_name, milestone_percent):
    """Record one reached milestone for an owned goal; never cross user boundaries."""
    if not user_id:
        raise ValueError("A signed-in user is required.")
    milestone_percent = int(milestone_percent)
    if not 1 <= milestone_percent <= 100:
        raise ValueError("Milestone percentage must be between 1 and 100.")

    goals = _fetch_user_rows(
        client,
        "nirnaya_financial_goals",
        "id,goal_name",
        user_id,
        ("goal_name", "id"),
    )
    requested_name = str(goal_name).strip().casefold()
    goal = next(
        (
            row for row in goals
            if str(row["goal_name"]).strip().casefold() == requested_name
        ),
        None,
    )
    if goal is None:
        return False

    client.table("nirnaya_goal_milestones").upsert(
        [{
            "user_id": str(user_id),
            "goal_id": str(goal["id"]),
            "milestone_percent": milestone_percent,
        }],
        on_conflict="goal_id,milestone_percent",
    ).execute()
    return True


def save_goals(client, user_id, goals):
    """Add/update supplied goals only; this function never deletes other goals."""
    if not user_id:
        raise ValueError("A signed-in user is required.")
    if not goals:
        return 0
    payload = [
        {
            "user_id": str(user_id),
            "goal_name": str(goal["name"]),
            "target_amount": float(goal["target"]),
            "saved_amount": float(goal["saved"]),
            "monthly_contribution": float(goal["monthly"]),
        }
        for goal in goals
    ]
    client.table("nirnaya_financial_goals").upsert(
        payload,
        on_conflict="user_id,goal_name",
    ).execute()
    return len(payload)


def delete_goal(client, user_id, goal_name):
    """Delete only the goal explicitly selected by its owner in the UI."""
    if not user_id:
        raise ValueError("A signed-in user is required.")
    client.table("nirnaya_financial_goals").delete().eq(
        "user_id", str(user_id)
    ).eq("goal_name", str(goal_name)).execute()
