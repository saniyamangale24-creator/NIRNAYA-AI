# Supabase setup for NIRNAYA AI

The app exposes email/password sign-in and signup. A Google sign-in button is not currently shown in the UI.

## Find the project URL and public key

1. Open the [NIRNAYA Supabase API Keys page](https://supabase.com/dashboard/project/djlvpflxgkitdfzptxdx/settings/api-keys) while signed in to Supabase.
2. Open **Project Settings > API** (in some dashboard versions, **Settings > Data API** for the URL and **Settings > API Keys** for keys).
3. Copy the **Project URL** and the public **anon** or **publishable** key. These are the client-side values used for sign-in.
4. Do not use or share the `service_role` / secret key in this Streamlit app. It bypasses database row-level security.

## Authentication options

Email/password sign-in is implemented and has been used successfully with this project. The app does not currently expose Google sign-in, so Google OAuth setup is not needed. Email/password sign-in does not require OAuth credentials.

## Email confirmation after account creation

To require users to confirm their address, open **Authentication > Sign In / Providers > Email** in the Supabase dashboard and turn **Confirm email** on. Supabase controls this behavior; the app cannot override it. NIRNAYA then tells a new user to check their inbox and spam folder. The user follows the email link and returns to NIRNAYA to finish verification or sign in.

For the confirmation link to return to a local app, add the local app address under **Authentication > URL Configuration > Redirect URLs**. For example, allow `http://localhost:8501/**` and `http://127.0.0.1:8501/**`. Use the matching public application URL for a deployed app. The redirect must be allow-listed in Supabase.

Supabase's built-in email sender is limited and rate limited. For a demo, use an address supported by the Supabase project's built-in sender and check Supabase Auth logs for `email_address_not_authorized` or `over_email_send_rate_limit` if delivery fails. Custom SMTP is only needed for reliable delivery to a broader set of recipients.

The **Resend confirmation email** button is available for accounts still awaiting confirmation. Supabase's built-in sender has recipient and rate limits, so actual delivery depends on the Supabase project settings and recipient. NIRNAYA reports that a resend was requested; it cannot guarantee inbox delivery.

## Add the values locally

1. Copy `.env.example` to `.env` in the project folder.
2. Set `SUPABASE_URL` to the Project URL. For the current dashboard API Keys page, set `SUPABASE_PUBLISHABLE_KEY` to the publishable key. If you use the legacy anon key, set `SUPABASE_ANON_KEY` instead. Leave the other key variable blank.
3. Keep `.env` private. It is already excluded by `.gitignore`; do not paste its contents into chat or commit it.
4. Restart Streamlit after changing environment configuration.

For a deployment that must not run without login, set `NIRNAYA_REQUIRE_AUTH=true`. Keep it `false` for local development without Supabase.

The project includes a draft schema for user-scoped goals, transactions, and document chunks. Cloud storage is off until the schema is reviewed and applied, then `NIRNAYA_SUPABASE_STORAGE_ENABLED=true` is set. Goal saves and transaction/document saves are explicit; uploads are not automatically copied to Supabase.

## Read-only database preflight

Before considering the draft, run this read-only query in the Supabase SQL Editor. If any target table already exists, stop and review its schema and current policies before using the draft; it assumes these tables are new.

```sql
select
    c.relname as table_name,
    c.relrowsecurity as rls_enabled,
    c.relforcerowsecurity as force_rls
from pg_class c
join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public'
  and c.relkind in ('r', 'p')
  and c.relname in (
      'nirnaya_financial_goals',
      'nirnaya_goal_milestones',
      'nirnaya_transactions',
      'nirnaya_document_chunks'
  )
order by c.relname;

select grantee, table_name, privilege_type
from information_schema.role_table_grants
where table_schema = 'public'
  and table_name in (
      'nirnaya_financial_goals',
      'nirnaya_goal_milestones',
      'nirnaya_transactions',
      'nirnaya_document_chunks'
  )
order by table_name, grantee, privilege_type;

select tablename, policyname, roles, cmd, qual, with_check
from pg_policies
where schemaname = 'public'
  and tablename in (
      'nirnaya_financial_goals',
      'nirnaya_goal_milestones',
      'nirnaya_transactions',
      'nirnaya_document_chunks'
  )
order by tablename, policyname;
```

To confirm configuration without printing secrets, run:

```powershell
@'
from pathlib import Path
from dotenv import load_dotenv
import os
load_dotenv(Path('.env'))
print('SUPABASE_URL configured:', bool(os.getenv('SUPABASE_URL')))
print('SUPABASE_ANON_KEY configured:', bool(os.getenv('SUPABASE_ANON_KEY') or os.getenv('SUPABASE_PUBLISHABLE_KEY')))
'@ | .\.venv\Scripts\python.exe -
```

Expected output is `True` for both after you fill the placeholders. The values themselves are never printed.

## Deployment readiness

The email/password auth screen and protected flow are implemented. For deployment, enable `NIRNAYA_REQUIRE_AUTH=true`, review and apply the storage schema only after the preflight check, and test row-level security with two separate users. The local SQLite store is for local development; multi-user cloud storage remains gated by the Supabase schema and RLS setup.
