-- NIRNAYA AI user-scoped storage draft.
-- REVIEW ONLY: this file has not been applied to any Supabase project.
-- Before applying, inspect existing tables, grants, and policies with the
-- read-only preflight query in SUPABASE_SETUP.md. Stop if any target table
-- already exists; this draft assumes it creates these tables from scratch.

create table if not exists public.nirnaya_financial_goals (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    goal_name text not null,
    target_amount numeric(14, 2) not null check (target_amount > 0),
    saved_amount numeric(14, 2) not null default 0 check (saved_amount >= 0),
    monthly_contribution numeric(14, 2) not null default 0 check (monthly_contribution >= 0),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now(),
    unique (user_id, id)
);

create unique index if not exists nirnaya_financial_goals_user_name_uq
    on public.nirnaya_financial_goals (user_id, goal_name);

create unique index if not exists nirnaya_financial_goals_user_name_ci_uq
    on public.nirnaya_financial_goals (user_id, lower(goal_name));

create table if not exists public.nirnaya_goal_milestones (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    goal_id uuid not null,
    milestone_percent integer not null check (milestone_percent between 1 and 100),
    reached_at timestamptz not null default now(),
    unique (goal_id, milestone_percent),
    foreign key (user_id, goal_id)
        references public.nirnaya_financial_goals(user_id, id) on delete cascade
);

create table if not exists public.nirnaya_transactions (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    import_id uuid not null,
    source_row integer not null check (source_row > 0),
    source_file text,
    transaction_date date not null,
    description text not null,
    category text not null default 'Other',
    transaction_type text not null check (transaction_type in ('Income', 'Expense')),
    amount numeric(14, 2) not null check (amount >= 0),
    created_at timestamptz not null default now(),
    unique (user_id, import_id, source_row)
);

create index if not exists nirnaya_transactions_user_date_idx
    on public.nirnaya_transactions (user_id, transaction_date);

create table if not exists public.nirnaya_document_chunks (
    id uuid primary key default gen_random_uuid(),
    user_id uuid not null references auth.users(id) on delete cascade,
    document_id uuid not null,
    filename text not null,
    chunk_number integer not null check (chunk_number > 0),
    page_number integer,
    content text not null,
    created_at timestamptz not null default now(),
    unique (document_id, chunk_number)
);

alter table public.nirnaya_financial_goals enable row level security;
alter table public.nirnaya_goal_milestones enable row level security;
alter table public.nirnaya_transactions enable row level security;
alter table public.nirnaya_document_chunks enable row level security;

-- RLS policies do not grant table privileges. Signed-in users need explicit
-- CRUD grants; anonymous clients must have no access to these financial rows.
revoke all on table public.nirnaya_financial_goals from anon, authenticated;
revoke all on table public.nirnaya_goal_milestones from anon, authenticated;
revoke all on table public.nirnaya_transactions from anon, authenticated;
revoke all on table public.nirnaya_document_chunks from anon, authenticated;

grant select, insert, update, delete on table public.nirnaya_financial_goals to authenticated;
grant select, insert, update, delete on table public.nirnaya_goal_milestones to authenticated;
grant select, insert, update, delete on table public.nirnaya_transactions to authenticated;
grant select, insert, update, delete on table public.nirnaya_document_chunks to authenticated;

create policy nirnaya_goals_select_own on public.nirnaya_financial_goals
    for select to authenticated using (user_id = (select auth.uid()));
create policy nirnaya_goals_insert_own on public.nirnaya_financial_goals
    for insert to authenticated with check (user_id = (select auth.uid()));
create policy nirnaya_goals_update_own on public.nirnaya_financial_goals
    for update to authenticated using (user_id = (select auth.uid()))
    with check (user_id = (select auth.uid()));
create policy nirnaya_goals_delete_own on public.nirnaya_financial_goals
    for delete to authenticated using (user_id = (select auth.uid()));

create policy nirnaya_milestones_select_own on public.nirnaya_goal_milestones
    for select to authenticated using (user_id = (select auth.uid()));
create policy nirnaya_milestones_insert_own on public.nirnaya_goal_milestones
    for insert to authenticated with check (user_id = (select auth.uid()));
create policy nirnaya_milestones_update_own on public.nirnaya_goal_milestones
    for update to authenticated using (user_id = (select auth.uid()))
    with check (user_id = (select auth.uid()));
create policy nirnaya_milestones_delete_own on public.nirnaya_goal_milestones
    for delete to authenticated using (user_id = (select auth.uid()));

create policy nirnaya_transactions_select_own on public.nirnaya_transactions
    for select to authenticated using (user_id = (select auth.uid()));
create policy nirnaya_transactions_insert_own on public.nirnaya_transactions
    for insert to authenticated with check (user_id = (select auth.uid()));
create policy nirnaya_transactions_update_own on public.nirnaya_transactions
    for update to authenticated using (user_id = (select auth.uid()))
    with check (user_id = (select auth.uid()));
create policy nirnaya_transactions_delete_own on public.nirnaya_transactions
    for delete to authenticated using (user_id = (select auth.uid()));

create policy nirnaya_chunks_select_own on public.nirnaya_document_chunks
    for select to authenticated using (user_id = (select auth.uid()));
create policy nirnaya_chunks_insert_own on public.nirnaya_document_chunks
    for insert to authenticated with check (user_id = (select auth.uid()));
create policy nirnaya_chunks_update_own on public.nirnaya_document_chunks
    for update to authenticated using (user_id = (select auth.uid()))
    with check (user_id = (select auth.uid()));
create policy nirnaya_chunks_delete_own on public.nirnaya_document_chunks
    for delete to authenticated using (user_id = (select auth.uid()));
