"""User-scoped, additive Supabase persistence for NIRNAYA transactions."""

from datetime import date, datetime
from uuid import UUID, uuid5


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
        document_id = str(uuid5(batch_id, filename))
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
