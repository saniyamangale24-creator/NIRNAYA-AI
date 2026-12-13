# NIRNAYA AI - consolidated final integrated application
# Consolidates the latest financial accuracy, agentic, upload and goal features.
import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path
import re
import hashlib
import sqlite3
import json
import uuid

from nirnaya_settings import get_bool_setting, get_setting

from document_processor import process_pdf, extract_account_metadata
from transaction_extractor import extract_transactions_from_pdf
from transaction_categorizer import suggest_category
from rag_engine import (
    create_vector_store,
    retrieve_relevant_chunks,
    stream_rag_answer,
)

from finance_tools import (
    calculate_summary,
    calculate_loan_repayment,
    spending_by_category,
    detect_unusual_expenses,
    detect_ml_unusual_expenses,
    answer_financial_question,
)
from nirnaya_auth import (
    create_auth_client,
    exchange_auth_code as supabase_exchange_auth_code,
    get_supabase_config,
    sign_in as supabase_sign_in,
    verify_email_link as supabase_verify_email_link,
    auth_response_user,
    clear_auth_session_state,
    sign_out as supabase_sign_out,
    resend_signup_confirmation as supabase_resend_signup_confirmation,
    sign_up as supabase_sign_up,
    safe_auth_error_message,
    friendly_auth_error_message,
    is_valid_email_address,
    signup_password_error,
)
from assistant_guardrails import (
    GREETING_ANSWER,
    OUT_OF_SCOPE_ANSWER,
    add_grounding_rules,
    is_financial_question,
    is_greeting,
)
from goal_planner import build_purchase_goal_plan, is_purchase_goal_question
from scheme_guidance import (
    build_scheme_recommendation,
    is_scheme_question as _is_scheme_question,
)
from supabase_storage import (
    delete_goal as delete_supabase_goal,
    load_document_chunks as load_supabase_document_chunks,
    save_document_chunks as save_supabase_document_chunks,
    load_goal_milestones as load_supabase_goal_milestones,
    load_goals as load_supabase_goals,
    load_transactions as load_supabase_transactions,
    save_goals as save_supabase_goals,
    save_goal_milestone as save_supabase_goal_milestone,
    save_transactions as save_supabase_transactions,
)

st.set_page_config(
    page_title="NIRNAYA AI | Financial Companion",
    page_icon="₹",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    :root {
        --nirnaya-font-stack: "Inter", "Segoe UI Variable", "Aptos", system-ui, "Segoe UI", sans-serif;
        --nirnaya-warm: #00aeb8;
        --nirnaya-warm-light: #71e2d9;
    }
    .stApp, .stApp button, .stApp input, .stApp textarea, .stApp select {
        font-family: var(--nirnaya-font-stack) !important;
    }
    .stApp { font-size: 1rem; -webkit-font-smoothing: antialiased; text-rendering: optimizeLegibility; }
    .stApp [data-testid="stMarkdownContainer"] { line-height: 1.62; }
    .stApp [data-testid="stCaptionContainer"] {
        font-size: 0.9rem; font-weight: 500; line-height: 1.5;
    }
    .stApp [data-testid="stWidgetLabel"] p,
    .stApp [data-testid="stWidgetLabel"] label {
        font-size: 0.96rem; font-weight: 600; line-height: 1.4;
    }
    .stApp [data-testid="stMarkdownContainer"] small { font-size: 0.88rem; line-height: 1.5; }
    .stApp {
        --nirnaya-accent: var(--primary-color, #5949c8);
        --nirnaya-accent-strong: color-mix(in srgb, var(--nirnaya-accent) 82%, #11152d);
        --nirnaya-border: color-mix(in srgb, var(--text-color) 14%, transparent);
        --nirnaya-accent-soft: color-mix(in srgb, var(--secondary-background-color) 82%, var(--nirnaya-accent) 18%);
        --nirnaya-warm-soft: color-mix(in srgb, var(--secondary-background-color) 84%, var(--nirnaya-warm) 16%);
        --nirnaya-sidebar-tint: color-mix(in srgb, var(--background-color) 64%, var(--nirnaya-accent) 36%);
        --nirnaya-focus: color-mix(in srgb, var(--nirnaya-accent) 27%, transparent);
    }
    .block-container { max-width: 1480px; padding-top: 1.4rem; padding-bottom: 4rem; }
    [data-testid="stMetric"] {
        background: linear-gradient(145deg, var(--secondary-background-color), var(--nirnaya-accent-soft));
        border: 1px solid var(--nirnaya-border);
        border-top: 3px solid var(--nirnaya-accent);
        padding: 1.15rem 1.2rem;
        border-radius: 1rem;
        box-shadow: 0 10px 28px rgba(20, 55, 52, 0.08);
    }
    [data-testid="stMetricLabel"] { font-size: 0.96rem; font-weight: 650; }
    [data-testid="stMetricValue"] { font-weight: 750; }
    h1 { letter-spacing: -0.035em; line-height: 1.15; margin-bottom: 0.35rem; font-weight: 760; }
    h2 { margin-top: 1.45rem; letter-spacing: -0.025em; font-size: 1.6rem; line-height: 1.25; font-weight: 720; }
    h3 { margin-top: 1rem; letter-spacing: -0.012em; font-weight: 680; }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { line-height: 1.5; }
    [data-testid="stExpander"] { border-radius: 0.8rem; }
    [data-testid="stDataFrame"] { border-radius: 0.8rem; overflow: hidden; }
    div.stButton > button, div.stDownloadButton > button {
        border-radius: 0.65rem;
        min-height: 2.6rem;
        font-weight: 650;
    }
    div.stButton > button[kind="primary"] {
        background: var(--nirnaya-accent); border-color: var(--nirnaya-accent); color: #fff;
    }
    div.stButton > button[kind="primary"]:hover {
        background: var(--nirnaya-accent-strong); border-color: var(--nirnaya-accent-strong); color: #fff;
    }
    hr { margin: 1.6rem 0; opacity: 0.38; border-color: var(--nirnaya-border); }
    .nirnaya-jump-nav { display: grid; gap: 0.32rem; margin: 0.5rem 0 1rem; }
    .nirnaya-jump-nav a {
        display: flex; align-items: center; gap: 0.72rem;
        min-height: 2.65rem; padding: 0.56rem 0.72rem;
        border: 1px solid transparent; border-radius: 0.78rem;
        color: var(--text-color); text-decoration: none;
        font-size: 0.96rem; font-weight: 620; line-height: 1.3;
        transition: background 160ms ease, border-color 160ms ease,
                    transform 160ms ease, box-shadow 160ms ease;
    }
    .nirnaya-nav-icon {
        width: 1.16rem; height: 1.16rem; flex: 0 0 1.16rem;
        color: color-mix(in srgb, var(--nirnaya-accent) 78%, var(--text-color));
        transition: color 160ms ease, transform 160ms ease;
    }
    .nirnaya-jump-nav a:hover {
        background: linear-gradient(110deg, var(--nirnaya-accent-soft), var(--nirnaya-warm-soft));
        border-color: var(--nirnaya-border);
        box-shadow: 0 5px 16px rgba(15, 25, 55, 0.12);
        transform: translateX(3px);
    }
    .nirnaya-jump-nav a:hover .nirnaya-nav-icon { color: var(--nirnaya-accent); transform: scale(1.08); }
    .nirnaya-jump-nav a:active { transform: scale(0.985); }
    .nirnaya-jump-nav a:focus-visible {
        outline: 2px solid var(--nirnaya-accent); outline-offset: 2px;
        background: var(--nirnaya-accent-soft);
    }
    @media (prefers-reduced-motion: reduce) {
        .nirnaya-jump-nav a, .nirnaya-nav-icon { transition: none; }
    }
    .st-key-nirnaya-auth-page { max-width: 1180px; margin: 0.35rem auto 0; }
    .stApp:has(.st-key-nirnaya-auth-page) .block-container { padding-top: 3.25rem !important; padding-bottom: 1.5rem !important; }
    .stApp:has(.st-key-nirnaya-auth-page) [data-testid="stMain"] { overflow-y: auto !important; touch-action: pan-y; overscroll-behavior-y: contain; }
    .st-key-nirnaya-auth-page [data-testid="stImage"] { margin-bottom: 0.15rem; }
    .st-key-nirnaya-auth-page [data-testid="stImage"] img { filter: drop-shadow(0 10px 18px rgba(57, 70, 150, 0.2)); }
    .nirnaya-dashboard-hero {
        display: flex; align-items: center; justify-content: space-between; gap: 2rem;
        margin: 0.1rem 0 1.3rem; padding: 1.8rem 2rem;
        border: 1px solid var(--nirnaya-border); border-left: 5px solid var(--nirnaya-accent);
        border-radius: 1.2rem; color: var(--text-color);
        background:
            radial-gradient(ellipse at 92% 8%, color-mix(in srgb, var(--nirnaya-warm) 14%, transparent), transparent 34%),
            linear-gradient(125deg, var(--nirnaya-accent-soft), var(--secondary-background-color) 68%, var(--nirnaya-warm-soft));
        box-shadow: 0 16px 40px rgba(20, 55, 52, 0.09);
    }
    .nirnaya-dashboard-hero h1 { color: var(--text-color); margin: 0.12rem 0 0.4rem; font-size: clamp(2rem, 3vw, 2.75rem); }
    .nirnaya-dashboard-hero p:not(.nirnaya-hero-kicker) { color: var(--text-color); opacity: 0.78; margin: 0; max-width: 62ch; }
    .nirnaya-hero-kicker { color: var(--text-color); opacity: 0.78; font-size: 0.8rem; font-weight: 780; letter-spacing: 0.12em; text-transform: uppercase; margin: 0 0 0.45rem; }
    .nirnaya-hero-status { flex: 0 0 auto; max-width: 18rem; padding: 0.85rem 1rem; border: 1px solid var(--nirnaya-border); border-radius: 0.9rem; background: color-mix(in srgb, var(--background-color) 78%, var(--nirnaya-accent) 22%); color: var(--text-color); font-size: 0.96rem; font-weight: 550; }
    .nirnaya-upload-heading { margin: 0 0 0.9rem; padding: 1.15rem 1.3rem; border: 1px solid var(--nirnaya-border); border-left: 5px solid var(--nirnaya-warm); border-radius: 0.95rem; background: linear-gradient(115deg, var(--nirnaya-warm-soft), var(--secondary-background-color) 62%, var(--nirnaya-accent-soft)); }
    .nirnaya-upload-heading p { margin: 0.22rem 0 0; color: var(--text-color); opacity: 0.78; }
    .nirnaya-upload-heading h2 { margin: 0; color: var(--text-color); font-size: 1.35rem; font-weight: 720; }
    .nirnaya-upload-kicker { color: var(--text-color) !important; font-size: 0.8rem; font-weight: 780; letter-spacing: 0.1em; text-transform: uppercase; }
    .nirnaya-upload-helper { color: var(--text-color); opacity: 0.82; font-size: 0.92rem; }
    .nirnaya-overview-card { min-height: 11.5rem; padding: 1.15rem 1.2rem; border: 1px solid var(--nirnaya-border); border-radius: 1rem; background: linear-gradient(145deg, var(--secondary-background-color), var(--nirnaya-accent-soft)); box-shadow: 0 10px 28px rgba(20, 55, 52, 0.06); }
    .nirnaya-overview-card h3 { margin: 0 0 0.55rem; font-size: 1.03rem; }
    .nirnaya-agent-grid { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 0.65rem; margin: 0.75rem 0 0.55rem; }
    .nirnaya-agent-card { min-height: 6.4rem; padding: 0.9rem; border: 1px solid var(--nirnaya-border); border-top: 2px solid color-mix(in srgb, var(--nirnaya-accent) 62%, var(--nirnaya-warm)); border-radius: 0.9rem; background: linear-gradient(145deg, var(--nirnaya-accent-soft), var(--secondary-background-color) 72%, var(--nirnaya-warm-soft)); box-shadow: 0 8px 22px rgba(20, 55, 52, 0.05); }
    .nirnaya-agent-card strong { display: block; margin-bottom: 0.32rem; font-size: 0.96rem; font-weight: 700; }
    .nirnaya-agent-card span { display: block; font-size: 0.88rem; opacity: 0.82; line-height: 1.5; }
    .nirnaya-hero-action { display: inline-flex; margin-top: 1rem; padding: 0.62rem 0.9rem; border: 1px solid var(--nirnaya-border); border-radius: 0.75rem; color: var(--text-color) !important; font-weight: 700; text-decoration: none !important; background: var(--secondary-background-color); box-shadow: 0 6px 16px rgba(20, 55, 52, 0.07); }
    .nirnaya-hero-action:hover { border-color: var(--nirnaya-accent); box-shadow: 0 0 0 3px var(--nirnaya-focus); }
    .nirnaya-inline-link { color: var(--nirnaya-accent) !important; font-weight: 700; text-decoration: none !important; }
    .nirnaya-inline-link:hover { color: var(--nirnaya-warm) !important; text-decoration: underline !important; }
    .nirnaya-auth-brand { padding: 0.35rem 1.1rem 0.35rem 0.45rem; }
    .nirnaya-auth-eyebrow {
        color: var(--text-color); opacity: 0.82; font-size: 0.8rem; font-weight: 780;
        letter-spacing: 0.13em; text-transform: uppercase; margin: 0 0 0.75rem;
    }
    .nirnaya-auth-brand h1 {
        font-size: clamp(2.05rem, 3vw, 2.9rem); line-height: 1.1;
        letter-spacing: -0.04em; margin: 0 0 0.65rem; max-width: 20ch;
    }
    .nirnaya-auth-copy { font-size: 1.04rem; line-height: 1.6; opacity: 0.84; max-width: 42ch; }
    .nirnaya-auth-tags { display: flex; flex-wrap: wrap; gap: 0.45rem; margin-top: 0.9rem; }
    .nirnaya-auth-tags span {
        border: 1px solid var(--nirnaya-border); border-radius: 999px;
        padding: 0.42rem 0.76rem; font-size: 0.9rem; font-weight: 550; color: var(--text-color); background: var(--nirnaya-accent-soft);
    }
    .st-key-nirnaya-auth-card {
        padding: 0.95rem 1.1rem 0.85rem;
        border: 1px solid var(--nirnaya-border);
        border-radius: 1.2rem;
        background: var(--secondary-background-color);
        box-shadow: 0 18px 48px rgba(20, 55, 52, 0.1);
    }
    .nirnaya-auth-card-heading { margin-bottom: 0.55rem; }
    .nirnaya-auth-card-heading h2 { margin: 0 0 0.25rem; padding: 0; border: 0; letter-spacing: -0.03em; }
    .nirnaya-auth-card-heading p:last-child { margin: 0; opacity: 0.7; }
    .st-key-nirnaya-auth-card [data-testid="stTextInput"] input { min-height: 2.45rem; border-radius: 0.65rem; }
    .st-key-nirnaya-auth-card [data-testid="stForm"] { padding: 0.1rem 0; }
    .st-key-nirnaya-auth-card [data-baseweb="tab-list"] { gap: 0.35rem; }
    .st-key-nirnaya-auth-card [data-baseweb="tab"] { border-radius: 0.6rem 0.6rem 0 0; }
    .nirnaya-auth-divider {
        display: flex; align-items: center; gap: 0.75rem;
        margin: 0.85rem 0 0.4rem; font-size: 0.8rem;
        font-weight: 700; letter-spacing: 0.08em; opacity: 0.78;
    }
    .nirnaya-auth-divider::before, .nirnaya-auth-divider::after {
        content: ""; height: 1px; flex: 1; background: rgba(120, 140, 150, 0.3);
    }
    @media (max-width: 760px) {
        .nirnaya-dashboard-hero { align-items: flex-start; flex-direction: column; gap: 1rem; padding: 1.25rem; }
        .nirnaya-agent-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
        .st-key-nirnaya-auth-page { margin-top: 0.25rem; }
        .st-key-nirnaya-auth-page [data-testid="stHorizontalBlock"] { flex-direction: column; }
        .st-key-nirnaya-auth-page [data-testid="column"] { width: 100% !important; flex: 1 1 100% !important; }
        .nirnaya-auth-brand { padding: 0 0 0.35rem; }
        .nirnaya-auth-brand h1 { font-size: 2.05rem; max-width: 24ch; }
        .st-key-nirnaya-auth-card { padding: 0.8rem; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

BASE_DIR = Path(__file__).resolve().parent
BRAND_MARK_PATH = BASE_DIR / "assets" / "nirnaya-brand-mark.png"
BRAND_MARK_DATA = BRAND_MARK_PATH.read_bytes() if BRAND_MARK_PATH.is_file() else None

supabase_config = get_supabase_config()
authenticated_user_id = st.session_state.get("nirnaya_authenticated_user_id")
try:
    require_auth = get_bool_setting(
        "NIRNAYA_REQUIRE_AUTH", default=False, strict=True
    )
    supabase_storage_enabled = get_bool_setting(
        "NIRNAYA_SUPABASE_STORAGE_ENABLED", default=False, strict=True
    )
except ValueError as exc:
    st.error(f"Invalid deployment setting: {exc}")
    st.stop()

if require_auth and not supabase_config:
    st.error(
        "Authentication is required, but Supabase is not configured. "
        "Set SUPABASE_URL and SUPABASE_ANON_KEY (or SUPABASE_PUBLISHABLE_KEY)."
    )
    st.stop()

if supabase_config:
    if authenticated_user_id:
        auth_client = st.session_state.get("nirnaya_supabase_client")
        if auth_client is None:
            clear_auth_session_state(st.session_state)
            st.rerun()
        st.sidebar.caption("Signed in to your NIRNAYA account")
        if st.sidebar.button("Sign out", key="nirnaya_sign_out"):
            try:
                supabase_sign_out(auth_client)
            finally:
                clear_auth_session_state(st.session_state)
                st.rerun()
        auth_notice = st.session_state.pop("nirnaya_auth_notice", None)
        if auth_notice:
            st.success(auth_notice)
    else:
        try:
            auth_client = st.session_state.get("nirnaya_supabase_client")
            if auth_client is None:
                auth_client = create_auth_client(*supabase_config)
                st.session_state["nirnaya_supabase_client"] = auth_client
        except ImportError:
            st.error("Supabase support is not installed. Run: pip install -r requirements.txt")
            st.stop()

        email_token_hash = st.query_params.get("token_hash")
        if email_token_hash:
            try:
                email_response = supabase_verify_email_link(
                    auth_client, email_token_hash
                )
                email_user = auth_response_user(email_response)
                email_session = getattr(email_response, "session", None)
                if email_session and email_user and getattr(email_user, "id", None):
                    st.session_state["nirnaya_authenticated_user_id"] = str(email_user.id)
                    st.session_state.pop("nirnaya_pending_signup_email", None)
                    st.session_state["nirnaya_auth_notice"] = "Email link verified. You are signed in."
                    st.query_params.clear()
                    st.rerun()
                st.error("The email link did not establish a sign-in session. Request a fresh link and try again.")
            except Exception as exc:
                st.error(f"Email confirmation link failed: {safe_auth_error_message(exc)}")
                st.query_params.clear()

        auth_code = st.query_params.get("code")
        if auth_code:
            try:
                auth_response = supabase_exchange_auth_code(auth_client, auth_code)
                auth_user = auth_response_user(auth_response)
                auth_session = getattr(auth_response, "session", None)
                if auth_session and auth_user and getattr(auth_user, "id", None):
                    st.session_state["nirnaya_authenticated_user_id"] = str(auth_user.id)
                    st.session_state.pop("nirnaya_pending_signup_email", None)
                    st.session_state["nirnaya_auth_notice"] = (
                        "Email confirmed. You are signed in to NIRNAYA."
                    )
                    st.query_params.clear()
                    st.rerun()
                st.error("The confirmation link did not establish a sign-in session. Return here and sign in.")
            except Exception as exc:
                st.error(f"Email confirmation could not be completed: {safe_auth_error_message(exc)}")
            finally:
                st.query_params.clear()

        with st.container(key="nirnaya-auth-page"):
            brand_column, form_column = st.columns(
                [1.05, 1], gap="large", vertical_alignment="center"
            )
            with brand_column:
                if BRAND_MARK_DATA:
                    st.image(BRAND_MARK_DATA, width=155)
                st.markdown(
                    """
                    <section class="nirnaya-auth-brand">
                      <p class="nirnaya-auth-eyebrow">NIRNAYA AI · FINANCIAL COMPANION</p>
                      <h1>Make your money feel more manageable.</h1>
                      <p class="nirnaya-auth-copy">
                        Bring your spending, goals, and financial guidance together
                        in one clear place.
                      </p>
                      <div class="nirnaya-auth-tags">
                        <span>Spending overview</span>
                        <span>Savings goals</span>
                        <span>Financial insights</span>
                      </div>
                    </section>
                    """,
                    unsafe_allow_html=True,
                )
            with form_column:
                with st.container(key="nirnaya-auth-card", border=True):
                    st.markdown(
                        """
                        <div class="nirnaya-auth-card-heading">
                          <p class="nirnaya-auth-eyebrow">Secure account access</p>
                          <h2>Welcome to NIRNAYA</h2>
                          <p>Sign in or create an account to continue.</p>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    auth_notice = st.session_state.get("nirnaya_auth_notice")
                    if auth_notice:
                        st.info(auth_notice)
                    pending_login_email = st.session_state.pop(
                        "nirnaya_pending_login_email", None
                    )
                    if pending_login_email:
                        st.session_state["nirnaya_login_email"] = pending_login_email
                    sign_in_tab, sign_up_tab = st.tabs(["Sign in", "Create account"])
                    with sign_in_tab:
                        with st.form("nirnaya_supabase_sign_in"):
                            login_email = st.text_input("Email", key="nirnaya_login_email")
                            login_password = st.text_input(
                                "Password", type="password", key="nirnaya_login_password"
                            )
                            submitted_login = st.form_submit_button(
                                "Sign in", type="primary", width="stretch"
                            )
                        if submitted_login:
                            try:
                                auth_response = supabase_sign_in(
                                    auth_client, login_email, login_password
                                )
                                auth_user = auth_response_user(auth_response)
                                if (
                                    not getattr(auth_response, "session", None)
                                    or not auth_user
                                    or not getattr(auth_user, "id", None)
                                ):
                                    st.error("Sign-in did not return an authenticated user.")
                                else:
                                    st.session_state["nirnaya_authenticated_user_id"] = str(
                                        auth_user.id
                                    )
                                    st.session_state.pop("nirnaya_pending_signup_email", None)
                                    st.session_state["nirnaya_auth_notice"] = "Signed in successfully."
                                    st.rerun()
                            except Exception as exc:
                                st.error(f"Sign-in failed: {friendly_auth_error_message(exc)}")
                        st.caption(
                            "No confirmation email? Enter your email above to request another."
                        )
                        if st.button(
                            "Resend confirmation email",
                            key="nirnaya_resend_confirmation",
                            width="stretch",
                        ):
                            if not login_email.strip():
                                st.warning("Enter your email address first.")
                            else:
                                try:
                                    supabase_resend_signup_confirmation(auth_client, login_email)
                                    st.success(
                                        "If confirmation is pending, a new email was requested. "
                                        "Check your inbox and spam folder."
                                    )
                                except Exception as exc:
                                    st.error(f"Resend failed: {safe_auth_error_message(exc)}")
                    with sign_up_tab:
                        with st.form("nirnaya_supabase_sign_up"):
                            signup_email = st.text_input("Email", key="nirnaya_signup_email")
                            signup_password = st.text_input(
                                "Password", type="password", key="nirnaya_signup_password"
                            )
                            signup_confirm = st.text_input(
                                "Confirm password", type="password", key="nirnaya_signup_confirm"
                            )
                            st.caption(
                                "Use at least 8 characters with uppercase, lowercase, and a number."
                            )
                            submitted_signup = st.form_submit_button(
                                "Create account", type="primary", width="stretch"
                            )
                        if submitted_signup:
                            signup_email = signup_email.strip()
                            st.session_state.pop("nirnaya_auth_notice", None)
                            if not is_valid_email_address(signup_email):
                                st.error("Enter a valid email address, such as name@example.com.")
                            elif signup_password != signup_confirm:
                                st.error("The passwords do not match.")
                            elif password_error := signup_password_error(signup_password):
                                st.warning(password_error)
                            else:
                                try:
                                    callback_url = get_setting("APP_URL", "http://localhost:8501").rstrip("/")
                                    auth_response = supabase_sign_up(
                                        auth_client,
                                        signup_email,
                                        signup_password,
                                        redirect_to=callback_url,
                                    )
                                    auth_user = auth_response_user(auth_response)
                                    signup_session = getattr(auth_response, "session", None)
                                    if signup_session and auth_user and getattr(auth_user, "id", None):
                                        try:
                                            supabase_sign_out(auth_client)
                                        except Exception:
                                            pass
                                        st.session_state.pop("nirnaya_authenticated_user_id", None)
                                        st.session_state["nirnaya_pending_login_email"] = signup_email
                                        st.session_state["nirnaya_auth_notice"] = (
                                            "The account was created, but Supabase returned an active session. "
                                            "This means email confirmation is disabled and no confirmation email was required. "
                                            "To require confirmation before sign-in, enable Confirm email in Supabase Auth settings. "
                                            "Your account was not deleted."
                                        )
                                        st.rerun()
                                    elif auth_user and getattr(auth_user, "id", None):
                                        st.session_state["nirnaya_pending_signup_email"] = signup_email
                                        st.session_state["nirnaya_pending_login_email"] = signup_email
                                        st.session_state["nirnaya_auth_notice"] = (
                                            "Account created. Check your inbox and spam folder for the Supabase confirmation email. "
                                            "Open its confirmation link, then return here and sign in. If the link brings you back "
                                            "to NIRNAYA automatically, the app will finish signing you in."
                                        )
                                        st.rerun()
                                    else:
                                        st.info(
                                            "Supabase did not confirm a new account. If you have already signed up with "
                                            "this email, use the Sign in tab. Otherwise check the email address and try again."
                                        )
                                except Exception as exc:
                                    friendly_message = friendly_auth_error_message(exc)
                                    if friendly_message.startswith("An account may already exist"):
                                        st.info(friendly_message)
                                    elif friendly_message.startswith("Too many"):
                                        st.warning(friendly_message)
                                    else:
                                        st.error(friendly_message)
    if not st.session_state.get("nirnaya_authenticated_user_id"):
        st.stop()
    authenticated_user_id = st.session_state["nirnaya_authenticated_user_id"]
    goal_db_suffix = hashlib.sha256(authenticated_user_id.encode("utf-8")).hexdigest()[:24]
    GOALS_DB_PATH = BASE_DIR / "data" / f"nirnaya_goals_{goal_db_suffix}.db"
else:
    # Local development mode; shared SQLite goals are unsuitable for deployment.
    GOALS_DB_PATH = BASE_DIR / "data" / "nirnaya_goals.db"


def _load_saved_financial_goals():
    """Load the saved goal list from the local SQLite database."""
    if authenticated_user_id and supabase_storage_enabled:
        try:
            return load_supabase_goals(
                st.session_state["nirnaya_supabase_client"],
                authenticated_user_id,
            )
        except Exception as error:
            st.error("Goals could not be loaded from Supabase. Check the approved schema and RLS policies.")
            st.caption(f"Technical details: {type(error).__name__}")
            return []
    try:
        GOALS_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(GOALS_DB_PATH) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS financial_goals (
                    goal_name TEXT PRIMARY KEY COLLATE NOCASE,
                    target_amount REAL NOT NULL,
                    saved_amount REAL NOT NULL,
                    monthly_contribution REAL NOT NULL
                )
                """
            )
            rows = connection.execute(
                """
                SELECT goal_name, target_amount, saved_amount, monthly_contribution
                FROM financial_goals ORDER BY rowid
                """
            ).fetchall()
        return [
            {"name": row[0], "target": float(row[1]),
             "saved": float(row[2]), "monthly": float(row[3])}
            for row in rows
        ]
    except (sqlite3.Error, OSError, ValueError) as error:
        st.warning(f"Saved goals could not be loaded from the local database: {error}")
        return []


def _get_goal_milestones(goal_name):
    """Return milestone percentages already announced for a goal."""
    if authenticated_user_id and supabase_storage_enabled:
        try:
            cache_key = "nirnaya_goal_milestones_by_name"
            owner_key = "nirnaya_goal_milestones_cache_owner"
            milestones_by_name = st.session_state.get(cache_key)
            if (
                st.session_state.get(owner_key) != str(authenticated_user_id)
                or not isinstance(milestones_by_name, dict)
            ):
                milestones_by_name = load_supabase_goal_milestones(
                    st.session_state["nirnaya_supabase_client"],
                    authenticated_user_id,
                )
                st.session_state[cache_key] = milestones_by_name
                st.session_state[owner_key] = str(authenticated_user_id)

            requested_name = str(goal_name).strip().casefold()
            for saved_name, percentages in milestones_by_name.items():
                if str(saved_name).strip().casefold() == requested_name:
                    return set(percentages)
            return set()
        except Exception as error:
            st.error("Goal milestones could not be loaded from Supabase.")
            st.caption(f"Technical details: {type(error).__name__}")
            return set()

    try:
        GOALS_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(GOALS_DB_PATH) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS goal_milestones (
                    goal_name TEXT NOT NULL COLLATE NOCASE,
                    milestone_percent INTEGER NOT NULL,
                    PRIMARY KEY (goal_name, milestone_percent)
                )
                """
            )
            rows = connection.execute(
                "SELECT milestone_percent FROM goal_milestones WHERE goal_name = ?",
                (str(goal_name),),
            ).fetchall()
        return {int(row[0]) for row in rows}
    except (sqlite3.Error, OSError, ValueError):
        return set()


def _record_goal_milestone(goal_name, milestone_percent):
    """Persist a milestone announcement so it is not repeated on every rerun."""
    if authenticated_user_id and supabase_storage_enabled:
        try:
            saved = save_supabase_goal_milestone(
                st.session_state["nirnaya_supabase_client"],
                authenticated_user_id,
                goal_name,
                milestone_percent,
            )
            if saved:
                cache_key = "nirnaya_goal_milestones_by_name"
                if (
                    st.session_state.get("nirnaya_goal_milestones_cache_owner")
                    == str(authenticated_user_id)
                    and isinstance(st.session_state.get(cache_key), dict)
                ):
                    cached = st.session_state[cache_key]
                    cache_name = next(
                        (
                            name for name in cached
                            if str(name).strip().casefold()
                            == str(goal_name).strip().casefold()
                        ),
                        str(goal_name),
                    )
                    cached.setdefault(cache_name, set()).add(int(milestone_percent))
            return saved
        except Exception as error:
            st.error("Goal milestone could not be saved to Supabase.")
            st.caption(f"Technical details: {type(error).__name__}")
            return False

    try:
        GOALS_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(GOALS_DB_PATH) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS goal_milestones (
                    goal_name TEXT NOT NULL COLLATE NOCASE,
                    milestone_percent INTEGER NOT NULL,
                    PRIMARY KEY (goal_name, milestone_percent)
                )
                """
            )
            connection.execute(
                """
                INSERT OR IGNORE INTO goal_milestones (goal_name, milestone_percent)
                VALUES (?, ?)
                """,
                (str(goal_name), int(milestone_percent)),
            )
        return True
    except (sqlite3.Error, OSError, ValueError):
        return False


def _save_financial_goals(goals):
    """Insert or update supplied goals without wiping unrelated database rows."""
    if authenticated_user_id and supabase_storage_enabled:
        try:
            save_supabase_goals(
                st.session_state["nirnaya_supabase_client"],
                authenticated_user_id,
                goals,
            )
            return True
        except Exception as error:
            st.error("Goals could not be saved to Supabase. Check the approved schema and RLS policies.")
            st.caption(f"Technical details: {type(error).__name__}")
            return False
    try:
        GOALS_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(GOALS_DB_PATH) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS financial_goals (
                    goal_name TEXT PRIMARY KEY COLLATE NOCASE,
                    target_amount REAL NOT NULL,
                    saved_amount REAL NOT NULL,
                    monthly_contribution REAL NOT NULL
                )
                """
            )
            connection.executemany(
                """
                INSERT INTO financial_goals
                (goal_name, target_amount, saved_amount, monthly_contribution)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(goal_name) DO UPDATE SET
                    target_amount = excluded.target_amount,
                    saved_amount = excluded.saved_amount,
                    monthly_contribution = excluded.monthly_contribution
                """,
                [
                    (str(goal["name"]), float(goal["target"]),
                     float(goal["saved"]), float(goal["monthly"]))
                    for goal in goals
                ],
            )
        return True
    except (sqlite3.Error, OSError, ValueError, KeyError) as error:
        st.error(f"Could not save financial goals to SQLite: {error}")
        return False


def _delete_saved_financial_goal(goal_name):
    """Delete only the goal the user explicitly chose to remove."""
    if authenticated_user_id and supabase_storage_enabled:
        try:
            delete_supabase_goal(
                st.session_state["nirnaya_supabase_client"],
                authenticated_user_id,
                goal_name,
            )
            with sqlite3.connect(GOALS_DB_PATH) as connection:
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS goal_milestones (
                        goal_name TEXT NOT NULL COLLATE NOCASE,
                        milestone_percent INTEGER NOT NULL,
                        PRIMARY KEY (goal_name, milestone_percent)
                    )
                    """
                )
                connection.execute(
                    "DELETE FROM goal_milestones WHERE goal_name = ?",
                    (str(goal_name),),
                )
            cache = st.session_state.get("nirnaya_goal_milestones_by_name")
            if isinstance(cache, dict):
                for saved_name in list(cache):
                    if str(saved_name).strip().casefold() == str(goal_name).strip().casefold():
                        cache.pop(saved_name, None)
            return True
        except Exception as error:
            st.error("The selected goal could not be deleted. Check the approved schema and RLS policies.")
            st.caption(f"Technical details: {type(error).__name__}")
            return False
    try:
        with sqlite3.connect(GOALS_DB_PATH) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS goal_milestones (
                    goal_name TEXT NOT NULL COLLATE NOCASE,
                    milestone_percent INTEGER NOT NULL,
                    PRIMARY KEY (goal_name, milestone_percent)
                )
                """
            )
            connection.execute(
                "DELETE FROM financial_goals WHERE goal_name = ?",
                (str(goal_name),),
            )
            connection.execute(
                "DELETE FROM goal_milestones WHERE goal_name = ?",
                (str(goal_name),),
            )
        return True
    except sqlite3.Error as error:
        st.error(f"Could not delete the selected goal: {error}")
        return False


DATA_FILE = BASE_DIR / "data" / "sample_transactions.csv"


@st.cache_data(show_spinner=False)
def _cached_ml_anomaly_detection(consumption_transactions, contamination=0.05):
    """Cache Isolation Forest results for identical transaction data."""
    return detect_ml_unusual_expenses(
        consumption_transactions,
        contamination=contamination,
    )


def _expense_transaction_count(transactions):
    """Count expense rows while accepting common transaction-type labels."""
    if transactions is None or transactions.empty or "type" not in transactions.columns:
        return 0
    types = transactions["type"].astype(str).str.strip().str.lower()
    return int(types.isin(["expense", "debit", "withdrawal", "payment", "dr"]).sum())




def _is_savings_or_transfer_row(row):
    """Identify savings transfers/internal transfers that are not consumption."""
    category = str(row.get("category", "")).strip().lower()
    description = str(row.get("description", "")).strip().lower()
    transfer_terms = (
        "savings", "saving transfer", "monthly savings", "investment transfer",
        "mutual fund sip", "sip transfer", "self transfer", "own account transfer",
        "internal transfer", "fund transfer",
    )
    return (
        category in {"saving", "savings", "investment", "investments", "transfer", "transfers"}
        or any(term in description for term in transfer_terms)
    )


def _savings_transfer_mask(transactions):
    """Vectorized transfer classification for transaction DataFrames."""
    if transactions is None or transactions.empty:
        return pd.Series(False, index=[] if transactions is None else transactions.index)
    if "category" in transactions.columns:
        categories = transactions["category"].fillna("").astype(str).str.strip().str.lower()
    else:
        categories = pd.Series("", index=transactions.index)
    if "description" in transactions.columns:
        descriptions = transactions["description"].fillna("").astype(str).str.lower()
    else:
        descriptions = pd.Series("", index=transactions.index)
    category_mask = categories.isin(
        {"saving", "savings", "investment", "investments", "transfer", "transfers"}
    )
    description_mask = descriptions.str.contains(
        r"savings|saving transfer|monthly savings|investment transfer|"
        r"mutual fund sip|sip transfer|self transfer|own account transfer|"
        r"internal transfer|fund transfer",
        regex=True,
        na=False,
    )
    return category_mask | description_mask


def _consumption_expense_view(transactions):
    """Return expense transactions excluding identifiable savings/internal transfers."""
    if transactions is None or transactions.empty or "type" not in transactions.columns:
        return pd.DataFrame(columns=[] if transactions is None else transactions.columns)
    data = transactions.copy()
    types = data["type"].astype(str).str.strip().str.lower()
    data = data[types.isin(["expense", "debit", "withdrawal", "payment", "dr"])].copy()
    if data.empty:
        return data
    transfer_mask = _savings_transfer_mask(data)
    return data.loc[~transfer_mask].copy()


def _financial_analysis_view(transactions):
    """Keep income rows and only genuine consumption expenses for cash-flow analysis."""
    if transactions is None or transactions.empty or "type" not in transactions.columns:
        return transactions.copy() if transactions is not None else pd.DataFrame()
    data = transactions.copy()
    types = data["type"].astype(str).str.strip().str.lower()
    expense_mask = types.isin(["expense", "debit", "withdrawal", "payment", "dr"])
    if expense_mask.any():
        expense_rows = data.loc[expense_mask]
        transfer_mask = _savings_transfer_mask(expense_rows)
        data = pd.concat([data.loc[~expense_mask], expense_rows.loc[~transfer_mask]], ignore_index=True)
    return data


@st.cache_data(show_spinner=False)
def detect_recurring_expenses(transactions):
    """
    Identify possible recurring expenses from repeated descriptions, dates,
    and reasonably stable amounts. This is a heuristic, not a guarantee.
    """
    required = {"date", "description", "amount", "type"}
    if transactions is None or transactions.empty or not required.issubset(transactions.columns):
        return pd.DataFrame()

    data = _consumption_expense_view(transactions)
    data["date"] = pd.to_datetime(data["date"], errors="coerce")
    data["amount"] = pd.to_numeric(data["amount"], errors="coerce")
    type_values = data["type"].astype(str).str.strip().str.lower()
    data = data[
        type_values.isin(["expense", "debit", "withdrawal", "payment", "dr"])
        & data["date"].notna()
        & data["amount"].notna()
        & (data["amount"] > 0)
    ].copy()

    if data.empty:
        return pd.DataFrame()

    def normalize_description(value):
        text = str(value).lower().strip()
        text = re.sub(r"\b\d{4,}\b", " ", text)
        text = re.sub(r"[^a-z0-9 ]+", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text or "unknown transaction"

    data["_merchant_key"] = data["description"].map(normalize_description)
    results = []

    for merchant, group in data.groupby("_merchant_key"):
        group = group.sort_values("date")
        if len(group) < 2:
            continue

        dates = group["date"].drop_duplicates().sort_values()
        intervals = dates.diff().dropna().dt.days
        if intervals.empty:
            continue

        median_interval = float(intervals.median())
        cadence = None
        if 5 <= median_interval <= 10:
            cadence = "Weekly"
        elif 11 <= median_interval <= 18:
            cadence = "Fortnightly"
        elif 20 <= median_interval <= 40:
            cadence = "Monthly"
        elif 80 <= median_interval <= 100:
            cadence = "Quarterly"

        if cadence is None:
            continue

        amounts = group.groupby(group["date"].dt.date)["amount"].sum()
        mean_amount = float(amounts.mean())
        if mean_amount <= 0:
            continue
        variation = float(amounts.std(ddof=0) / mean_amount) if len(amounts) > 1 else 0.0
        if variation > 0.15:
            continue

        descriptions = group["description"].astype(str).str.strip()
        display_name = descriptions.mode().iloc[0] if not descriptions.mode().empty else merchant
        occurrence_count = int(len(amounts))
        confidence = "Higher" if occurrence_count >= 3 and variation <= 0.08 else "Possible"

        results.append({
            "Expense": display_name,
            "Frequency": cadence,
            "Occurrences": occurrence_count,
            "Average payment": round(mean_amount, 2),
            "Estimated monthly cost": round(
                mean_amount * (30.4375 / max(median_interval, 1)), 2
            ),
            "Amount variation": f"{variation * 100:.1f}%",
            "Detection strength": confidence,
            "Last payment": pd.to_datetime(max(group["date"])).date(),
        })

    if not results:
        return pd.DataFrame()

    return pd.DataFrame(results).sort_values(
        "Estimated monthly cost", ascending=False
    ).reset_index(drop=True)

def _get_gemini_api_key():
    """Read the Gemini key from env, Streamlit secrets, or local .env."""
    key = get_setting("GEMINI_API_KEY") or get_setting("GOOGLE_API_KEY")
    if key:
        return key.strip().strip('"').strip("'")

    env_path = BASE_DIR / ".env"
    if env_path.exists():
        try:
            for line in env_path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                name, value = line.split("=", 1)
                if name.strip() in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
                    return value.strip().strip('"').strip("'")
        except OSError:
            pass
    return None


@st.cache_resource(show_spinner=False)
def _get_gemini_client(api_key):
    """Reuse the Gemini client and its HTTP connection pool between questions."""
    from google import genai
    from google.genai import types

    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=12000),
    )


def _stream_gemini_copilot(prompt):
    """Stream a concise Gemini answer so it appears progressively in Streamlit."""
    api_key = _get_gemini_api_key()
    if not api_key:
        raise RuntimeError(
            "Gemini API key was not found. Configure GEMINI_API_KEY in your local .env "
            "file or Streamlit secrets."
        )

    try:
        from google.genai import types
    except ImportError as exc:
        raise RuntimeError(
            "The Gemini SDK is missing. In the VS Code terminal run: pip install -U google-genai"
        ) from exc

    # Use a lower-latency model for interactive answers; allow a .env override.
    model_name = str(
        get_setting("GEMINI_FAST_MODEL", "gemini-3.5-flash-lite")
    ).strip()
    client = _get_gemini_client(api_key)

    stream = client.models.generate_content_stream(
        model=model_name,
        contents=add_grounding_rules(prompt),
        config=types.GenerateContentConfig(
            temperature=0.1,
            max_output_tokens=400,
        ),
    )

    received_text = False
    for chunk in stream:
        text_chunk = getattr(chunk, "text", None)
        if text_chunk:
            received_text = True
            yield text_chunk

    if not received_text:
        raise RuntimeError(
            "Gemini returned an empty response. Check the model name, API access, and quota."
        )

# --------------------------------------------------
# THEME-AWARE DESIGN
# --------------------------------------------------

st.markdown(
    """
    <style>
    .stApp { background: var(--background-color); color: var(--text-color); }
    [data-testid="stHeader"] { background: var(--background-color); border-bottom: 1px solid var(--nirnaya-border); }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, var(--nirnaya-sidebar-tint), var(--secondary-background-color));
        border-right: 1px solid var(--nirnaya-border);
    }
    .block-container { padding-top: 1.5rem; padding-bottom: 4rem; max-width: 1480px; }
    h1, h2, h3 { color: var(--text-color) !important; }
    h2 { padding-bottom: 0.2rem; border-bottom: 1px solid var(--nirnaya-border); }
    p, label, .stMarkdown { color: var(--text-color); }
    [data-testid="stMetric"] {
        background: linear-gradient(145deg, var(--secondary-background-color), var(--nirnaya-accent-soft));
        border: 1px solid var(--nirnaya-border);
        border-top: 3px solid var(--nirnaya-accent);
        border-radius: 1rem;
    }
    [data-testid="stMetricLabel"], [data-testid="stMetricValue"] { color: var(--text-color) !important; }
    [data-testid="stChatInput"] {
        background: var(--secondary-background-color) !important;
        border: 1px solid var(--nirnaya-border) !important;
        border-radius: 0.95rem !important;
    }
    [data-testid="stChatInput"] textarea {
        color: var(--text-color) !important;
        -webkit-text-fill-color: var(--text-color) !important;
        caret-color: var(--nirnaya-accent) !important;
        background: var(--secondary-background-color) !important;
    }
    [data-testid="stChatInput"] textarea::placeholder {
        color: var(--text-color) !important;
        -webkit-text-fill-color: var(--text-color) !important;
        opacity: 0.62 !important;
    }
    [data-testid="stChatInput"]:focus-within {
        border-color: var(--nirnaya-accent) !important;
        box-shadow: 0 0 0 3px var(--nirnaya-focus) !important;
    }
    [data-testid="stChatMessage"] {
        background: linear-gradient(145deg, var(--secondary-background-color), var(--nirnaya-accent-soft));
        border: 1px solid var(--nirnaya-border);
        border-left: 3px solid var(--nirnaya-accent);
        border-radius: 1rem; padding: 0.9rem 1rem;
    }
    [data-testid="stChatMessage"] p { color: var(--text-color) !important; }
    .stTextInput input, .stNumberInput input, [data-testid="stDateInput"] input {
        background: var(--secondary-background-color) !important;
        color: var(--text-color) !important;
        -webkit-text-fill-color: var(--text-color) !important;
        border-color: var(--nirnaya-border) !important;
    }
    .stTextInput input::placeholder { color: var(--text-color) !important; opacity: 0.62 !important; }
    [data-testid="stTextArea"] textarea {
        background: var(--secondary-background-color) !important;
        color: var(--text-color) !important;
        -webkit-text-fill-color: var(--text-color) !important;
        border-color: var(--nirnaya-border) !important;
    }
    [data-baseweb="select"] > div {
        background: var(--secondary-background-color) !important;
        border-color: var(--nirnaya-border) !important;
        color: var(--text-color) !important;
    }
    [data-baseweb="select"] input { color: var(--text-color) !important; }
    [data-testid="stFileUploader"] {
        background: linear-gradient(145deg, var(--secondary-background-color), var(--nirnaya-accent-soft));
        border: 1px solid var(--nirnaya-border);
        border-radius: 1rem; padding: 0.8rem;
    }
    div.stButton > button, div.stDownloadButton > button {
        border-radius: 0.75rem; min-height: 2.7rem; font-weight: 650;
        transition: transform 140ms ease, box-shadow 140ms ease, background 140ms ease;
    }
    div.stButton > button:not([kind="primary"]), div.stDownloadButton > button {
        background: var(--secondary-background-color);
        border-color: var(--nirnaya-border);
        color: var(--text-color);
    }
    div.stButton > button:hover, div.stDownloadButton > button:hover {
        transform: translateY(-1px);
        box-shadow: 0 6px 16px rgba(20, 55, 52, 0.1);
    }
    div.stButton > button[kind="primary"] {
        background: var(--nirnaya-accent); border-color: var(--nirnaya-accent); color: #fff;
    }
    div.stButton > button[kind="primary"]:hover {
        background: var(--nirnaya-accent-strong); border-color: var(--nirnaya-accent-strong); color: #fff;
    }
    [data-testid="stExpander"], [data-testid="stDataFrame"] { border-radius: 0.8rem; }
    .nirnaya-assistant-prompt {
        background: linear-gradient(110deg, var(--nirnaya-accent-soft), var(--secondary-background-color) 72%, var(--nirnaya-warm-soft));
        border: 1px solid var(--nirnaya-border);
        border-left: 4px solid var(--nirnaya-warm);
        border-radius: 1rem; padding: 1rem 1.1rem;
        margin-bottom: 0.75rem; color: var(--text-color);
    }
    .nirnaya-assistant-prompt strong { color: var(--text-color); }
    [data-testid="stAlert"] { border-radius: 0.95rem; }
    [data-baseweb="tab-list"] { gap: 0.25rem; border-bottom: 1px solid var(--nirnaya-border); }
    [data-baseweb="tab"] { border-radius: 0.7rem 0.7rem 0 0; }
    hr { border-color: var(--nirnaya-border); }
    </style>
    """,
    unsafe_allow_html=True,
)


# DATA FUNCTIONS
# --------------------------------------------------

def money(value):
    return f"₹{value:,.0f}"


_chart_grid_color = "rgba(148, 163, 184, 0.2)"


def style_financial_chart(figure, **layout_overrides):
    """Apply a Plotly theme that stays readable with the active Streamlit theme."""
    layout = {
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "margin": dict(t=48, b=20, l=10, r=10),
    }
    layout.update(layout_overrides)
    figure.update_layout(**layout)
    figure.update_xaxes(showgrid=False, zeroline=False)
    figure.update_yaxes(gridcolor=_chart_grid_color, zerolinecolor=_chart_grid_color)
    return figure


def _normalise_column_name(name):
    """Convert common bank-statement column headings into comparable names."""
    return re.sub(r"[^a-z0-9]+", "", str(name).strip().lower())


def prepare_data(df, column_mapping=None):
    """
    Standardise user-uploaded transactions for the existing NIRNAYA tools.

    Internal schema used by the app:
    date, description, category, type, amount
    """
    if df is None or df.empty:
        raise ValueError("The uploaded file has no transaction rows.")

    df = df.copy()
    df.columns = [str(column).strip() for column in df.columns]

    aliases = {
        "date": ["date", "transactiondate", "txn date", "postingdate", "valuedate"],
        "description": ["description", "details", "narration", "merchant", "transactiondetails", "particulars", "remarks", "payee"],
        "category": ["category", "expensecategory", "spendingcategory", "typecategory"],
        "type": ["type", "transactiontype", "incomeexpense", "drcr", "transactiondirection"],
        "amount": ["amount", "transactionamount", "value", "total"],
        "debit": ["debit", "withdrawal", "withdrawals", "moneyout"],
        "credit": ["credit", "deposit", "deposits", "moneyin"],
    }

    normalised = {_normalise_column_name(col): col for col in df.columns}
    rename_map = {}
    if column_mapping:
        for standard_name, original_name in column_mapping.items():
            if original_name and original_name in df.columns:
                rename_map[original_name] = standard_name
    else:
        for standard_name, possible_names in aliases.items():
            for candidate in possible_names:
                key = _normalise_column_name(candidate)
                if key in normalised:
                    rename_map[normalised[key]] = standard_name
                    break

    df = df.rename(columns=rename_map)

    # Bank statements often store debits and credits in separate columns.
    if "amount" not in df.columns and ("debit" in df.columns or "credit" in df.columns):
        debit_source = df["debit"] if "debit" in df.columns else pd.Series(0, index=df.index)
        credit_source = df["credit"] if "credit" in df.columns else pd.Series(0, index=df.index)
        debit = pd.to_numeric(debit_source, errors="coerce").fillna(0)
        credit = pd.to_numeric(credit_source, errors="coerce").fillna(0)
        ambiguous_rows = debit.abs().gt(0) & credit.abs().gt(0)
        if ambiguous_rows.any():
            row_numbers = ", ".join(str(index + 2) for index in df.index[ambiguous_rows][:5])
            raise ValueError(
                "Some rows have both debit and credit amounts. Check source row(s) "
                f"{row_numbers} and leave only one side populated per transaction."
            )
        df["amount"] = debit.abs() + credit.abs()
        df["type"] = "Expense"
        df.loc[credit.abs() > 0, "type"] = "Income"

    # If a statement has one amount column with signed values, infer direction.
    if "amount" in df.columns:
        raw_amount = df["amount"].astype(str).str.replace(",", "", regex=False).str.replace("₹", "", regex=False).str.strip()
        signed_amount = pd.to_numeric(raw_amount, errors="coerce")
        if "type" not in df.columns:
            has_positive = signed_amount.gt(0).any()
            has_negative = signed_amount.lt(0).any()
            if not (has_positive and has_negative):
                raise ValueError(
                    "A single amount column does not show whether transactions are "
                    "income or expenses. Add/map a transaction-type column, or provide "
                    "separate debit and credit columns."
                )
            df["type"] = signed_amount.apply(
                lambda value: "Income" if pd.notna(value) and value > 0 else "Expense"
            )
        df["amount"] = signed_amount.abs()

    required = {"date", "description", "type", "amount"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(
            "Could not identify required columns: " + ", ".join(sorted(missing)) +
            ". Please use the column-mapping controls or download the sample CSV template."
        )

    category_column_missing = "category" not in df.columns
    if category_column_missing:
        df["category"] = "Other"

    raw_dates = df["date"].astype(str).str.strip()
    # ISO dates are year-first; other common bank formats remain day-first.
    iso_dates = raw_dates.str.match(r"^\d{4}-\d{1,2}-\d{1,2}(?:[T ].*)?$")
    parsed_dates = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")
    if iso_dates.any():
        parsed_dates.loc[iso_dates] = pd.to_datetime(
            raw_dates.loc[iso_dates], errors="coerce", yearfirst=True
        )
    if (~iso_dates).any():
        parsed_dates.loc[~iso_dates] = pd.to_datetime(
            raw_dates.loc[~iso_dates], errors="coerce", dayfirst=True
        )
    df["date"] = parsed_dates
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    normalized_types = df["type"].astype(str).str.strip().str.lower()
    type_aliases = {
        "income": "Income", "credit": "Income", "deposit": "Income", "cr": "Income",
        "salary": "Income", "expense": "Expense", "debit": "Expense",
        "withdrawal": "Expense", "dr": "Expense", "payment": "Expense",
        "balance": "Balance", "opening balance": "Balance",
    }
    df["type"] = normalized_types.map(type_aliases).fillna(normalized_types)
    df["category"] = df["category"].fillna("Other").astype(str).str.strip()
    df.loc[df["category"].eq(""), "category"] = "Other"
    df["description"] = df["description"].fillna("Unnamed transaction").astype(str).str.strip()
    df.loc[df["description"].eq(""), "description"] = "Unnamed transaction"
    if category_column_missing:
        df["category"] = df["description"].map(suggest_category)

    df = df.dropna(subset=["date", "amount"])
    unknown_types = sorted(
        str(value) for value in df.loc[
            ~df["type"].isin(["Income", "Expense", "Balance"]), "type"
        ].dropna().unique()
    )
    if unknown_types:
        labels = ", ".join(unknown_types[:8])
        raise ValueError(
            "Unrecognized transaction type(s): " + labels
            + ". Map them to Income, Expense, or Balance and upload again."
        )
    df = df[df["type"].isin(["Income", "Expense"])]
    df = df[df["amount"] >= 0]
    df = df.drop_duplicates()

    if df.empty:
        raise ValueError(
            "No valid transactions remained after cleaning. Check your date, amount, and transaction-type columns."
        )

    return df[["date", "description", "category", "type", "amount"]].reset_index(drop=True)


# --------------------------------------------------
# HEADER AND SIDEBAR
# --------------------------------------------------

st.markdown(
    """
    <section class="nirnaya-dashboard-hero">
      <div>
        <p class="nirnaya-hero-kicker">NIRNAYA AI · FINANCIAL COCKPIT</p>
        <h1>Clarity for every money decision.</h1>
        <p>One clear view of your cash flow, spending patterns, and the AI specialists ready to help.</p>
        <a class="nirnaya-hero-action" href="#nirnaya-assistant">Ask NIRNAYA a question</a>
      </div>
      <div class="nirnaya-hero-status">Your analysis follows the selected data and date range</div>
    </section>
    """,
    unsafe_allow_html=True,
)
upload_section = st.container()
if not supabase_config:
    st.info(
        "Local development mode: sign-in is not active because Supabase is not configured. "
        "Use SUPABASE_SETUP.md to configure the project URL and public key for email sign-in."
    )

with st.sidebar:
    if BRAND_MARK_DATA:
        st.image(BRAND_MARK_DATA, width=112)
    st.header("Your workspace")
    st.caption("Go straight to the part of your finances you want to explore.")
    st.markdown(
        """
        <nav class="nirnaya-jump-nav" aria-label="Financial dashboard sections">
          <a href="#nirnaya-overview">
            <svg class="nirnaya-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/></svg><span>Overview</span>
          </a>
          <a href="#nirnaya-goals">
            <svg class="nirnaya-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><path d="m12 12 6-6m-1 0h2v2"/></svg><span>Savings goals</span>
          </a>
          <a href="#nirnaya-budget">
            <svg class="nirnaya-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><rect x="4" y="3" width="16" height="18" rx="2"/><path d="M8 7h8M8 11h2m4 0h2m-8 4h2m4 0h2"/></svg><span>Budget planner</span>
          </a>
          <a href="#nirnaya-health">
            <svg class="nirnaya-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M3 12h4l2-5 4 10 2-5h6"/></svg><span>Financial health</span>
          </a>
          <a href="#nirnaya-forecast">
            <svg class="nirnaya-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="m3 17 6-6 4 3 8-9"/><path d="M15 5h6v6"/></svg><span>Cash flow forecast</span>
          </a>
          <a href="#nirnaya-loans">
            <svg class="nirnaya-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><circle cx="8" cy="8" r="3"/><circle cx="16" cy="16" r="3"/><path d="m17 5-10 14"/></svg><span>Loans and EMIs</span>
          </a>
          <a href="#nirnaya-schemes">
            <svg class="nirnaya-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="m3 9 9-6 9 6M5 10v9m4-9v9m6-9v9m4-9v9M3 21h18"/></svg><span>Government schemes</span>
          </a>
          <a href="#nirnaya-agents">
            <svg class="nirnaya-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><circle cx="9" cy="8" r="3"/><path d="M3 20a6 6 0 0 1 12 0m2-11h4m-2-2v4m-3 8h5"/></svg><span>AI specialist team</span>
          </a>
          <a href="#nirnaya-copilot">
            <svg class="nirnaya-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8zM19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z"/></svg><span>AI copilot</span>
          </a>
          <a href="#nirnaya-assistant">
            <svg class="nirnaya-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M21 11.5a8.5 8.5 0 0 1-8.5 8.5 9 9 0 0 1-4-.9L3 21l1.9-5.5a9 9 0 0 1-.9-4A8.5 8.5 0 0 1 12.5 3H13a8.5 8.5 0 0 1 8 8z"/></svg><span>Financial assistant</span>
          </a>
          <a href="#nirnaya-explorer">
            <svg class="nirnaya-nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M8 6h13M8 12h13M8 18h13"/><path d="M3 6h.01M3 12h.01M3 18h.01"/></svg><span>Transactions</span>
          </a>
        </nav>
        """,
        unsafe_allow_html=True,
    )
    with upload_section:
        data_source_options = ["Upload my data", "Use demo data"]
        if authenticated_user_id and supabase_storage_enabled:
            data_source_options.insert(1, "Load saved data")
        elif st.session_state.get("nirnaya_data_mode") == "Load saved data":
            st.session_state["nirnaya_data_mode"] = "Upload my data"

        data_mode = st.radio(
            "Choose your data source",
            data_source_options,
            index=0,
            horizontal=True,
            help="Upload a file, load records saved to your signed-in account, or explore with fictional demo data.",
            key="nirnaya_data_mode",
        )
        if data_mode == "Upload my data":
            st.markdown(
                """
                <div class="nirnaya-upload-heading">
                  <p class="nirnaya-upload-kicker">Start here</p>
                  <h2>Upload your financial files</h2>
                  <p>Add a bank statement or transaction file to build your personal dashboard.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        elif data_mode == "Load saved data":
            st.markdown(
                """
                <div class="nirnaya-upload-heading">
                  <p class="nirnaya-upload-kicker">Your account</p>
                  <h2>Load your saved financial data</h2>
                  <p>Restore transactions and document text that you previously saved to your account.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                """
                <div class="nirnaya-upload-heading">
                  <p class="nirnaya-upload-kicker">Preview workspace</p>
                  <h2>Explore with demo data</h2>
                  <p>Use fictional transactions to explore the dashboard and planning tools.</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
        uploaded_files = []
        if data_mode == "Upload my data":
            uploaded_files = st.file_uploader(
                "Upload your financial files",
                type=None,
                accept_multiple_files=True,
                help=(
                    "Upload transaction CSV/Excel files, bank statement PDFs, "
                    "or financial PDF/DOCX documents together. NIRNAYA will identify and route them."
                ),
                key="nirnaya_universal_upload",
            )
            st.caption(
                "CSV and bank-statement extraction runs in this app. If you index a PDF/DOCX or ask document questions, extracted text is sent to Gemini. "
                "AI assistant requests can include your question and aggregated transaction figures. Supabase saves happen only when you choose a Save action."
            )
            st.caption(
                "Select multiple files at once. The picker shows all file types; "
                "NIRNAYA validates and processes only CSV, XLSX, PDF and DOCX."
            )

            upload_signature = tuple(
                (
                    f.name,
                    getattr(f, "size", 0),
                    hashlib.sha256(f.getvalue()).hexdigest(),
                )
                for f in uploaded_files
            )
            if not uploaded_files and st.session_state.get("nirnaya_upload_signature"):
                # Clearing the uploader should also clear data derived from its prior files.
                upload_state_keys = (
                    "nirnaya_staged_uploads",
                    "nirnaya_upload_signature",
                    "nirnaya_universal_processing_report",
                    "nirnaya_universal_processed_signature",
                    "nirnaya_universal_processed_files",
                    "nirnaya_universal_transactions",
                    "nirnaya_universal_transaction_count",
                    "nirnaya_vector_store",
                    "nirnaya_document_chunks",
                    "nirnaya_universal_documents_indexed",
                    "nirnaya_pdf_transactions",
                    "nirnaya_bank_pdf_name",
                    "nirnaya_mapped_data",
                    "nirnaya_mapped_filename",
                )
                for state_key in upload_state_keys:
                    st.session_state.pop(state_key, None)

            if uploaded_files and st.session_state.get("nirnaya_upload_signature") != upload_signature:
                # Do not keep the prior upload's analytics or document index active
                # while a replacement upload is being reviewed and processed.
                replaced_upload_state_keys = (
                    "nirnaya_universal_processing_report",
                    "nirnaya_universal_processed_signature",
                    "nirnaya_universal_processed_files",
                    "nirnaya_universal_transactions",
                    "nirnaya_universal_transaction_count",
                    "nirnaya_vector_store",
                    "nirnaya_document_chunks",
                    "nirnaya_universal_documents_indexed",
                    "nirnaya_pdf_transactions",
                    "nirnaya_bank_pdf_name",
                    "nirnaya_mapped_data",
                    "nirnaya_mapped_filename",
                    "chat_history",
                )
                for state_key in replaced_upload_state_keys:
                    st.session_state.pop(state_key, None)

                staged_files = []
                allowed_extensions = {".csv", ".xlsx", ".pdf", ".docx"}
                max_file_size_bytes = 10 * 1024 * 1024  # 10 MB per file

                with st.spinner("Inspecting file contents and preparing previews..."):
                    for current_file in uploaded_files:
                        filename = current_file.name
                        extension = Path(filename).suffix.lower()
                        file_bytes = current_file.getvalue()

                        item = {
                            "name": filename,
                            "extension": extension,
                            "bytes": file_bytes,
                            "suggested_type": "Unsupported",
                            "preview": "",
                            "preview_table": None,
                            "status": "",
                        }

                        if not file_bytes:
                            item["status"] = "This file is empty. Please upload a non-empty file."
                            staged_files.append(item)
                            continue

                        if len(file_bytes) > max_file_size_bytes:
                            item["status"] = (
                                "File exceeds the 10 MB per-file limit. "
                                "Please upload a smaller file."
                            )
                            staged_files.append(item)
                            continue

                        if extension not in allowed_extensions:
                            item["status"] = "Unsupported extension. Use CSV, XLSX, PDF or DOCX."
                            staged_files.append(item)
                            continue

                        try:
                            if extension == ".csv":
                                preview_df = pd.read_csv(
                                    __import__("io").BytesIO(file_bytes), nrows=8
                                )
                                item["suggested_type"] = "Transaction data"
                                item["preview_table"] = preview_df
                                item["status"] = (
                                    f"CSV detected; {len(preview_df.columns)} column(s) identified. "
                                    "Confirm that this file contains transactions."
                                )

                            elif extension == ".xlsx":
                                preview_df = pd.read_excel(
                                    __import__("io").BytesIO(file_bytes), nrows=8
                                )
                                item["suggested_type"] = "Transaction data"
                                item["preview_table"] = preview_df
                                item["status"] = (
                                    f"Excel detected; {len(preview_df.columns)} column(s) identified. "
                                    "Confirm that this file contains transactions."
                                )

                            elif extension == ".pdf":
                                from io import BytesIO
                                pdf_stream = BytesIO(file_bytes)
                                try:
                                    transaction_preview = extract_transactions_from_pdf(pdf_stream)
                                    if transaction_preview is None or transaction_preview.empty:
                                        raise ValueError("No transaction table detected.")
                                    item["suggested_type"] = "Bank statement PDF"
                                    item["preview_table"] = transaction_preview.head(8)
                                    item["status"] = (
                                        f"Possible bank statement; {len(transaction_preview):,} "
                                        "transaction row(s) detected."
                                    )
                                except Exception:
                                    pdf_stream.seek(0)
                                    pdf_result = process_pdf(pdf_stream)
                                    item["suggested_type"] = "Financial document (PDF/DOCX)"
                                    item["preview"] = (pdf_result.get("text", "") or "")[:1600]
                                    item["status"] = (
                                        f"General PDF detected; {pdf_result.get('total_pages', '?')} "
                                        "page(s) read. Review the text preview."
                                    )
                                    unreadable_pages = pdf_result.get("unreadable_pages", [])
                                    if unreadable_pages:
                                        page_list = ", ".join(map(str, unreadable_pages))
                                        item["status"] += (
                                            f" Pages {page_list} had no extractable text and may need OCR."
                                        )

                            elif extension == ".docx":
                                from io import BytesIO
                                try:
                                    from docx import Document
                                except ImportError as import_error:
                                    raise ValueError(
                                        "DOCX support requires python-docx. Install it with: pip install python-docx"
                                    ) from import_error

                                doc = Document(BytesIO(file_bytes))
                                paragraphs = [
                                    paragraph.text.strip()
                                    for paragraph in doc.paragraphs
                                    if paragraph.text.strip()
                                ]
                                table_lines = []
                                for table in doc.tables:
                                    for row in table.rows:
                                        cells = [
                                            cell.text.strip().replace("\n", " ")
                                            for cell in row.cells
                                        ]
                                        if any(cells):
                                            table_lines.append(" | ".join(cells))
                                full_text = "\n".join(paragraphs + table_lines)
                                if not full_text.strip():
                                    raise ValueError("No readable text was found in this DOCX file.")
                                item["suggested_type"] = "Financial document (PDF/DOCX)"
                                item["preview"] = full_text[:1600]
                                item["status"] = (
                                    f"DOCX detected; {len(paragraphs)} paragraph(s) and "
                                    f"{len(table_lines)} table row(s) extracted."
                                )

                        except Exception as preview_error:
                            item["status"] = f"Preview failed: {preview_error}"

                        staged_files.append(item)

                st.session_state["nirnaya_staged_uploads"] = staged_files
                st.session_state["nirnaya_upload_signature"] = upload_signature
                st.session_state.pop("nirnaya_universal_processing_report", None)
                st.session_state.pop("nirnaya_universal_processed_signature", None)

            staged_files = st.session_state.get("nirnaya_staged_uploads", [])

            review_categories = st.checkbox(
                "Review or change detected file categories before processing",
                value=False,
                key="nirnaya_review_categories",
                help="By default, NIRNAYA processes files automatically. Enable this only if you want to inspect or change a detected category.",
            )

            if staged_files and review_categories:
                st.markdown("### Review detected documents")
                st.caption(
                    "NIRNAYA suggests a category from the file extension and readable contents. "
                    "Check each preview and correct the category before processing."
                )

                routing_choices = [
                    "Transaction data",
                    "Bank statement PDF",
                    "Financial document (PDF/DOCX)",
                    "Skip this file",
                ]

                for file_index, item in enumerate(staged_files):
                    with st.expander(
                        f"{item['name']} — {item['suggested_type']}",
                        expanded=True,
                    ):
                        st.write(item["status"])
                        if item.get("preview_table") is not None:
                            st.dataframe(
                                item["preview_table"],
                                width="stretch",
                                hide_index=True,
                            )
                        if item.get("preview"):
                            st.text_area(
                                "Extracted text preview",
                                value=item["preview"],
                                height=150,
                                key=f"nirnaya_doc_preview_{file_index}",
                                disabled=True,
                            )

                        allowed_for_extension = (
                            ["Transaction data", "Skip this file"]
                            if item["extension"] in {".csv", ".xlsx"}
                            else (
                                ["Bank statement PDF", "Financial document (PDF/DOCX)", "Skip this file"]
                                if item["extension"] == ".pdf"
                                else ["Financial document (PDF/DOCX)", "Skip this file"]
                            )
                        )
                        default_choice = (
                            item["suggested_type"]
                            if item["suggested_type"] in allowed_for_extension
                            else allowed_for_extension[0]
                        )
                        item["selected_type"] = st.selectbox(
                            "Confirm document category",
                            options=allowed_for_extension,
                            index=allowed_for_extension.index(default_choice),
                            key=f"nirnaya_route_choice_{file_index}",
                        )

            document_candidate = any(
                item.get("selected_type", item.get("suggested_type")) == "Financial document (PDF/DOCX)"
                for item in staged_files
            )
            document_ai_consent = False
            if document_candidate:
                consent_key = hashlib.sha256(repr(upload_signature).encode("utf-8")).hexdigest()[:12]
                document_ai_consent = st.checkbox(
                    "I agree to send extracted PDF/DOCX text to Gemini for indexing and document Q&A",
                    value=False,
                    key=f"nirnaya_document_ai_consent_{consent_key}",
                )
            processing_signature = (upload_signature, document_ai_consent)

            auto_process_needed = (
                bool(staged_files)
                and not review_categories
                and st.session_state.get("nirnaya_universal_processed_signature") != processing_signature
            )
            manual_process_clicked = (
                st.button(
                    "Process files with selected categories",
                    key="nirnaya_confirm_process_files",
                    type="primary",
                )
                if review_categories else False
            )
            if staged_files and (auto_process_needed or manual_process_clicked):
                for item in staged_files:
                    if not review_categories:
                        detected_type = item.get("suggested_type", "Skip this file")
                        item["selected_type"] = (
                            detected_type
                            if detected_type in {
                                "Transaction data",
                                "Bank statement PDF",
                                "Financial document (PDF/DOCX)",
                            }
                            else "Skip this file"
                        )

                transaction_frames = []
                document_chunks = []
                processing_report = []

                with st.spinner("Processing files using their confirmed categories..."):
                    from io import BytesIO

                    for item in staged_files:
                        filename = item["name"]
                        selected_type = item.get("selected_type", "Skip this file")

                        if selected_type == "Skip this file":
                            processing_report.append({
                                "File": filename,
                                "Detected type": item["suggested_type"],
                                "Status": "Skipped by user",
                            })
                            continue

                        if selected_type == "Financial document (PDF/DOCX)" and not document_ai_consent:
                            processing_report.append({
                                "File": filename,
                                "Detected type": selected_type,
                                "Status": "Not indexed: explicit Gemini document-processing consent is required.",
                            })
                            continue

                        try:
                            if selected_type == "Transaction data":
                                if item["extension"] == ".csv":
                                    current_df = pd.read_csv(BytesIO(item["bytes"]))
                                elif item["extension"] == ".xlsx":
                                    current_df = pd.read_excel(BytesIO(item["bytes"]))
                                else:
                                    raise ValueError(
                                        "Transaction data routing is supported for CSV and XLSX files."
                                    )

                                if current_df.empty:
                                    raise ValueError("The transaction file contains no data rows.")
                                transaction_frames.append(current_df)
                                processing_report.append({
                                    "File": filename,
                                    "Detected type": selected_type,
                                    "Status": f"Loaded {len(current_df):,} row(s)",
                                })

                            elif selected_type == "Bank statement PDF":
                                if item["extension"] != ".pdf":
                                    raise ValueError("Bank statement extraction requires a PDF file.")
                                extracted_df = extract_transactions_from_pdf(BytesIO(item["bytes"]))
                                if extracted_df is None or extracted_df.empty:
                                    raise ValueError("No bank statement transaction rows could be extracted.")
                                transaction_frames.append(extracted_df)
                                processing_report.append({
                                    "File": filename,
                                    "Detected type": selected_type,
                                    "Status": f"Extracted {len(extracted_df):,} transaction row(s)",
                                })

                            elif selected_type == "Financial document (PDF/DOCX)":
                                if item["extension"] == ".pdf":
                                    pdf_result = process_pdf(BytesIO(item["bytes"]))
                                    chunks = pdf_result.get("chunks", [])
                                    unreadable_pages = pdf_result.get("unreadable_pages", [])
                                elif item["extension"] == ".docx":
                                    from docx import Document
                                    doc = Document(BytesIO(item["bytes"]))
                                    paragraphs = [
                                        paragraph.text.strip()
                                        for paragraph in doc.paragraphs
                                        if paragraph.text.strip()
                                    ]
                                    table_lines = []
                                    for table in doc.tables:
                                        for row in table.rows:
                                            cells = [
                                                cell.text.strip().replace("\n", " ")
                                                for cell in row.cells
                                            ]
                                            if any(cells):
                                                table_lines.append(" | ".join(cells))
                                    full_text = "\n".join(paragraphs + table_lines)
                                    chunks = [
                                        {
                                            "chunk_id": index // 1200 + 1,
                                            "page": "Unknown",
                                            "chunk_type": "page_content",
                                            "text": full_text[index:index + 1200],
                                        }
                                        for index in range(0, len(full_text), 1200)
                                    ]
                                else:
                                    raise ValueError("Document indexing supports PDF and DOCX files.")

                                if not chunks:
                                    raise ValueError(
                                        "No readable document text was found. Scanned PDFs may require OCR."
                                    )
                                source_id = hashlib.sha256(item["bytes"]).hexdigest()
                                document_chunks.extend(
                                    {
                                        **chunk,
                                        "source_file": filename,
                                        "source_id": source_id,
                                    }
                                    for chunk in chunks
                                )
                                processing_report.append({
                                    "File": filename,
                                    "Detected type": selected_type,
                                    "Status": (
                                        f"Prepared {len(chunks):,} text chunk(s) for indexing"
                                        + (
                                            "; no extractable text on page(s) "
                                            + ", ".join(map(str, unreadable_pages))
                                            + " (OCR may be needed)"
                                            if item["extension"] == ".pdf" and unreadable_pages
                                            else ""
                                        )
                                    ),
                                })

                        except Exception as file_error:
                            processing_report.append({
                                "File": filename,
                                "Detected type": selected_type,
                                "Status": f"Could not process: {file_error}",
                            })

                if transaction_frames:
                    try:
                        combined_raw = pd.concat(
                            transaction_frames, ignore_index=True, sort=False
                        )
                        st.session_state["nirnaya_universal_transactions"] = combined_raw
                        st.session_state["nirnaya_universal_transaction_count"] = len(combined_raw)
                    except Exception as combine_error:
                        processing_report.append({
                            "File": "Combined transactions",
                            "Detected type": "Transaction data",
                            "Status": f"Could not combine files: {combine_error}",
                        })

                if document_chunks:
                    st.session_state["nirnaya_document_chunks"] = document_chunks
                    try:
                        st.session_state["nirnaya_vector_store"] = create_vector_store(document_chunks)
                        st.session_state["nirnaya_universal_documents_indexed"] = len(document_chunks)
                    except Exception as index_error:
                        processing_report.append({
                            "File": "Document index",
                            "Detected type": "RAG index",
                            "Status": f"Indexing failed: {index_error}",
                        })

                st.session_state["nirnaya_universal_processing_report"] = processing_report
                st.session_state["nirnaya_universal_processed_files"] = [
                    item["name"] for item in staged_files
                ]
                st.session_state["nirnaya_universal_processed_signature"] = processing_signature

            if st.session_state.get("nirnaya_universal_processing_report"):
                st.markdown("**File processing results**")
                st.dataframe(
                    pd.DataFrame(st.session_state["nirnaya_universal_processing_report"]),
                    width="stretch",
                    hide_index=True,
                )

            if st.session_state.get("nirnaya_universal_transaction_count"):
                st.success(
                    f"{st.session_state['nirnaya_universal_transaction_count']:,} transaction row(s) "
                    "are ready for financial analysis."
                )

            if st.session_state.get("nirnaya_universal_documents_indexed"):
                st.success(
                    f"{st.session_state['nirnaya_universal_documents_indexed']:,} document text chunk(s) indexed for document Q&A."
                )
            if (
                authenticated_user_id
                and supabase_storage_enabled
                and st.session_state.get("nirnaya_document_chunks")
                and st.button("Save document text to my Supabase account", key="save_documents_supabase")
            ):
                try:
                    upload_signature = st.session_state["nirnaya_upload_signature"]
                    import_id = str(uuid.uuid5(uuid.NAMESPACE_URL, repr(upload_signature)))
                    saved_chunks = save_supabase_document_chunks(
                        st.session_state["nirnaya_supabase_client"],
                        authenticated_user_id,
                        import_id,
                        st.session_state["nirnaya_document_chunks"],
                    )
                    st.success(f"Saved {saved_chunks:,} document text chunk(s) to your account.")
                except Exception as storage_error:
                    st.error("Document text could not be saved. Check that the approved schema and row-level security policies are installed.")
                    st.caption(f"Technical details: {type(storage_error).__name__}")
        elif data_mode == "Load saved data":
            st.caption(
                "NIRNAYA reads only rows belonging to your signed-in account. "
                "Loading saved documents does not call Gemini; indexing them for search is a separate action."
            )
            if st.button("Load my saved data", type="primary", key="load_supabase_saved_data"):
                try:
                    saved_transactions = load_supabase_transactions(
                        st.session_state["nirnaya_supabase_client"],
                        authenticated_user_id,
                    )
                    saved_chunks = load_supabase_document_chunks(
                        st.session_state["nirnaya_supabase_client"],
                        authenticated_user_id,
                    )
                    st.session_state["nirnaya_saved_transactions"] = pd.DataFrame(saved_transactions)
                    st.session_state["nirnaya_saved_document_chunks"] = saved_chunks
                    st.session_state["nirnaya_saved_data_owner"] = str(authenticated_user_id)
                    st.session_state.pop("nirnaya_vector_store", None)
                    st.session_state.pop("nirnaya_saved_documents_indexed", None)
                    st.success(
                        f"Loaded {len(saved_transactions):,} transaction row(s) and "
                        f"{len(saved_chunks):,} document text chunk(s) from your account."
                    )
                except Exception as storage_error:
                    st.error(
                        "Saved data could not be loaded. Confirm the approved Supabase "
                        "tables and row-level security policies are installed."
                    )
                    st.caption(f"Technical details: {type(storage_error).__name__}")

            saved_owner = st.session_state.get("nirnaya_saved_data_owner")
            saved_chunks = st.session_state.get("nirnaya_saved_document_chunks", [])
            if saved_owner == str(authenticated_user_id):
                saved_transactions = st.session_state.get("nirnaya_saved_transactions")
                transaction_count = len(saved_transactions) if isinstance(saved_transactions, pd.DataFrame) else 0
                st.info(
                    f"Account data is ready: {transaction_count:,} transaction row(s) and "
                    f"{len(saved_chunks):,} saved document chunk(s)."
                )
                if saved_chunks and not st.session_state.get("nirnaya_saved_documents_indexed"):
                    st.caption(
                        "Building search embeddings sends the saved document text to Gemini. "
                        "Choose this only if you want to ask questions about those documents."
                    )
                    if st.button("Build document search index", key="index_saved_supabase_documents"):
                        try:
                            with st.spinner("Preparing document search index..."):
                                st.session_state["nirnaya_vector_store"] = create_vector_store(saved_chunks)
                            st.session_state["nirnaya_saved_documents_indexed"] = len(saved_chunks)
                            st.success(
                                f"Indexed {len(saved_chunks):,} document chunk(s). You can now ask questions about them."
                            )
                        except Exception as index_error:
                            st.error("The saved documents could not be indexed. Check the Gemini configuration and try again.")
                            st.caption(f"Technical details: {type(index_error).__name__}")
                elif st.session_state.get("nirnaya_saved_documents_indexed"):
                    st.success(
                        f"{st.session_state['nirnaya_saved_documents_indexed']:,} saved document chunk(s) are indexed for Q&A."
                    )
        else:
            st.info("Demo data is fictional and is only for exploring the app.")


try:
    if data_mode in ("Upload my data", "Load saved data"):
        if data_mode == "Upload my data" and "nirnaya_universal_transactions" not in st.session_state:
            st.info("Upload a financial file above, or ask NIRNAYA a question without uploading anything.")
            st.markdown('## NIRNAYA Financial Assistant')
            st.caption("Ask about personal finance or type your income, expenses, goal amount, and timeframe. Uploading a file is optional.")
            st.caption("Your answer appears in this conversation, directly above the question box.")
            if "chat_history" not in st.session_state:
                st.session_state.chat_history = []
            for message in st.session_state.chat_history:
                with st.chat_message(message["role"]):
                    if message["role"] == "assistant":
                        st.markdown("**NIRNAYA's answer**")
                    st.markdown(message["content"])
                    if message.get("source"):
                        st.caption("Source: " + message["source"])
            free_question = st.chat_input("Ask NIRNAYA anything about budgeting, saving or investing...", key="nirnaya_free_chat_input")
            if free_question:
                st.session_state.chat_history.append({"role": "user", "content": free_question})
                free_source = "General financial guidance"
                try:
                    free_prompt = (
                            "You are NIRNAYA, an educational personal-finance assistant. "
                            "Answer the user's question directly and clearly. Ask a short clarification "
                            "if essential details such as currency are missing. Do not invent personal "
                            "financial data or claim to execute transactions.\n\n"
                            f"User question: {free_question}"
                        )
                    with st.chat_message("assistant"):
                        st.markdown("**NIRNAYA's answer**")
                        if is_greeting(free_question):
                            free_answer = GREETING_ANSWER
                            st.markdown(free_answer)
                        elif not is_financial_question(free_question):
                            free_answer = OUT_OF_SCOPE_ANSWER
                            st.markdown(free_answer)
                        elif _is_scheme_question(free_question):
                            free_answer = build_scheme_recommendation(
                                free_question,
                                support_area=st.session_state.get(
                                    "nirnaya_scheme_focus", "Help me choose"
                                ),
                            )
                            free_source = "Official scheme portals"
                            st.markdown(free_answer)
                        else:
                            free_answer = st.write_stream(
                                _stream_gemini_copilot(free_prompt)
                            ).strip()
                except Exception:
                    free_answer = (
                        "I could not prepare that answer right now. Please try a shorter "
                        "finance question, or include the amount, currency, and timeframe."
                    )
                st.session_state.chat_history.append({
                    "role": "assistant",
                    "content": free_answer,
                    "source": free_source,
                })
                st.rerun()
            if st.button("Clear conversation", key="clear_free_chat"):
                st.session_state.chat_history = []
                st.rerun()
            st.stop()

        if data_mode == "Load saved data":
            if st.session_state.get("nirnaya_saved_data_owner") != str(authenticated_user_id):
                st.info("Choose **Load my saved data** above to restore records for your account.")
                st.stop()
            saved_df = st.session_state.get("nirnaya_saved_transactions")
            if not isinstance(saved_df, pd.DataFrame) or saved_df.empty:
                st.info(
                    "No saved transactions were found. Upload a statement or choose demo data "
                    "to explore the dashboard. Any saved document text remains available above."
                )
                st.stop()
            raw_df = saved_df.copy()
        else:
            raw_df = st.session_state["nirnaya_universal_transactions"].copy()

        # First try automatic column recognition. If essential fields are not found,
        # let the user map their own headings to NIRNAYA's standard schema.
        try:
            df = prepare_data(raw_df)
        except ValueError as first_error:
            st.warning("NIRNAYA couldn't automatically recognise every required column. Map your file's columns below.")
            available_columns = ["Not available"] + list(raw_df.columns)
            mapping_source = (
                "saved Supabase data"
                if data_mode == "Load saved data"
                else ", ".join(st.session_state.get("nirnaya_universal_processed_files", [])) or "upload"
            )
            mapping_source_key = hashlib.sha256(mapping_source.encode("utf-8")).hexdigest()[:12]
            mapping = {}
            mapping_fields = [
                ("date", "Date"),
                ("description", "Description / merchant"),
                ("amount", "Amount (or leave blank if using Debit/Credit)"),
                ("type", "Transaction type (Income/Expense)"),
                ("category", "Category (optional)"),
                ("debit", "Debit (optional)"),
                ("credit", "Credit (optional)"),
            ]
            map_cols = st.columns(2)
            for idx, (field_name, label) in enumerate(mapping_fields):
                with map_cols[idx % 2]:
                    default_index = 0
                    field_aliases = {
                        "date": ["date", "transactiondate", "postingdate"],
                        "description": ["description", "narration", "details", "particulars", "merchant"],
                        "amount": ["amount", "transactionamount", "value"],
                        "type": ["type", "transactiontype", "drcr", "incomeexpense"],
                        "category": ["category"],
                        "debit": ["debit", "withdrawal"],
                        "credit": ["credit", "deposit"],
                    }
                    for col_index, col_name in enumerate(available_columns):
                        if col_index == 0:
                            continue
                        if _normalise_column_name(col_name) in {
                            _normalise_column_name(alias) for alias in field_aliases[field_name]
                        }:
                            default_index = col_index
                            break
                    mapping[field_name] = st.selectbox(
                        label,
                        available_columns,
                        index=default_index,
                        key=f"map_{field_name}_{mapping_source_key}",
                    )
                    if mapping[field_name] == "Not available":
                        mapping[field_name] = None

            if st.button("Apply column mapping", type="primary", key="apply_nirnaya_column_mapping"):
                actual_mapping = {key: value for key, value in mapping.items() if value}
                try:
                    df = prepare_data(raw_df, column_mapping=actual_mapping)
                    st.session_state["nirnaya_mapped_data"] = df
                    st.session_state["nirnaya_mapped_filename"] = mapping_source
                    st.success("Columns mapped successfully.")
                except Exception as mapping_error:
                    st.error(f"Could not use this mapping: {mapping_error}")
                    st.stop()
            elif (
                st.session_state.get("nirnaya_mapped_filename") == mapping_source
                and isinstance(st.session_state.get("nirnaya_mapped_data"), pd.DataFrame)
            ):
                df = st.session_state["nirnaya_mapped_data"]
            else:
                st.caption(f"Automatic detection details: {first_error}")
                st.stop()
    else:
        if not DATA_FILE.exists():
            st.error("Demo data was not found. Upload your own file or restore data/sample_transactions.csv.")
            st.stop()
        df = prepare_data(pd.read_csv(DATA_FILE))

except Exception as exc:
    st.error(f"Unable to load transaction data: {exc}")
    st.stop()

if df.empty:
    st.warning("No valid transactions were found in the dataset.")
    st.stop()

data_source_label = {
    "Upload my data": "your upload",
    "Load saved data": "your saved account data",
    "Use demo data": "demo data",
}[data_mode]
st.success(f"Loaded {len(df):,} valid transaction(s) from {data_source_label}.")

if (
    authenticated_user_id
    and supabase_storage_enabled
    and data_mode == "Upload my data"
    and st.session_state.get("nirnaya_upload_signature")
    and st.button("Save these transactions to my Supabase account", key="save_transactions_supabase")
):
    try:
        upload_signature = st.session_state["nirnaya_upload_signature"]
        import_id = str(uuid.uuid5(uuid.NAMESPACE_URL, repr(upload_signature)))
        source_names = st.session_state.get("nirnaya_universal_processed_files", [])
        saved_count = save_supabase_transactions(
            st.session_state["nirnaya_supabase_client"],
            authenticated_user_id,
            import_id,
            ", ".join(source_names) or "Uploaded transactions",
            df,
        )
        st.success(f"Saved {saved_count:,} transaction row(s) to your account.")
    except Exception as storage_error:
        st.error("Transactions could not be saved to Supabase. Check that the approved schema and row-level security policies are installed.")
        st.caption(f"Technical details: {type(storage_error).__name__}")

# Display PDF-extracted transactions as a separate dataset. They are not merged
# into the active analytics automatically, preventing double counting.
pdf_transactions = st.session_state.get("nirnaya_pdf_transactions")
if isinstance(pdf_transactions, pd.DataFrame) and not pdf_transactions.empty:
    st.divider()
    st.markdown('## Extracted Bank Statement Transactions')
    st.caption(
        f"Source: {st.session_state.get('nirnaya_bank_pdf_name', 'Uploaded PDF')}. "
        "These rows are kept separate from the active CSV/Excel dataset until reviewed."
    )
    st.dataframe(pdf_transactions, width="stretch", hide_index=True)
    pdf_export = pdf_transactions.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download extracted transactions (CSV)",
        data=pdf_export,
        file_name="nirnaya_extracted_transactions.csv",
        mime="text/csv",
        key="download_pdf_extracted_transactions",
    )



# --------------------------------------------------
# DATE FILTER
# --------------------------------------------------

st.sidebar.subheader("Date Filter")

min_date = df["date"].min().date()
max_date = df["date"].max().date()

date_range = st.sidebar.date_input(
    "Choose date range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)

if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
    start_date, end_date = date_range

    filtered = df[
        (df["date"].dt.date >= start_date)
        & (df["date"].dt.date <= end_date)
    ].copy()

elif isinstance(date_range, (tuple, list)):
    filtered = df.copy()

else:
    filtered = df[df["date"].dt.date == date_range].copy()

if filtered.empty:
    st.warning("No transactions found for this date range.")
    st.stop()


# --------------------------------------------------
# FINANCIAL OVERVIEW
# --------------------------------------------------

st.markdown('<span id="nirnaya-overview"></span>', unsafe_allow_html=True)
analysis_filtered = _financial_analysis_view(filtered)
summary = calculate_summary(analysis_filtered)
categories = spending_by_category(analysis_filtered)

income = summary["income"]
expenses = summary["expenses"]
savings = summary["savings"]
savings_rate = summary["savings_rate"]

st.markdown('## Financial Overview')

c1, c2, c3, c4 = st.columns(4)

c1.metric("Total Income", money(income))
c2.metric("Total Expenses", money(expenses))
c3.metric(
    "Cash-flow remainder",
    money(savings),
    delta=f"{savings_rate:.1f}% of recorded income",
)
c4.metric("Transactions", f"{len(filtered):,}")

st.caption(
    "Figures reflect the selected date range and currently loaded data. The cash-flow remainder is calculated from recorded transactions; it is not a confirmed bank balance or savings amount."
)

st.divider()



# --------------------------------------------------
# DASHBOARD OVERVIEW
# --------------------------------------------------

recurring_df = detect_recurring_expenses(filtered)
left, right = st.columns([1.02, 1.25], gap="large")

with left:
    st.subheader("Spending by category")
    category_rows = sorted(categories.items(), key=lambda item: item[1], reverse=True)
    if len(category_rows) > 8:
        category_rows = category_rows[:7] + [
            ("Other categories", sum(value for _, value in category_rows[7:]))
        ]
    category_df = pd.DataFrame(category_rows, columns=["Category", "Amount"])

    if not category_df.empty:
        category_df = category_df.sort_values("Amount", ascending=True)
        fig = px.bar(
            category_df,
            x="Amount",
            y="Category",
            orientation="h",
            labels={"Amount": "Spending (INR)", "Category": ""},
        )
        fig.update_traces(
            texttemplate="?%{x:,.0f}",
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}: ?%{x:,.2f}<extra></extra>",
        )
        style_financial_chart(
            fig,
            height=max(300, 42 * len(category_df) + 55),
            margin=dict(t=12, b=28, l=10, r=72),
        )
        fig.update_xaxes(showticklabels=False, title=None)
        fig.update_yaxes(showgrid=False, title=None, tickfont=dict(size=12))
        st.plotly_chart(fig, width="stretch", theme="streamlit", config={"displayModeBar": False})
    else:
        st.info("No expense transactions found in this date range.")

with right:
    st.subheader("Monthly cash flow")
    trend = (
        analysis_filtered.assign(
            Month=analysis_filtered["date"].dt.to_period("M").dt.to_timestamp()
        )
        .groupby(["Month", "type"], as_index=False)["amount"]
        .sum()
    )
    if not trend.empty:
        fig = px.bar(
            trend,
            x="Month",
            y="amount",
            color="type",
            barmode="group",
            labels={"Month": "Month", "amount": "Amount (INR)", "type": "Flow"},
            category_orders={"type": ["Income", "Expense"]},
        )
        fig.update_traces(hovertemplate="%{fullData.name}: ?%{y:,.2f}<extra></extra>")
        style_financial_chart(fig, height=350, margin=dict(t=12, b=30, l=10, r=12))
        fig.update_xaxes(tickformat="%b %Y", title=None)
        fig.update_yaxes(title=None, tickprefix="?", separatethousands=True)
        st.plotly_chart(fig, width="stretch", theme="streamlit", config={"displayModeBar": False})
    else:
        st.info("There is not enough dated income or expense data to draw a cash-flow chart.")

attention_col, recent_col = st.columns([0.78, 1.22], gap="large")
with attention_col:
    st.subheader("Needs your attention")
    if savings < 0:
        st.warning(
            f"Recorded expenses exceed income by {money(abs(savings))} in this date range. "
            "Review upcoming bills and flexible spending."
        )
    elif income <= 0:
        st.info("No income is recorded for this date range, so a cash-flow remainder cannot be assessed.")
    else:
        st.success(
            f"Recorded income exceeds expenses by {money(savings)}. "
            "This remainder may still need to cover bills or other unrecorded costs."
        )

    if recurring_df.empty:
        st.caption("No likely recurring payments were detected in this selection.")
    else:
        st.caption(
            f"Recurring-payment review: {len(recurring_df)} possible matches, "
            f"about {money(float(recurring_df['Estimated monthly cost'].sum()))} per month."
        )

with recent_col:
    st.subheader("Recent transactions")
    recent_transactions = filtered.sort_values("date", ascending=False).head(6).copy()
    recent_transactions["date"] = recent_transactions["date"].dt.strftime("%d %b %Y")
    recent_transactions["amount"] = recent_transactions["amount"].map(money)
    recent_transactions = recent_transactions[
        ["date", "description", "category", "type", "amount"]
    ].rename(columns={
        "date": "Date", "description": "Description", "category": "Category",
        "type": "Type", "amount": "Amount",
    })
    st.dataframe(recent_transactions, width="stretch", hide_index=True)

st.markdown('<span id="nirnaya-agents"></span>', unsafe_allow_html=True)
st.subheader("Your NIRNAYA AI team")
st.caption(
    "A planner routes each question to the relevant specialists. They calculate from your selected transactions; "
    "the Copilot combines their findings into an answer."
)
last_workflow_tools = st.session_state.get("agentic_copilot_last_selected_tools", [])
if last_workflow_tools:
    st.caption("Last Copilot run: " + " → ".join(last_workflow_tools))
else:
    st.caption("No Copilot workflow has run in this session yet. Ask a question below to see the selected specialists here.")
st.markdown(
    """
    <div class="nirnaya-agent-grid">
      <div class="nirnaya-agent-card"><strong>Finance planner</strong><span>Reads your question and chooses which analysis tools to run.</span></div>
      <div class="nirnaya-agent-card"><strong>Spending analyst</strong><span>Breaks expenses down by category and highlights major totals.</span></div>
      <div class="nirnaya-agent-card"><strong>Cash-flow analyst</strong><span>Calculates income, expenses, remainder, and monthly movement.</span></div>
      <div class="nirnaya-agent-card"><strong>Recurring-payments analyst</strong><span>Finds likely repeated payments from dates, names, and amounts.</span></div>
      <div class="nirnaya-agent-card"><strong>Transaction-risk analyst</strong><span>Checks rule-based outliers and can use Isolation Forest when requested.</span></div>
    </div>
    """,
    unsafe_allow_html=True,
)
st.markdown(
    '<a class="nirnaya-inline-link" href="#nirnaya-copilot">Ask the AI team a question ?</a>',
    unsafe_allow_html=True,
)

# --------------------------------------------------
# --------------------------------------------------
# LOAN PLANNER
# --------------------------------------------------

st.markdown('<span id="nirnaya-loans"></span>', unsafe_allow_html=True)
st.markdown("## Loan planner")
st.caption(
    "Estimate a loan payment locally. The estimate is not a lender quote or an approval decision."
)

valid_dates = pd.to_datetime(filtered["date"], errors="coerce").dropna()
if valid_dates.empty:
    covered_months = 1
else:
    covered_months = max(
        1,
        (valid_dates.max().year - valid_dates.min().year) * 12
        + valid_dates.max().month - valid_dates.min().month + 1,
    )
estimated_monthly_income = max(0.0, float(income) / covered_months)

loan_input_cols = st.columns(2)
with loan_input_cols[0]:
    loan_principal = st.number_input(
        "Loan amount (INR)", min_value=0.0, max_value=500_000_000.0,
        value=500_000.0, step=25_000.0, key="nirnaya_loan_principal",
    )
    loan_annual_rate = st.number_input(
        "Annual interest rate (%)", min_value=0.0, max_value=60.0,
        value=9.0, step=0.1, key="nirnaya_loan_annual_rate",
    )
    loan_years = st.number_input(
        "Repayment term (years)", min_value=0.5, max_value=40.0,
        value=5.0, step=0.5, key="nirnaya_loan_years",
    )
with loan_input_cols[1]:
    monthly_income_for_loan = st.number_input(
        "Monthly take-home income (INR)", min_value=0.0,
        value=float(round(estimated_monthly_income, 2)), step=1_000.0,
        help="Prefilled from recorded income across the selected date range. Edit it to match your actual monthly take-home income.",
        key="nirnaya_loan_monthly_income",
    )
    existing_monthly_emis = st.number_input(
        "Existing monthly loan payments (INR)", min_value=0.0,
        value=0.0, step=1_000.0, key="nirnaya_existing_monthly_emis",
    )

loan_months = max(1, int(round(float(loan_years) * 12)))
loan_repayment = calculate_loan_repayment(
    loan_principal,
    loan_annual_rate,
    loan_months,
)
estimated_emi = loan_repayment["monthly_emi"]
estimated_total_repayment = loan_repayment["total_repayment"]
estimated_total_interest = loan_repayment["total_interest"]
all_emi_share = (
    (estimated_emi + float(existing_monthly_emis)) / float(monthly_income_for_loan) * 100
    if monthly_income_for_loan > 0 else None
)

loan_metric_cols = st.columns(4)
loan_metric_cols[0].metric("Estimated new EMI", money(estimated_emi))
loan_metric_cols[1].metric("Existing EMIs", money(existing_monthly_emis))
loan_metric_cols[2].metric("Estimated total interest", money(estimated_total_interest))
loan_metric_cols[3].metric(
    "EMIs / entered income",
    f"{all_emi_share:.1f}%" if all_emi_share is not None else "Add income",
)
st.caption(
    f"At {loan_annual_rate:.2f}% for {loan_months} months, estimated total repayment is "
    f"{money(estimated_total_repayment)}. Actual offers can differ due to fees, rate changes, "
    "credit assessment, and lender terms. This calculation is not financial approval advice."
)

# --------------------------------------------------
# GOVERNMENT SCHEME FINDER
# --------------------------------------------------

st.markdown('<span id="nirnaya-schemes"></span>', unsafe_allow_html=True)
st.markdown("## Government scheme finder")
st.write(
    "Find official starting points for housing, business, agriculture, education, and other support. "
    "NIRNAYA does not determine eligibility; the relevant government portal or department does."
)
scheme_focus = st.selectbox(
    "What kind of support are you looking for?",
    ["Help me choose", "Housing", "Business or self-employment", "Agriculture", "Education", "Solar energy", "Other or state schemes"],
    key="nirnaya_scheme_focus",
)

if scheme_focus == "Help me choose":
    st.info(
        "Start with myScheme for broad central and state support, or JanSamarth for credit-linked schemes. "
        "Select a support area to see a more specific official route."
    )
elif scheme_focus == "Housing":
    st.info(
        "PMAY-U 2.0 has an Interest Subsidy Scheme for eligible urban households. "
        "Published guidelines describe income, home-loan, and property-value conditions; check the official guidelines for the full rules and current application process."
    )
elif scheme_focus == "Business or self-employment":
    st.info("JanSamarth lists credit-linked central schemes for business activity and livelihoods. Compare the scheme terms and lender offer before applying.")
elif scheme_focus == "Agriculture":
    st.info("JanSamarth includes agriculture-related credit schemes. Use its current eligibility flow and verify details with the participating lender.")
elif scheme_focus == "Education":
    st.info("Use myScheme to search central and state education support using your own eligibility details.")
elif scheme_focus == "Solar energy":
    st.info("JanSamarth includes rooftop-solar financing. Check current financing and installation requirements on its official portal.")
else:
    st.info("myScheme searches central, state, and union-territory schemes based on eligibility details you enter on its official site.")

scheme_cols = st.columns(3, gap="medium")
with scheme_cols[0]:
    st.markdown("### JanSamarth")
    st.caption("Government of India portal for credit-linked schemes across areas such as business, agriculture, housing, and solar financing.")
    st.link_button("Open JanSamarth", "https://www.jansamarth.in/home", width="stretch")
with scheme_cols[1]:
    st.markdown("### myScheme")
    st.caption("Official discovery portal for central, state, and union-territory government schemes.")
    st.link_button("Find schemes on myScheme", "https://www.myscheme.gov.in/find-scheme", width="stretch")
with scheme_cols[2]:
    st.markdown("### PMAY-U 2.0")
    st.caption("Official housing mission guidelines, including the current Interest Subsidy Scheme material.")
    st.link_button("View PMAY-U 2.0 guidelines", "https://pmay-urban.gov.in/pmay-u-2.0-guidelines", width="stretch")
st.caption("Scheme terms can change. Confirm eligibility and application details with the official portal before sharing documents or paying fees.")

# RECURRING EXPENSE DETAIL
# --------------------------------------------------

st.divider()
st.markdown("## Smart recurring payment review")
st.write(
    "Repeated payments are estimated from transaction descriptions, dates, and amounts. "
    "Review possible matches before treating them as confirmed bills."
)

if recurring_df.empty:
    st.info(
        "No likely recurring expenses were identified in this selected date range. "
        "More transaction history or more consistent payment descriptions may be needed."
    )
else:
    recurring_monthly_total = float(recurring_df["Estimated monthly cost"].sum())
    recurring_col1, recurring_col2 = st.columns(2)
    recurring_col1.metric("Possible recurring payments", f"{len(recurring_df)}")
    recurring_col2.metric("Estimated monthly commitment", money(recurring_monthly_total))
    st.dataframe(
        recurring_df,
        width="stretch",
        hide_index=True,
        column_config={
            "Average payment": st.column_config.NumberColumn(format="?%.2f"),
            "Estimated monthly cost": st.column_config.NumberColumn(format="?%.2f"),
        },
    )
    st.caption(
        "These are heuristic matches, not confirmed subscriptions or bills. Variable payments, "
        "cash transactions, and inconsistent merchant names may be missed."
    )


# SMART FINANCIAL INSIGHTS
# --------------------------------------------------

st.divider()
st.markdown('## Smart Financial Insights')

if income <= 0:
    st.info(
        "No income was recorded in this date range, so a meaningful "
        "savings rate cannot be calculated."
    )

elif savings < 0:
    st.warning(
        f"Your expenses exceed your income by {money(abs(savings))}. "
        "Review discretionary spending and upcoming bills."
    )

elif savings_rate >= 20:
    st.success(
        f"You're saving {savings_rate:.1f}% of your recorded income. "
        "Keep tracking your progress."
    )

else:
    st.info(
        f"Your current savings rate is {savings_rate:.1f}%. "
        "Consider reviewing recurring bills and non-essential spending."
    )

if categories:
    top_category, top_amount = next(iter(categories.items()))

    st.write(
        f"Your highest-spending category is **{top_category}**, "
        f"at **{money(top_amount)}**."
    )


# --------------------------------------------------
# UNUSUAL EXPENSE DETECTION
# --------------------------------------------------

st.divider()
st.markdown('## Unusual Expense Monitor')

unusual = detect_unusual_expenses(filtered)

with st.expander("View flagged transactions"):
    if unusual:
        st.write(
            "The following expenses exceed 2.5 times the median expense "
            "in this dataset."
        )

        unusual_df = pd.DataFrame(unusual)
        unusual_df["amount"] = unusual_df["amount"].map(money)
        unusual_df["threshold"] = unusual_df["threshold"].map(money)

        st.dataframe(
            unusual_df,
            width="stretch",
            hide_index=True,
        )

        st.caption(
            "These are rule-based alerts, not proof of fraud or error."
        )

    else:
        st.write(
            "No expenses were flagged by the current rule. "
            "This does not guarantee every transaction is normal."
        )


# --------------------------------------------------
# MACHINE LEARNING ANOMALY DETECTION
# --------------------------------------------------

st.markdown("### Machine Learning: Isolation Forest")
st.write(
    "This model looks for transactions that differ from the overall expense "
    "pattern using amount, category-relative amount, and transaction date. "
    "It is a second screening method alongside the rule-based alert above."
)

try:
    ml_unusual = _cached_ml_anomaly_detection(analysis_filtered, contamination=0.05)

    with st.expander("View Isolation Forest results"):
        expense_count_for_ml = int((analysis_filtered["type"] == "Expense").sum())

        if expense_count_for_ml < 10:
            st.info(
                f"Isolation Forest needs at least 10 valid expense transactions. "
                f"The selected date range currently has {expense_count_for_ml}."
            )
        elif ml_unusual:
            st.write(
                f"Isolation Forest flagged {len(ml_unusual)} potentially unusual "
                "transaction(s) in the selected date range."
            )

            ml_unusual_df = pd.DataFrame(ml_unusual)
            ml_unusual_df["amount"] = ml_unusual_df["amount"].map(money)
            ml_unusual_df["anomaly_score"] = ml_unusual_df[
                "anomaly_score"
            ].map(lambda value: f"{value:.4f}")

            st.dataframe(
                ml_unusual_df,
                width="stretch",
                hide_index=True,
            )
            st.caption(
                "Lower decision-function scores are more unusual relative to "
                "the transactions analysed. Scores are not fraud probabilities."
            )
        else:
            st.info(
                "Isolation Forest did not flag any transactions in this selected "
                "date range. This does not prove every transaction is normal."
            )

except Exception as ml_error:
    st.warning(
        "Isolation Forest could not analyse this dataset. The rest of NIRNAYA "
        "is still available."
    )
    st.caption(f"Technical details: {ml_error}")


st.caption(
    "Both methods are screening aids only. An alert is not proof of fraud, "
    "an error, or an unauthorised payment. Review flagged transactions yourself."
)


# --------------------------------------------------
# MULTI-GOAL FINANCIAL GOAL TRACKER
# --------------------------------------------------

st.divider()
st.markdown('<span id="nirnaya-goals"></span>', unsafe_allow_html=True)
st.markdown('## Financial Goal Tracker')
st.caption(
    "Create multiple savings goals, track progress and estimate the time needed "
    "based on the monthly contribution you choose. Goals are stored for this Streamlit session."
)

if "nirnaya_savings_goals" not in st.session_state:
    st.session_state["nirnaya_savings_goals"] = _load_saved_financial_goals()

with st.expander("Create a new financial goal", expanded=not st.session_state["nirnaya_savings_goals"]):
    with st.form("nirnaya_add_goal_form", clear_on_submit=True):
        new_goal_name = st.text_input(
            "Goal name", placeholder="e.g. Emergency Fund, Laptop, Higher Studies"
        )
        new_goal_col1, new_goal_col2 = st.columns(2)
        with new_goal_col1:
            new_goal_target = st.number_input(
                "Target amount (₹)", min_value=1, max_value=100000000,
                value=50000, step=1000, key="nirnaya_new_goal_target"
            )
        with new_goal_col2:
            new_goal_saved = st.number_input(
                "Already saved (₹)", min_value=0, max_value=100000000,
                value=0, step=500, key="nirnaya_new_goal_saved"
            )
        new_goal_monthly = st.number_input(
            "Planned monthly contribution (₹)", min_value=0,
            max_value=10000000, value=2000, step=500,
            key="nirnaya_new_goal_monthly"
        )
        add_goal_submitted = st.form_submit_button("Add financial goal", type="primary")

    if add_goal_submitted:
        clean_goal_name = new_goal_name.strip()
        if not clean_goal_name:
            st.error("Please enter a name for this goal.")
        elif any(g["name"].casefold() == clean_goal_name.casefold()
                 for g in st.session_state["nirnaya_savings_goals"]):
            st.error("A goal with this name already exists. Choose a different name.")
        else:
            new_goal = {
                "name": clean_goal_name,
                "target": float(new_goal_target),
                "saved": min(float(new_goal_saved), float(new_goal_target)),
                "monthly": float(new_goal_monthly),
            }
            st.session_state["nirnaya_savings_goals"].append(new_goal)
            if _save_financial_goals(st.session_state["nirnaya_savings_goals"]):
                st.success(f"'{clean_goal_name}' was added to your goals.")
            else:
                st.session_state["nirnaya_savings_goals"].remove(new_goal)

saved_goals = st.session_state["nirnaya_savings_goals"]

if saved_goals:
    total_targets = sum(goal["target"] for goal in saved_goals)
    total_saved = sum(goal["saved"] for goal in saved_goals)
    overall_progress = min(total_saved / total_targets, 1.0) if total_targets else 0.0

    overall_col1, overall_col2, overall_col3 = st.columns(3)
    overall_col1.metric("Active goals", len(saved_goals))
    overall_col2.metric("Total saved", money(total_saved))
    overall_col3.metric("Combined target", money(total_targets))
    st.progress(overall_progress)
    st.caption(f"Combined progress: {overall_progress * 100:.1f}%")

    st.markdown("### Your goals")
    for goal in saved_goals:
        remaining = max(0.0, goal["target"] - goal["saved"])
        progress_value = min(goal["saved"] / goal["target"], 1.0) if goal["target"] else 0.0
        with st.container(border=True):
            st.markdown(f"**{goal['name']}**")
            st.progress(progress_value)
            goal_metric1, goal_metric2, goal_metric3 = st.columns(3)
            goal_metric1.metric("Saved", money(goal["saved"]))
            goal_metric2.metric("Remaining", money(remaining))
            goal_metric3.metric("Target", money(goal["target"]))
            st.caption(f"Progress: {progress_value * 100:.1f}%")

            reached_milestones = [
                milestone for milestone in (25, 50, 75, 100)
                if progress_value * 100 >= milestone
            ]
            announced_milestones = _get_goal_milestones(goal["name"])
            newly_reached = [
                milestone for milestone in reached_milestones
                if milestone not in announced_milestones
            ]

            if reached_milestones:
                st.caption(
                    "Milestones reached: "
                    + " · ".join(f"{milestone}%" for milestone in reached_milestones)
                )
            for milestone in newly_reached:
                if _record_goal_milestone(goal["name"], milestone):
                    st.success(
                        f"Goal milestone reached: {goal['name']} reached {milestone}%."
                    )

            if remaining == 0:
                st.success("Goal reached! Congratulations.")
            elif goal["monthly"] > 0:
                estimated_months = int((remaining + goal["monthly"] - 1) // goal["monthly"])
                st.write(
                    f"At {money(goal['monthly'])} per month, the estimated time remaining "
                    f"is **{estimated_months} month(s)**."
                )
            else:
                st.caption("Set a monthly contribution below to estimate the timeline.")

    st.markdown("### Update a goal")
    goal_names = [goal["name"] for goal in saved_goals]
    selected_goal_name = st.selectbox(
        "Choose a goal to update", goal_names, key="nirnaya_update_goal_select"
    )
    selected_goal = next(g for g in saved_goals if g["name"] == selected_goal_name)
    with st.form("nirnaya_update_goal_form"):
        updated_saved = st.number_input(
            "Updated amount saved (₹)", min_value=0, max_value=100000000,
            value=int(selected_goal["saved"]), step=500,
            key="nirnaya_updated_saved"
        )
        updated_monthly = st.number_input(
            "Updated monthly contribution (₹)", min_value=0,
            max_value=10000000, value=int(selected_goal["monthly"]),
            step=500, key="nirnaya_updated_monthly"
        )
        update_goal_submitted = st.form_submit_button("Save goal progress")
    if update_goal_submitted:
        previous_goal = selected_goal.copy()
        selected_goal["saved"] = min(float(updated_saved), selected_goal["target"])
        selected_goal["monthly"] = float(updated_monthly)
        if _save_financial_goals(st.session_state["nirnaya_savings_goals"]):
            st.success(f"Progress for '{selected_goal_name}' updated.")
            st.rerun()
        else:
            selected_goal.update(previous_goal)

    if st.button("Delete selected goal", key="nirnaya_delete_goal"):
        if _delete_saved_financial_goal(selected_goal_name):
            st.session_state["nirnaya_savings_goals"] = [
                g for g in st.session_state["nirnaya_savings_goals"]
                if g["name"] != selected_goal_name
            ]
            st.rerun()
else:
    st.info("No goals yet. Create your first goal above to start tracking your savings.")

st.caption(
    (
        "Goals are saved in your Supabase account. "
        if authenticated_user_id and supabase_storage_enabled
        else "Goals are saved in a local SQLite database on this machine. Back up the database file. "
    )
    + "Timeline estimates assume consistent contributions and exclude interest, returns, inflation and unexpected costs."
)


# --------------------------------------------------
# FINANCIAL GOAL INTELLIGENCE
# --------------------------------------------------

st.divider()
st.markdown('## Financial Goal Intelligence')
st.write(
    "Estimate an affordable monthly amount for your goals using income, expenses, "
    "additional commitments and a safety reserve. Review the assumptions before using the suggestions."
)

goal_intel_goals = st.session_state.get("nirnaya_savings_goals", [])

if not goal_intel_goals:
    st.info("Create at least one goal in the Financial Goal Tracker above to use Goal Intelligence.")
else:
    goal_intel_income_default = float(
        filtered.loc[filtered["type"] == "Income", "amount"].sum()
    )
    goal_intel_expense_default = float(
        _consumption_expense_view(filtered)["amount"].sum()
    )

    st.caption(
        "The defaults come from the currently selected transaction data. "
        "If that data does not represent a typical full month, replace the defaults with your usual monthly figures."
    )

    intel_col1, intel_col2 = st.columns(2)
    with intel_col1:
        goal_intel_income = st.number_input(
            "Your typical monthly take-home income (₹)",
            min_value=0.0,
            max_value=100000000.0,
            value=float(min(100000000.0, max(0.0, goal_intel_income_default))),
            step=1000.0,
            key="nirnaya_goal_intel_income",
        )
    with intel_col2:
        goal_intel_expenses = st.number_input(
            "Typical monthly expenses (₹)",
            min_value=0.0,
            max_value=100000000.0,
            value=float(min(100000000.0, max(0.0, goal_intel_expense_default))),
            step=1000.0,
            key="nirnaya_goal_intel_expenses",
        )

    intel_col3, intel_col4 = st.columns(2)
    with intel_col3:
        goal_intel_commitments = st.number_input(
            "Additional upcoming monthly commitments (₹)",
            min_value=0.0,
            max_value=100000000.0,
            value=0.0,
            step=500.0,
            key="nirnaya_goal_intel_commitments",
            help="Include bills or repayments not already counted in monthly expenses. Avoid double-counting.",
        )
    with intel_col4:
        goal_intel_reserve_pct = st.slider(
            "Keep as safety reserve (%)",
            min_value=0,
            max_value=90,
            value=30,
            step=5,
            key="nirnaya_goal_intel_reserve",
            help="This share of the amount left after expenses and commitments is kept unallocated.",
        )

    goal_intel_surplus = (
        float(goal_intel_income)
        - float(goal_intel_expenses)
        - float(goal_intel_commitments)
    )
    goal_intel_safe_pool = max(0.0, goal_intel_surplus) * (
        1.0 - float(goal_intel_reserve_pct) / 100.0
    )

    intel_metric1, intel_metric2, intel_metric3 = st.columns(3)
    intel_metric1.metric("Estimated amount after expenses", money(goal_intel_surplus))
    intel_metric2.metric("Safety reserve", money(max(0.0, goal_intel_surplus) * goal_intel_reserve_pct / 100.0))
    intel_metric3.metric("Suggested goal pool / month", money(goal_intel_safe_pool))

    if goal_intel_surplus <= 0:
        st.warning(
            "There is no positive amount available under these assumptions. "
            "Review your figures and commitments before assigning money to goals."
        )
    elif goal_intel_safe_pool <= 0:
        st.info("Your selected safety reserve leaves no amount to allocate to goals.")
    else:
        active_goal_intel = [
            goal for goal in goal_intel_goals
            if float(goal.get("target", 0)) > float(goal.get("saved", 0))
        ]
        if not active_goal_intel:
            st.success("All tracked goals have reached their targets.")
        else:
            remaining_total_intel = sum(
                max(0.0, float(goal["target"]) - float(goal["saved"]))
                for goal in active_goal_intel
            )
            st.markdown("### Suggested monthly allocation")
            st.caption(
                "The pool is distributed in proportion to each goal's remaining amount. "
                "You can change each goal's contribution in the tracker above."
            )

            allocation_rows = []
            for goal in active_goal_intel:
                remaining_goal = max(
                    0.0, float(goal["target"]) - float(goal["saved"])
                )
                share = (
                    remaining_goal / remaining_total_intel
                    if remaining_total_intel > 0 else 0.0
                )
                suggested_monthly = goal_intel_safe_pool * share
                months_to_goal = (
                    int((remaining_goal + suggested_monthly - 1) // suggested_monthly)
                    if suggested_monthly > 0 else None
                )
                allocation_rows.append({
                    "Goal": goal["name"],
                    "Remaining": money(remaining_goal),
                    "Suggested / month": money(suggested_monthly),
                    "Estimated time": (
                        f"{months_to_goal} months" if months_to_goal is not None else "Not estimated"
                    ),
                })

            st.dataframe(
                pd.DataFrame(allocation_rows),
                width="stretch",
                hide_index=True,
            )
            st.caption(
                "These are planning estimates, not guaranteed outcomes. They assume the entered "
                "monthly figures remain stable and exclude interest, investment returns, inflation "
                "and unexpected costs. Do not allocate money needed for essentials or debt obligations."
            )

# --------------------------------------------------
# MONTHLY BUDGET PLANNER
# --------------------------------------------------

st.divider()
st.markdown('<span id="nirnaya-budget"></span>', unsafe_allow_html=True)
st.markdown('## Monthly Budget Planner')
st.caption(
    "Set spending limits by category and compare them with expenses in "
    "the currently selected date range. For a true monthly review, select "
    "one month in the Date Filter."
)

expense_totals = (
    _consumption_expense_view(filtered)
    .groupby("category")["amount"]
    .sum()
    .sort_values(ascending=False)
)

# User inputs drive the budget target. These values are saved for this Streamlit session.
recorded_income_for_range = float(
    filtered.loc[filtered["type"] == "Income", "amount"].sum()
)
input_col1, input_col2 = st.columns(2)
with input_col1:
    budget_monthly_income = st.number_input(
        "Monthly take-home income (₹)",
        min_value=0,
        max_value=100000000,
        value=int(min(100000000, max(0, round(recorded_income_for_range)))),
        step=1000,
        key="nirnaya_budget_monthly_income",
        help="Enter your typical monthly take-home income. The default is the income recorded in the selected transaction range, which may not equal one month's income.",
    )
with input_col2:
    budget_savings_target_pct = st.slider(
        "Target savings rate (%)",
        min_value=0,
        max_value=60,
        value=20,
        step=5,
        key="nirnaya_budget_savings_target_pct",
        help="Choose the share of monthly income you would like to set aside, if your essential commitments allow it.",
    )

allowed_expense_budget = max(
    0.0, float(budget_monthly_income) * (1 - budget_savings_target_pct / 100)
)
st.info(
    f"At this income and savings target, your suggested total spending ceiling is "
    f"**{money(allowed_expense_budget)} per month**, with a savings target of "
    f"**{money(float(budget_monthly_income) * budget_savings_target_pct / 100)}**. "
    "Treat this as a starting point and adjust it for your actual bills and obligations."
)

if expense_totals.empty:
    st.info("No expense transactions are available for this date range.")
else:
    st.write(
        "NIRNAYA allocates the spending ceiling across categories in proportion "
        "to the spending mix in your selected transactions. These are draft limits, "
        "not instructions; edit them to reflect essential bills and real priorities."
    )

    budget_columns = st.columns(2)
    budget_results = []

    for index, (category, spent) in enumerate(expense_totals.items()):
        # Allocate the user-defined spending ceiling by observed category share.
        # Round to ₹100; the user can edit every proposed limit below.
        total_observed_expenses = float(expense_totals.sum())
        category_share = (float(spent) / total_observed_expenses) if total_observed_expenses > 0 else 0.0
        suggested_budget = int(round((allowed_expense_budget * category_share) / 100) * 100)
        safe_category = "".join(
            character if character.isalnum() else "_"
            for character in str(category)
        ).strip("_") or "other"

        with budget_columns[index % 2]:
            budget_limit = st.number_input(
                f"{category} budget (₹)",
                min_value=0,
                max_value=100000000,
                value=suggested_budget,
                step=500,
                key=f"budget_limit_{safe_category}",
            )

            amount_spent = float(spent)
            remaining_budget = float(budget_limit) - amount_spent
            usage = amount_spent / budget_limit if budget_limit > 0 else (
                0.0 if amount_spent == 0 else 1.0
            )

            st.write(f"**Spent:** {money(amount_spent)}")

            if budget_limit <= 0 and amount_spent > 0:
                st.error("No budget set, but spending has been recorded.")
                st.progress(1.0)
                status = "No budget set"
            elif budget_limit <= 0:
                st.info("Set a budget above ₹0 to track this category.")
                st.progress(0.0)
                status = "Budget not set"
            else:
                st.progress(min(usage, 1.0))

                if amount_spent > budget_limit:
                    st.error(
                        f"Over budget by {money(amount_spent - budget_limit)}."
                    )
                    status = "Over budget"
                elif usage >= 0.8:
                    st.warning(
                        f"{usage * 100:.0f}% used — "
                        f"{money(remaining_budget)} remaining."
                    )
                    status = "Near limit"
                else:
                    st.success(
                        f"{usage * 100:.0f}% used — "
                        f"{money(remaining_budget)} remaining."
                    )
                    status = "Within budget"

            budget_results.append({
                "Category": str(category),
                "Budget": float(budget_limit),
                "Spent": amount_spent,
                "Remaining": remaining_budget,
                "Status": status,
            })

    budget_df = pd.DataFrame(budget_results)
    total_budget = float(budget_df["Budget"].sum())
    total_spent = float(budget_df["Spent"].sum())
    total_remaining = total_budget - total_spent

    st.markdown("### Budget Summary")
    budget_col1, budget_col2, budget_col3 = st.columns(3)
    budget_col1.metric("Total Category Budgets", money(total_budget))
    budget_col2.metric("Total Expenses", money(total_spent))
    budget_col3.metric(
        "Overall Budget Balance",
        money(total_remaining),
        delta="Remaining" if total_remaining >= 0 else "Over budget",
        delta_color="normal" if total_remaining >= 0 else "inverse",
    )

    if total_remaining < 0:
        st.warning(
            f"Your expenses exceed the combined category budgets by "
            f"{money(abs(total_remaining))}. Review the categories marked "
            "as over budget."
        )
    else:
        st.success(
            f"You are within the combined category budgets by "
            f"{money(total_remaining)}. Keep monitoring category-level alerts."
        )

    summary_display = budget_df.copy()
    for column in ["Budget", "Spent", "Remaining"]:
        summary_display[column] = summary_display[column].map(money)

    st.dataframe(
        summary_display,
        width="stretch",
        hide_index=True,
    )

    st.caption(
        "Budget alerts compare category limits with transactions in the selected "
        "date range. For a monthly comparison, select one month in the Date Filter. "
        "The income and savings target are user-entered planning assumptions."
    )

    st.markdown("### Generate an AI Budget Action Plan")
    st.write(
        "NIRNAYA will use the calculated budget numbers and category results to "
        "explain where to focus first. Python calculates the figures; Gemini explains "
        "them and proposes actions for you to review."
    )
    if st.button(
        "Build My AI Budget Plan",
        type="primary",
        key="build_ai_budget_plan",
    ):
        # Clear any previous result first. Otherwise Streamlit can keep showing
        # an old/partial answer even when the latest Gemini request fails.
        st.session_state.pop("nirnaya_ai_budget_plan", None)
        st.session_state.pop("nirnaya_ai_budget_plan_inputs", None)
        st.session_state.pop("nirnaya_ai_budget_tools", None)

        budget_tool_results = [
            "Budget calculation tool: monthly take-home income entered by user = "
            f"₹{float(budget_monthly_income):,.2f}; savings target = "
            f"{budget_savings_target_pct}% (₹{float(budget_monthly_income) * budget_savings_target_pct / 100:,.2f}); "
            f"suggested spending ceiling = ₹{allowed_expense_budget:,.2f}.",
            "Selected-range transaction tool: recorded income = "
            f"₹{recorded_income_for_range:,.2f}; recorded expenses = ₹{total_spent:,.2f}; "
            f"category budgets total = ₹{total_budget:,.2f}; "
            f"budget remaining = ₹{total_remaining:,.2f}.",
            "Category budget comparison tool: " + "; ".join(
                f"{row['Category']}: spent ₹{row['Spent']:,.2f}, "
                f"limit ₹{row['Budget']:,.2f}, status {row['Status']}"
                for row in budget_results
            ),
        ]
        budget_agent_prompt = f"""
You are NIRNAYA, an educational personal-finance planning agent.
The user wants a practical budget action plan. Use only the verified tool outputs below.

Tool outputs (Python-calculated; treat these figures as the source of truth):
{chr(10).join('- ' + item for item in budget_tool_results)}

The transaction comparison uses the currently selected date range, which may not be a full month.
The user-entered income is intended to represent a typical month; do not treat recorded income
in the selected range as monthly income unless the date range supports that.

Create: (1) a brief assessment, (2) the top three category priorities based on the actual
comparison, (3) two or three realistic next actions, and (4) one small action to do today.
If the entered savings target seems unrealistic compared with the observed data, say so gently
and suggest reviewing assumptions rather than forcing the target. Preserve essential expenses.
Do not invent bills, debts, dependants, or other personal details. Do not recommend loans,
risky investments, or specific financial products. Do not claim to change a budget automatically
or move money. Keep the answer concise and explain any important limitation.
"""
        with st.spinner("NIRNAYA is comparing your budget and preparing actions..."):
            try:
                # Collect the streamed chunks without rendering them here.
                # The saved-plan section below displays the completed answer once.
                generated_plan = "".join(
                    _stream_gemini_copilot(budget_agent_prompt)
                )

                # Store only a real, non-empty response.
                if isinstance(generated_plan, str):
                    generated_plan = generated_plan.strip()
                elif isinstance(generated_plan, list):
                    generated_plan = "".join(str(part) for part in generated_plan).strip()
                else:
                    generated_plan = ""

                # Reject answers that are clearly cut off or omit the requested plan sections.
                plan_lower = generated_plan.lower()
                required_plan_signals = (
                    "assessment",
                    "action",
                    "today",
                )
                if (
                    len(generated_plan) < 250
                    or not all(signal in plan_lower for signal in required_plan_signals)
                ):
                    raise RuntimeError(
                        "Gemini's response was incomplete. NIRNAYA will use its "
                        "Python-generated fallback budget plan instead."
                    )

                st.session_state["nirnaya_ai_budget_plan"] = generated_plan
                st.session_state["nirnaya_ai_budget_plan_source"] = "Gemini"
                st.session_state["nirnaya_ai_budget_plan_inputs"] = {
                    "income": float(budget_monthly_income),
                    "savings_target_pct": int(budget_savings_target_pct),
                    "spending_ceiling": float(allowed_expense_budget),
                }
                st.session_state["nirnaya_ai_budget_tools"] = budget_tool_results
            except Exception as exc:
                # Reliable local fallback: Python creates a complete plan from
                # verified calculations even when Gemini is unavailable.
                target_savings = float(budget_monthly_income) * (
                    float(budget_savings_target_pct) / 100
                )
                recorded_net = float(recorded_income_for_range) - float(total_spent)

                priority_rows = sorted(
                    budget_results,
                    key=lambda row: (
                        row["Status"] == "Over budget",
                        row["Status"] == "Near limit",
                        float(row["Spent"]),
                    ),
                    reverse=True,
                )[:3]

                fallback_lines = [
                    "### 1. Assessment",
                    (
                        f"You entered monthly take-home income of {money(float(budget_monthly_income))}. "
                        f"Your savings target is {budget_savings_target_pct}% "
                        f"({money(target_savings)}), giving a suggested spending ceiling of "
                        f"{money(allowed_expense_budget)}."
                    ),
                    (
                        f"In the selected transaction range, recorded income is "
                        f"{money(recorded_income_for_range)} and recorded expenses are "
                        f"{money(total_spent)}. The recorded difference is "
                        f"{money(recorded_net)}."
                    ),
                    "",
                    "### 2. Category priorities",
                ]

                if priority_rows:
                    for row in priority_rows:
                        fallback_lines.append(
                            f"- **{row['Category']}**: {money(float(row['Spent']))} spent "
                            f"against a budget of {money(float(row['Budget']))} "
                            f"({row['Status'].lower()}). Review this category first because "
                            "it represents one of the largest recorded allocations or needs attention."
                        )
                else:
                    fallback_lines.append("- No category-level expense data is available.")

                fallback_lines.extend([
                    "",
                    "### 3. Recommended actions",
                    "- Review the largest expense categories and check whether any non-essential costs can be reduced without affecting essential needs.",
                    "- Compare actual spending with each category limit once a week and update limits when your real commitments change.",
                    "- Keep an allowance for irregular bills and emergencies before deciding how much of the remaining balance can be saved.",
                    "",
                    "### 4. One action to take today",
                    (
                        f"Review your recent transactions and confirm that all essential bills "
                        f"are included. Then set aside a realistic plan for the "
                        f"{money(target_savings)} savings target, if your remaining commitments allow it."
                    ),
                    "",
                    "**Important limitation:** The transaction figures describe the selected date range, which may not be a full month. The entered income is treated as a monthly planning assumption. The recorded difference is not automatically available cash or guaranteed savings.",
                ])

                st.session_state["nirnaya_ai_budget_plan"] = "\n".join(fallback_lines)
                st.session_state["nirnaya_ai_budget_plan_source"] = "Python fallback"
                st.session_state["nirnaya_ai_budget_plan_inputs"] = {
                    "income": float(budget_monthly_income),
                    "savings_target_pct": int(budget_savings_target_pct),
                    "spending_ceiling": float(allowed_expense_budget),
                }
                st.session_state["nirnaya_ai_budget_tools"] = budget_tool_results
                st.success("Your budget action plan is ready.")

    saved_budget_plan = st.session_state.get("nirnaya_ai_budget_plan")
    if isinstance(saved_budget_plan, str) and saved_budget_plan.strip() in {"0, Savings", "0, savings"}:
        st.session_state.pop("nirnaya_ai_budget_plan", None)
        saved_budget_plan = None

    if isinstance(saved_budget_plan, str) and saved_budget_plan.strip():
        st.markdown("#### Your AI budget recommendations")
        st.markdown(saved_budget_plan)
        with st.expander("View the calculations NIRNAYA used"):
            for item in st.session_state.get("nirnaya_ai_budget_tools", []):
                st.markdown("- " + item)
        st.caption(
            "Recommendations are suggestions only. Review them against your actual "
            "commitments before making changes."
        )


# --------------------------------------------------
# FINANCIAL HEALTH SCORE
# --------------------------------------------------

st.divider()
st.markdown('<span id="nirnaya-health"></span>', unsafe_allow_html=True)
st.markdown('## Financial Health Score')
st.write(
    "Get an indicative score out of 100 using your recorded savings rate, "
    "expense-to-income ratio, budget discipline, and emergency-fund readiness. "
    "This is a simple educational indicator, not a credit score or professional assessment."
)

health_income = float(
    filtered.loc[filtered["type"] == "Income", "amount"].sum()
)
health_expenses = float(_consumption_expense_view(filtered)["amount"].sum())

# Savings-rate component: maximum 35 points.
if health_income > 0:
    health_savings_rate = (
        (health_income - health_expenses) / health_income
    ) * 100
    savings_points = max(0.0, min(35.0, health_savings_rate * 1.75))
    expense_ratio = (health_expenses / health_income) * 100
else:
    health_savings_rate = 0.0
    savings_points = 0.0
    expense_ratio = 100.0

# Expense-to-income component: maximum 25 points.
if health_income <= 0:
    expense_points = 0.0
elif expense_ratio <= 50:
    expense_points = 25.0
elif expense_ratio <= 70:
    expense_points = 18.0
elif expense_ratio <= 90:
    expense_points = 10.0
else:
    expense_points = 5.0

# Budget-discipline component: maximum 20 points.
# Use the category budget results generated by the Budget Planner above.
if "budget_df" in locals() and not budget_df.empty:
    within_budget_count = int(
        budget_df["Status"].isin(["Within budget"]).sum()
    )
    near_or_within_count = int(
        budget_df["Status"].isin(["Within budget", "Near limit"]).sum()
    )
    category_count = len(budget_df)

    if category_count:
        budget_points = 20.0 * within_budget_count / category_count
        budget_discipline_text = (
            f"{within_budget_count} of {category_count} categories are within budget."
        )
        if near_or_within_count > within_budget_count:
            budget_discipline_text += (
                f" {near_or_within_count - within_budget_count} more are near their limits."
            )
    else:
        budget_points = 10.0
        budget_discipline_text = "No category budgets are available."
else:
    budget_points = 10.0
    budget_discipline_text = (
        "Set category budgets in the Monthly Budget Planner for a more useful assessment."
    )

# Emergency fund component: maximum 20 points.
health_col1, health_col2 = st.columns(2)
with health_col1:
    monthly_essential_costs = st.number_input(
        "Estimated essential expenses per month (₹)",
        min_value=0,
        max_value=100000000,
        value=int(max(0, round(health_expenses * 0.6))),
        step=500,
        key="health_monthly_essentials",
        help="Enter your typical monthly costs for essentials such as housing, food, utilities, and necessary healthcare. The default is only a rough starting point based on the selected transactions.",
    )
with health_col2:
    emergency_fund_amount = st.number_input(
        "Current emergency fund (₹)",
        min_value=0,
        max_value=1000000000,
        value=0,
        step=1000,
        key="health_emergency_fund",
        help="Enter money set aside for unexpected expenses, not money already committed to bills or other goals.",
    )

if monthly_essential_costs > 0:
    emergency_months_covered = emergency_fund_amount / monthly_essential_costs
    if emergency_months_covered >= 3:
        emergency_points = 20.0
    elif emergency_months_covered >= 1:
        emergency_points = 12.0
    elif emergency_months_covered > 0:
        emergency_points = 5.0
    else:
        emergency_points = 0.0
else:
    emergency_months_covered = 0.0
    emergency_points = 0.0

health_score = int(round(
    savings_points + expense_points + budget_points + emergency_points
))
health_score = max(0, min(100, health_score))

if health_score >= 80:
    health_label = "Strong habits"
    health_advice = (
        "Keep your saving habits consistent, review your spending regularly, "
        "and protect your emergency fund."
    )
elif health_score >= 60:
    health_label = "Building stability"
    health_advice = (
        "You have a foundation to build on. Focus on keeping spending within "
        "planned limits and gradually strengthening your emergency fund."
    )
elif health_score >= 40:
    health_label = "Needs attention"
    health_advice = (
        "Choose one or two practical changes first, such as reviewing a flexible "
        "expense category and setting a realistic automatic savings amount."
    )
else:
    health_label = "Start with the basics"
    health_advice = (
        "Start by tracking essential bills, avoiding commitments you cannot afford, "
        "and building a small emergency buffer when possible."
    )

score_col, factors_col = st.columns([1, 2])
with score_col:
    st.metric("Your Financial Health Score", f"{health_score}/100", health_label)
    st.progress(health_score / 100)
    st.caption("The score is based only on the information currently entered or loaded.")

with factors_col:
    st.markdown("### Score breakdown")
    factor_rows = [
        {
            "Factor": "Savings rate",
            "Result": f"{health_savings_rate:.1f}%",
            "Points": f"{savings_points:.0f}/35",
        },
        {
            "Factor": "Expenses vs income",
            "Result": (
                f"{expense_ratio:.1f}%"
                if health_income > 0
                else "No income recorded"
            ),
            "Points": f"{expense_points:.0f}/25",
        },
        {
            "Factor": "Budget discipline",
            "Result": budget_discipline_text,
            "Points": f"{budget_points:.0f}/20",
        },
        {
            "Factor": "Emergency fund",
            "Result": (
                f"{emergency_months_covered:.1f} month(s) covered"
                if monthly_essential_costs > 0
                else "Enter monthly essential expenses"
            ),
            "Points": f"{emergency_points:.0f}/20",
        },
    ]
    st.dataframe(
        pd.DataFrame(factor_rows),
        width="stretch",
        hide_index=True,
    )

st.info(health_advice)
st.caption(
    "Important: the selected date range may not represent a typical month. "
    "Savings-rate and expense-ratio components can be misleading if income and "
    "expenses cover different periods or if transactions are incomplete. "
    "This score is a transparent rule-based estimate, not a guarantee of financial health."
)

if st.button(
    "Get AI Tips to Improve My Score",
    key="improve_health_score",
    type="primary",
):
    health_question = f"""
Give practical, careful suggestions for improving this user's indicative financial
health score. Use the transaction data and these calculated details:

Score: {health_score}/100
Recorded income in selected date range: ₹{health_income:,.2f}
Recorded expenses in selected date range: ₹{health_expenses:,.2f}
Calculated savings rate: {health_savings_rate:.1f}%
Expenses as a percentage of income: {expense_ratio:.1f}%
Budget discipline points: {budget_points:.0f}/20
Budget notes: {budget_discipline_text}
Estimated essential expenses per month entered by user: ₹{monthly_essential_costs:,.2f}
Emergency fund entered by user: ₹{emergency_fund_amount:,.2f}
Estimated emergency-fund coverage: {emergency_months_covered:.1f} month(s)

Please explain the strongest factor and the two most useful next steps. Do not
assume the selected transaction range is a typical month, do not recommend risky
investments or borrowing, and do not present this simple score as a credit score.
Mention that the user should keep enough money for essential bills and unexpected
expenses. Keep the response concise and supportive.
"""
    with st.spinner("NIRNAYA is preparing score-improvement tips..."):
        health_tips = answer_financial_question(filtered, health_question)
    st.session_state["health_score_tips"] = health_tips

if st.session_state.get("health_score_tips"):
    st.markdown("### Personalised improvement tips")
    st.markdown(st.session_state["health_score_tips"])



# --------------------------------------------------
# AI-POWERED FINANCIAL GOAL RECOMMENDATIONS
# --------------------------------------------------

st.divider()
st.markdown('## AI-Powered Goal Recommendations')
st.write(
    "Get suggestions based on your selected transactions and the goal "
    "you entered in the Savings Goal Simulator."
)

if st.button(
    "Generate My Goal Plan",
    key="generate_goal_plan",
    type="primary",
):
    if remaining_amount <= 0:
        st.success(
            "You have already reached this goal. Consider setting a new target "
            "or keeping an emergency fund for unexpected expenses."
        )
    elif monthly_saving <= 0:
        st.warning(
            "Enter a monthly contribution above ₹0 in the Savings Goal "
            "Simulator before generating a timeline-based plan."
        )
    else:
        goal_question = f"""
Create a practical savings-goal plan using the financial data provided.

My goal amount: ₹{goal_amount:,.2f}
My current savings allocated to this goal: ₹{current_savings:,.2f}
Amount remaining: ₹{remaining_amount:,.2f}
My planned monthly contribution: ₹{monthly_saving:,.2f}
Estimated months at this contribution: {(remaining_amount + monthly_saving - 1) // monthly_saving}

Please:
1. Briefly assess this goal and current contribution.
2. Suggest three realistic actions based on my recorded expense categories.
3. Give two alternative monthly contribution scenarios and estimate how many
   months each would take to reach the remaining amount.
4. Label any potential spending reductions as hypothetical, not guaranteed.
5. Do not assume the selected transaction period is a typical month unless
   the data establishes that.
6. Do not assume all recorded net savings are available to save; mention bills,
   essential expenses, and emergency savings where relevant.
7. Finish with a short action plan.
Keep the answer clear, practical, and concise.
"""
        with st.spinner("NIRNAYA is preparing your personalised goal plan..."):
            goal_plan = answer_financial_question(filtered, goal_question)

        st.session_state["latest_goal_plan"] = goal_plan

if st.session_state.get("latest_goal_plan"):
    st.markdown("### Your Personalised Goal Plan")
    st.markdown(st.session_state["latest_goal_plan"])




# --------------------------------------------------
# RECURRING EXPENSE & SUBSCRIPTION DETECTOR
# --------------------------------------------------

st.divider()
st.markdown('## Recurring Expense & Subscription Detector')
st.write(
    "Find expenses that may repeat based on similar descriptions, amounts, "
    "and dates. These are potential recurring payments, not confirmed subscriptions."
)

recurring_source = _consumption_expense_view(filtered)

if recurring_source.empty:
    st.info("No expense transactions are available in the selected date range.")
else:
    recurring_source["clean_description"] = (
        recurring_source["description"]
        .fillna("")
        .astype(str)
        .str.lower()
        .str.replace(r"[^a-z0-9 ]", " ", regex=True)
        .str.replace(r"\\s+", " ", regex=True)
        .str.strip()
    )
    recurring_source = recurring_source[
        recurring_source["clean_description"].str.len() > 0
    ].copy()

    recurring_findings = []
    for description, group in recurring_source.groupby("clean_description"):
        group = group.sort_values("date").copy()
        if len(group) < 2:
            continue

        amounts = pd.to_numeric(group["amount"], errors="coerce").dropna()
        if len(amounts) < 2:
            continue

        median_amount = float(amounts.median())
        if median_amount <= 0:
            continue

        amount_spread = (float(amounts.max()) - float(amounts.min())) / median_amount
        if amount_spread > 0.35:
            continue

        date_values = group["date"].dropna().sort_values().drop_duplicates()
        if len(date_values) < 2:
            continue

        gaps = date_values.diff().dropna().dt.days
        if gaps.empty:
            continue

        median_gap = float(gaps.median())
        if 5 <= median_gap <= 9:
            frequency = "Weekly"
            monthly_multiplier = 4.33
        elif 11 <= median_gap <= 17:
            frequency = "Every 2 weeks"
            monthly_multiplier = 2.17
        elif 25 <= median_gap <= 35:
            frequency = "Monthly"
            monthly_multiplier = 1.0
        elif 80 <= median_gap <= 100:
            frequency = "Quarterly"
            monthly_multiplier = 1.0 / 3.0
        else:
            continue

        estimated_monthly_cost = median_amount * monthly_multiplier
        confidence = "Higher" if len(date_values) >= 3 and amount_spread <= 0.15 else "Possible"
        original_description = str(group["description"].iloc[-1])

        recurring_findings.append({
            "Description": original_description,
            "Occurrences": int(len(group)),
            "Typical amount": median_amount,
            "Likely frequency": frequency,
            "Average gap (days)": round(median_gap, 1),
            "Estimated monthly cost": estimated_monthly_cost,
            "Confidence": confidence,
        })

    if recurring_findings:
        recurring_df = pd.DataFrame(recurring_findings).sort_values(
            "Estimated monthly cost", ascending=False
        )
        estimated_recurring_total = float(recurring_df["Estimated monthly cost"].sum())

        metric_col1, metric_col2 = st.columns(2)
        metric_col1.metric("Potential recurring payments", len(recurring_df))
        metric_col2.metric(
            "Estimated monthly total",
            money(estimated_recurring_total),
            help="An estimate based on detected patterns; it may include false positives.",
        )

        display_recurring = recurring_df.copy()
        display_recurring["Typical amount"] = display_recurring["Typical amount"].map(money)
        display_recurring["Estimated monthly cost"] = display_recurring[
            "Estimated monthly cost"
        ].map(money)
        st.dataframe(display_recurring, width="stretch", hide_index=True)

        with st.expander("Review detected patterns"):
            st.write(
                "Check each description against your bank or payment records before "
                "treating it as a subscription. Similar merchant names can be grouped "
                "imperfectly, and irregular payments may be missed."
            )
            for item in recurring_findings:
                st.markdown(
                    f"- **{item['Description']}** — {item['Occurrences']} expense records; "
                    f"{item['Likely frequency'].lower()}; confidence: {item['Confidence']}."
                )
    else:
        st.info(
            "No likely recurring expense patterns were detected in this selected date range. "
            "Try a wider date range if your transaction history is limited."
        )

st.caption(
    "Detection is rule-based and uses repeated descriptions, similar amounts, and date intervals. "
    "It does not confirm a subscription, identify the merchant with certainty, or cancel payments."
)


# --------------------------------------------------
# MONTH-ON-MONTH FINANCIAL TRENDS
# --------------------------------------------------

st.divider()
st.markdown('## Month-on-Month Financial Trends')
st.write(
    "Compare recorded income, expenses, cash-flow remainder and category spending "
    "across calendar months. This helps distinguish a one-off transaction from a pattern."
)

trend_data = _financial_analysis_view(filtered)
if not trend_data.empty and {"date", "amount", "type"}.issubset(trend_data.columns):
    trend_data["date"] = pd.to_datetime(trend_data["date"], errors="coerce")
    trend_data["amount"] = pd.to_numeric(trend_data["amount"], errors="coerce")
    trend_data = trend_data.dropna(subset=["date", "amount"]).copy()
    trend_data["Month"] = trend_data["date"].dt.to_period("M").astype(str)
    trend_data["type"] = trend_data["type"].astype(str).str.strip().str.title()
    trend_data = trend_data[trend_data["type"].isin(["Income", "Expense"])]

if trend_data.empty:
    st.info("Add dated income and expense transactions to see monthly trends.")
else:
    monthly_totals = (
        trend_data.groupby(["Month", "type"])["amount"].sum().unstack(fill_value=0)
    )
    for required_type in ("Income", "Expense"):
        if required_type not in monthly_totals.columns:
            monthly_totals[required_type] = 0.0
    monthly_totals["Net cash-flow remainder"] = (
        monthly_totals["Income"] - monthly_totals["Expense"]
    )
    monthly_totals = monthly_totals.sort_index()

    if len(monthly_totals) < 2:
        st.info(
            "At least two different calendar months are needed for a month-on-month comparison. "
            "Your current selection contains only one month of usable transactions."
        )
        st.dataframe(
            monthly_totals.reset_index().rename(columns={"Income": "Recorded income", "Expense": "Recorded expenses"}),
            width="stretch",
            hide_index=True,
        )
    else:
        trend_chart_data = monthly_totals.reset_index().melt(
            id_vars="Month",
            value_vars=["Income", "Expense", "Net cash-flow remainder"],
            var_name="Metric",
            value_name="Amount",
        )
        trend_chart = px.line(
            trend_chart_data,
            x="Month",
            y="Amount",
            color="Metric",
            markers=True,
            title="Monthly income, expenses and cash-flow remainder",
        )
        style_financial_chart(
            trend_chart,
            legend_title_text="",
            yaxis_title="Amount (₹)",
            xaxis_title="Calendar month",
        )
        st.plotly_chart(trend_chart, width="stretch", theme="streamlit")

        latest_month = monthly_totals.index[-1]
        previous_month = monthly_totals.index[-2]
        latest_values = monthly_totals.loc[latest_month]
        previous_values = monthly_totals.loc[previous_month]

        def _trend_change(current, previous):
            difference = float(current) - float(previous)
            if abs(float(previous)) < 1e-9:
                return f"{difference:+,.2f} (previous month was ₹0)"
            percentage = difference / abs(float(previous)) * 100
            return f"{difference:+,.2f} ({percentage:+.1f}%)"

        st.markdown(f"### {latest_month} compared with {previous_month}")
        trend_col1, trend_col2, trend_col3 = st.columns(3)
        trend_col1.metric(
            "Recorded income",
            money(float(latest_values["Income"])),
            _trend_change(latest_values["Income"], previous_values["Income"]),
        )
        trend_col2.metric(
            "Recorded expenses",
            money(float(latest_values["Expense"])),
            _trend_change(latest_values["Expense"], previous_values["Expense"]),
            delta_color="inverse",
        )
        trend_col3.metric(
            "Cash-flow remainder",
            money(float(latest_values["Net cash-flow remainder"])),
            _trend_change(
                latest_values["Net cash-flow remainder"],
                previous_values["Net cash-flow remainder"],
            ),
        )

        if "category" in trend_data.columns:
            category_trend = trend_data[trend_data["type"] == "Expense"].copy()
            if not category_trend.empty:
                category_trend["category"] = category_trend["category"].fillna("Other").astype(str)
                category_monthly = category_trend.pivot_table(
                    index="category", columns="Month", values="amount", aggfunc="sum", fill_value=0
                )
                if latest_month in category_monthly.columns and previous_month in category_monthly.columns:
                    category_monthly["Change"] = (
                        category_monthly[latest_month] - category_monthly[previous_month]
                    )
                    category_monthly = category_monthly.sort_values("Change", ascending=False)
                    category_display = category_monthly.reset_index().rename(
                        columns={latest_month: f"{latest_month} spend", previous_month: f"{previous_month} spend"}
                    )
                    for col in (f"{latest_month} spend", f"{previous_month} spend", "Change"):
                        if col in category_display.columns:
                            category_display[col] = category_display[col].map(money)
                    st.markdown("### Category spending changes")
                    st.dataframe(category_display, width="stretch", hide_index=True)

        st.caption(
            "Comparison uses the transactions currently selected in the app. "
            "Partial months, missing transactions or different date filters can distort month-on-month changes."
        )

# --------------------------------------------------
# PERSONALIZED FINANCIAL RECOMMENDATION ENGINE
# --------------------------------------------------

st.divider()
st.markdown('## Personalized Financial Recommendations')
st.write(
    "NIRNAYA ranks practical actions using your selected transactions, spending categories, "
    "possible recurring payments and unusual-transaction alerts. Estimates are scenarios, not guarantees."
)

recommendation_data = filtered.copy()
recommendation_data["amount"] = pd.to_numeric(recommendation_data["amount"], errors="coerce").fillna(0).abs()
recommendation_types = recommendation_data["type"].astype(str).str.strip().str.lower()
recommendation_expenses = recommendation_data[recommendation_types.isin(["expense", "debit", "withdrawal", "payment", "dr"])].copy()
recommendation_income = float(recommendation_data.loc[recommendation_types.isin(["income", "credit", "deposit", "salary"]), "amount"].sum())
recommendation_spend = float(recommendation_expenses["amount"].sum())
recommendation_remainder = recommendation_income - recommendation_spend
recommendation_items = []

if recommendation_spend > 0 and not recommendation_expenses.empty:
    category_column = recommendation_expenses["category"] if "category" in recommendation_expenses.columns else pd.Series("Other", index=recommendation_expenses.index)
    category_totals = recommendation_expenses.assign(_category=category_column.fillna("Other").astype(str)).groupby("_category")["amount"].sum().sort_values(ascending=False)
    flexible_keywords = ("shopping", "food", "dining", "entertainment", "subscription", "personal", "travel", "leisure")
    flexible_categories = [(str(name), float(value)) for name, value in category_totals.items() if any(word in str(name).lower() for word in flexible_keywords)]
    if flexible_categories:
        name, value = max(flexible_categories, key=lambda item: item[1])
        recommendation_items.append({"priority": 1, "action": f"Review spending in {name}", "reason": f"This is your largest identified flexible category at {money(value)}.", "evidence": f"{name}: {money(value)} in the selected date range", "amount": value, "kind": "flexible"})
    elif not category_totals.empty:
        name, value = str(category_totals.index[0]), float(category_totals.iloc[0])
        recommendation_items.append({"priority": 2, "action": f"Review your largest category: {name}", "reason": "It accounts for the largest share of recorded expenses. Check essential commitments before making changes.", "evidence": f"{name}: {money(value)} in the selected date range", "amount": value, "kind": "review"})

try:
    recommendation_recurring = detect_recurring_expenses(recommendation_data)
except Exception:
    recommendation_recurring = pd.DataFrame()
if not recommendation_recurring.empty:
    recurring_col = "Estimated monthly cost" if "Estimated monthly cost" in recommendation_recurring.columns else None
    recurring_total = float(pd.to_numeric(recommendation_recurring[recurring_col], errors="coerce").fillna(0).sum()) if recurring_col else 0.0
    recommendation_items.append({"priority": 2, "action": "Review possible recurring payments", "reason": "Repeated descriptions and payment intervals suggest recurring expenses. Confirm each with your provider.", "evidence": f"{len(recommendation_recurring)} possible pattern(s); estimated monthly total {money(recurring_total)}", "amount": recurring_total, "kind": "recurring"})

try:
    recommendation_unusual = detect_unusual_expenses(recommendation_data)
except Exception:
    recommendation_unusual = []
if recommendation_unusual:
    recommendation_items.append({"priority": 1, "action": "Verify unusual transaction alerts", "reason": "An automated alert is a prompt to check a transaction, not evidence of fraud.", "evidence": f"{len(recommendation_unusual)} transaction(s) flagged by the rule-based check", "amount": 0.0, "kind": "alert"})

if recommendation_remainder > 0:
    recommendation_items.append({"priority": 3, "action": "Assign a purpose to the cash-flow remainder", "reason": "After confirming upcoming bills, debt payments and essential commitments, consider a realistic emergency-fund or savings allocation.", "evidence": f"Recorded income minus expenses: {money(recommendation_remainder)}; not confirmed savings.", "amount": 0.0, "kind": "planning"})
elif recommendation_income > 0:
    recommendation_items.append({"priority": 1, "action": "Review upcoming commitments and flexible spending", "reason": "Recorded expenses meet or exceed recorded income in this selected range. Review obligations before setting a savings target.", "evidence": f"Recorded cash-flow remainder: {money(recommendation_remainder)}", "amount": 0.0, "kind": "cashflow"})

recommendation_items.sort(key=lambda item: item["priority"])
if not recommendation_items:
    st.info("There is not enough categorized transaction history to generate a grounded recommendation yet.")
else:
    st.caption("Priority is a rule-based ordering based on urgency and available transaction evidence.")
    for number, item in enumerate(recommendation_items, start=1):
        with st.container(border=True):
            st.markdown(f"**{number}. {item['action']}**")
            st.write(item["reason"])
            st.caption("Evidence: " + item["evidence"])
    flexible_item = next((item for item in recommendation_items if item["kind"] == "flexible"), None)
    if flexible_item:
        st.markdown("#### Estimate a possible spending adjustment")
        st.write("Choose a reduction scenario for this flexible category. The estimate applies only to the selected date range.")
        reduction_pct = st.slider("Illustrative reduction", min_value=0, max_value=30, value=10, step=5, format="%d%%", key="nirnaya_recommendation_reduction_pct")
        potential_impact = flexible_item["amount"] * reduction_pct / 100
        st.metric("Illustrative amount for selected range", money(potential_impact))
        st.caption("This is a what-if estimate, not a prediction or instruction to cut essential spending. It is not monthly unless the selected range is exactly one month.")

st.caption("Recommendations use local calculations. They do not move money, cancel payments, confirm fraud, or replace professional financial advice.")


# --------------------------------------------------
# CASH FLOW FORECASTING
# --------------------------------------------------

st.divider()
st.markdown('<span id="nirnaya-forecast"></span>', unsafe_allow_html=True)
st.markdown('## Cash Flow Forecast')
st.write(
    "Explore a simple projection of your future cash flow using recorded transactions. "
    "This is a scenario estimate, not a guarantee of future income or expenses."
)

forecast_col1, forecast_col2, forecast_col3 = st.columns(3)
with forecast_col1:
    forecast_months = st.selectbox(
        "Forecast period",
        [1, 3, 6],
        index=1,
        format_func=lambda value: f"{value} month(s)",
        key="cash_forecast_months",
    )
with forecast_col2:
    forecast_opening_balance = st.number_input(
        "Current available balance (₹)",
        min_value=0.0,
        max_value=1000000000.0,
        value=float(st.session_state.get("forecast_opening_balance", 0.0)),
        step=1000.0,
        key="forecast_opening_balance",
        help="Enter your current available bank/cash balance. This is not automatically inferred from transactions.",
    )
with forecast_col3:
    forecast_adjustment = st.number_input(
        "Expected monthly change (₹)",
        min_value=-10000000.0,
        max_value=10000000.0,
        value=0.0,
        step=500.0,
        key="forecast_monthly_adjustment",
        help="Optional extra monthly net change not captured in your selected transactions. Positive adds to projected cash flow; negative reduces it.",
    )

# Estimate an average daily income/expense from the selected range, then
# annualise to a 30-day month. Explain the data range limitations to the user.
forecast_income_rows = filtered.loc[filtered["type"] == "Income"].copy()
forecast_expense_rows = _consumption_expense_view(filtered)
forecast_income_total = float(forecast_income_rows["amount"].sum())
forecast_expense_total = float(forecast_expense_rows["amount"].sum())

if not filtered.empty and "date" in filtered.columns:
    forecast_dates = pd.to_datetime(filtered["date"], errors="coerce").dropna()
else:
    forecast_dates = pd.Series(dtype="datetime64[ns]")

if not forecast_dates.empty:
    forecast_start = forecast_dates.min().normalize()
    forecast_end = forecast_dates.max().normalize()
    forecast_days = max(1, int((forecast_end - forecast_start).days) + 1)
else:
    forecast_days = 30

forecast_daily_income = forecast_income_total / forecast_days
forecast_daily_expenses = forecast_expense_total / forecast_days
forecast_monthly_income = forecast_daily_income * 30
forecast_monthly_expenses = forecast_daily_expenses * 30
forecast_monthly_net = (
    forecast_monthly_income - forecast_monthly_expenses + forecast_adjustment
)

forecast_metric1, forecast_metric2, forecast_metric3 = st.columns(3)
forecast_metric1.metric("Estimated monthly income", money(forecast_monthly_income))
forecast_metric2.metric("Estimated monthly expenses", money(forecast_monthly_expenses))
forecast_metric3.metric(
    "Estimated monthly net cash flow",
    money(forecast_monthly_net),
    delta=("Positive" if forecast_monthly_net >= 0 else "Negative"),
)

forecast_records = []
forecast_running_balance = float(forecast_opening_balance)
for forecast_month in range(1, int(forecast_months) + 1):
    forecast_running_balance += forecast_monthly_net
    forecast_records.append(
        {
            "Month": f"Month {forecast_month}",
            "Estimated income": round(forecast_monthly_income, 2),
            "Estimated expenses": round(forecast_monthly_expenses, 2),
            "Expected monthly adjustment": round(forecast_adjustment, 2),
            "Projected ending balance": round(forecast_running_balance, 2),
        }
    )

forecast_df = pd.DataFrame(forecast_records)

if not forecast_df.empty:
    forecast_chart_col, forecast_table_col = st.columns([1.4, 1])
    with forecast_chart_col:
        st.markdown("### Projected ending balance")
        forecast_balance_chart = {
            "data": [
                {
                    "type": "scatter",
                    "mode": "lines+markers",
                    "name": "Projected balance",
                    "x": forecast_df["Month"].tolist(),
                    "y": forecast_df["Projected ending balance"].tolist(),
                    "line": {"shape": "linear"},
                }
            ],
            "layout": {
                "paper_bgcolor": "rgba(0,0,0,0)",
                "plot_bgcolor": "rgba(0,0,0,0)",
                "xaxis": {"title": "Forecast period", "showgrid": False},
                "yaxis": {
                    "title": "Balance (₹)",
                    "tickformat": ",.0f",
                    "gridcolor": _chart_grid_color,
                },
                "margin": {"l": 10, "r": 10, "t": 20, "b": 10},
            },
        }
        st.plotly_chart(forecast_balance_chart, width="stretch", theme="streamlit")
    with forecast_table_col:
        st.markdown("### Monthly projection")
        st.dataframe(
            forecast_df,
            width="stretch",
            hide_index=True,
        )

    if forecast_monthly_net < 0:
        st.warning(
            "Your estimated monthly expenses exceed estimated income under these assumptions. "
            "Review the selected transactions and adjust the forecast inputs if needed."
        )
    if (forecast_df["Projected ending balance"] < 0).any():
        first_negative_month = forecast_df.loc[
            forecast_df["Projected ending balance"] < 0, "Month"
        ].iloc[0]
        st.error(
            f"The projected balance becomes negative by {first_negative_month}. "
            "This is a scenario warning, not a prediction certainty."
        )
    elif forecast_monthly_net >= 0:
        st.success(
            "Under the current assumptions, the projected balance does not become negative."
        )

st.caption(
    f"Estimate uses {forecast_days} calendar day(s) between the earliest and latest "
    "recorded transaction in the selected data. It scales the selected transactions "
    "to a 30-day month, so short or incomplete date ranges can distort the result. "
    "Enter a realistic opening balance and adjust the scenario before relying on it."
)

if st.button(
    "Ask Gemini to Explain My Forecast",
    key="explain_cash_flow_forecast",
):
    forecast_question = f"""
Explain this simple cash-flow scenario in clear, practical language.

Selected transaction date span: {forecast_days} day(s)
Recorded income in selected range: ₹{forecast_income_total:,.2f}
Recorded expenses in selected range: ₹{forecast_expense_total:,.2f}
Estimated monthly income (scaled to 30 days): ₹{forecast_monthly_income:,.2f}
Estimated monthly expenses (scaled to 30 days): ₹{forecast_monthly_expenses:,.2f}
User-entered opening balance: ₹{forecast_opening_balance:,.2f}
User-entered extra monthly net adjustment: ₹{forecast_adjustment:,.2f}
Estimated monthly net cash flow: ₹{forecast_monthly_net:,.2f}
Forecast table: {forecast_df.to_dict(orient="records")}

Explain what the scenario suggests, mention the biggest limitation of scaling this selected
date range to a month, and offer at most three sensible actions. Do not state the projection
as certain, do not assume the data range represents a typical month, and do not recommend
risky investments or borrowing.
"""
    with st.spinner("Gemini is reviewing your forecast..."):
        try:
            forecast_explanation = answer_financial_question(filtered, forecast_question)
            st.session_state["cash_forecast_explanation"] = forecast_explanation
        except Exception as exc:
            st.error("Gemini couldn't explain the forecast right now. Please try again.")
            st.caption(f"Error type: {type(exc).__name__}")

if st.session_state.get("cash_forecast_explanation"):
    st.markdown("### Gemini's explanation")
    st.markdown(st.session_state["cash_forecast_explanation"])


# --------------------------------------------------
# AI FINANCIAL ACTION PLANNER
# --------------------------------------------------

st.divider()
st.markdown('## AI Financial Action Planner')
st.write(
    "Turn your transaction insights into a practical action plan. "
    "NIRNAYA will suggest small, prioritised steps based on the selected transactions "
    "and the goals you enter. It will not move money or make payments."
)

planner_col1, planner_col2 = st.columns(2)
with planner_col1:
    planner_goal = st.selectbox(
        "What would you like to focus on?",
        [
            "Control my spending",
            "Build an emergency fund",
            "Save for a specific goal",
            "Improve my monthly budget",
            "Understand my financial habits",
        ],
        key="action_planner_goal",
    )
with planner_col2:
    planner_timeframe = st.selectbox(
        "Plan timeframe",
        ["Next 7 days", "Next 30 days", "Next 3 months"],
        key="action_planner_timeframe",
    )

planner_context = st.text_area(
    "Anything else NIRNAYA should consider? (optional)",
    placeholder="For example: I want to save ₹5,000, or my income changes each month.",
    key="action_planner_context",
    height=90,
)

if st.button("Create My Action Plan", type="primary", key="create_financial_action_plan"):
    planner_income = float(
        filtered.loc[filtered["type"] == "Income", "amount"].sum()
    )
    planner_expenses = float(
        _consumption_expense_view(filtered)["amount"].sum()
    )
    planner_net = planner_income - planner_expenses
    planner_categories = spending_by_category(analysis_filtered)

    planner_question = f"""
Create a practical personal-finance action plan for the user, based on the supplied
transaction data and context. The user's chosen focus is: {planner_goal}.
The requested timeframe is: {planner_timeframe}.
Additional context supplied by the user: {planner_context or "None supplied"}.

Selected transaction range:
- Recorded income: ₹{planner_income:,.2f}
- Recorded expenses: ₹{planner_expenses:,.2f}
- Difference between recorded income and expenses: ₹{planner_net:,.2f}
- Spending by category: {planner_categories.to_dict() if hasattr(planner_categories, "to_dict") else planner_categories}

Requirements:
1. Start with a short title and one-sentence summary.
2. Give 3 to 5 prioritised actions, ordered by impact and ease.
3. For each action, include what to do, when to do it, and a simple way to measure completion.
4. Make suggestions realistic and specific to the available data.
5. Do not assume this selected date range is a typical month.
6. Do not invent bills, debts, dependants, or financial details not provided.
7. Do not recommend risky investments, loans, or specific financial products.
8. Never claim you have completed an action or moved money. The user must decide and act.
9. End with one small action the user can take today.
Keep the response supportive, clear, and concise.
"""
    with st.spinner("NIRNAYA is building your personalised action plan..."):
        try:
            planner_result = answer_financial_question(filtered, planner_question)
            st.session_state["financial_action_plan"] = planner_result
            st.session_state["financial_action_plan_goal"] = planner_goal
            st.session_state["financial_action_plan_timeframe"] = planner_timeframe
        except Exception as exc:
            st.error(
                "NIRNAYA couldn't generate the plan right now. Check your Gemini "
                "configuration and try again."
            )
            st.caption(f"Error type: {type(exc).__name__}")

if st.session_state.get("financial_action_plan"):
    st.markdown("### Your action plan")
    st.caption(
        f"Focus: {st.session_state.get('financial_action_plan_goal', 'Personal finance')} Â· "
        f"Timeframe: {st.session_state.get('financial_action_plan_timeframe', 'Selected timeframe')}"
    )
    st.markdown(st.session_state["financial_action_plan"])
    st.caption(
        "Use this plan as general educational guidance. Review each suggestion and "
        "adjust it to your real bills, priorities, and circumstances before acting."
    )


# --------------------------------------------------
# AGENTIC AI FINANCIAL COPILOT
# --------------------------------------------------

st.divider()
st.markdown('<span id="nirnaya-copilot"></span>', unsafe_allow_html=True)
st.markdown('## NIRNAYA AI Financial Copilot')
st.write(
    "Ask a financial question in your own words. NIRNAYA selects relevant "
    "analysis tools, checks the selected transaction data, and builds a "
    "personalised response. It provides suggestions only; it never moves money."
)

with st.expander("How the Copilot works", expanded=False):
    st.markdown(
        """
        1. **Understand intent:** identify whether the question is about cash flow,
           spending categories, unusual expenses, savings, or general planning.
        2. **Select tools:** run the relevant calculations on the selected transactions.
        3. **Ground the answer:** provide the results to NIRNAYA's response function.
        4. **Recommend next steps:** explain practical options without taking actions
           on the user's behalf.
        """
    )

copilot_examples = [
    "Can I improve my savings based on my current spending?",
    "Which spending category should I review first?",
    "Are there any unusual transactions I should check?",
    "Summarise my financial position and suggest my next steps.",
    "How can I prepare for a large purchase?",
]
copilot_question = st.text_input(
    "What would you like NIRNAYA to help you decide?",
    placeholder="For example: Can I afford a ₹20,000 purchase?",
    key="agentic_copilot_question",
)
st.caption("Example questions: " + " · ".join(copilot_examples[:3]))
st.caption("After you select Ask NIRNAYA Copilot, the answer appears immediately below the button.")



def _scheme_recommendation_answer(question_text, transactions):
    """Build a fast, evidence-aware scheme answer from selected transaction data."""
    support = st.session_state.get("nirnaya_scheme_focus", "Help me choose")
    cashflow = None
    if transactions is not None and not transactions.empty:
        try:
            cashflow = calculate_summary(_financial_analysis_view(transactions))
        except (KeyError, TypeError, ValueError):
            pass
    return build_scheme_recommendation(
        question_text,
        support_area=support,
        cashflow=cashflow,
    )


def _quick_local_finance_answer(question_text, transactions):
    """
    Fast intent router for common finance questions.
    Uses local Python calculations first; no Gemini call for routine tasks.
    """
    q = str(question_text or "").strip().lower()
    if transactions is None or transactions.empty:
        if is_purchase_goal_question(question_text):
            return build_purchase_goal_plan(question_text)
        return "No transactions are available. Upload a file or select demo data first."

    df = transactions.copy()
    if "amount" not in df.columns or "type" not in df.columns:
        if is_purchase_goal_question(question_text):
            return build_purchase_goal_plan(question_text)
        return "The selected transaction data is missing the amount or type column."

    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0).abs()
    types = df["type"].astype(str).str.strip().str.lower()
    income_mask = types.isin(["income", "credit", "deposit", "salary"])
    expense_mask = types.isin(["expense", "debit", "withdrawal", "payment", "dr"])
    income = float(df.loc[income_mask, "amount"].sum())
    raw_expense_df = df.loc[expense_mask].copy()
    transfer_mask = _savings_transfer_mask(raw_expense_df)
    transfer_df = raw_expense_df.loc[transfer_mask].copy()
    expense_df = raw_expense_df.loc[~transfer_mask].copy()
    expenses = float(expense_df["amount"].sum())
    savings_transfers = float(transfer_df["amount"].sum())
    net = income - expenses

    categories = pd.Series(dtype=float)
    if "category" in expense_df.columns and not expense_df.empty:
        categories = (
            expense_df.assign(category=expense_df["category"].fillna("Other").astype(str))
            .groupby("category")["amount"].sum()
            .sort_values(ascending=False)
        )

    if is_purchase_goal_question(question_text):
        history_days = None
        monthly_cashflow_remainder = None
        if "date" in df.columns:
            parsed_dates = pd.to_datetime(df["date"], errors="coerce").dropna()
            if not parsed_dates.empty:
                history_days = max(
                    1,
                    (parsed_dates.max() - parsed_dates.min()).days + 1,
                )
                if history_days >= 25:
                    monthly_cashflow_remainder = net * (30.4375 / history_days)
        return build_purchase_goal_plan(
            question_text,
            monthly_cashflow_remainder=monthly_cashflow_remainder,
            history_days=history_days,
        )

    # Explicit expense-vs-transfer breakdown.
    split_terms = (
        "actual spending versus savings", "actual spending vs savings",
        "actual spending versus savings transfers", "actual spending vs savings transfers",
        "expenses are actual spending", "expenses actual spending",
        "savings transfers", "consumption versus transfers",
        "consumption vs transfers", "how much of my expenses",
    )
    if any(term in q for term in split_terms):
        total_outflow = float(raw_expense_df["amount"].sum())
        lines = [
            "### Actual spending versus savings transfers",
            f"- **Consumption spending:** ₹{expenses:,.2f}",
            f"- **Identified savings/internal transfers:** ₹{savings_transfers:,.2f}",
            f"- **Total recorded outflows:** ₹{total_outflow:,.2f}",
        ]
        if total_outflow > 0:
            lines.append(f"- Consumption share: {expenses / total_outflow * 100:.1f}%")
            lines.append(f"- Transfer share: {savings_transfers / total_outflow * 100:.1f}%")
        lines.append(
            "\\nTransfers are identified from category and description labels. "
            "Unlabelled transfers may remain classified as spending; review ambiguous rows."
        )
        return "\n".join(lines)

    # Recurring-expense requests must return the detector's results, not a generic summary.
    recurring_terms = (
        "recurring", "repeat payment", "repeated payment", "subscription",
        "subscriptions", "regular payment", "regular expenses",
        "monthly payment", "emi", "standing order",
    )
    if any(term in q for term in recurring_terms):
        recurring = detect_recurring_expenses(expense_df)
        if recurring.empty:
            return (
                "### Recurring expense detection\n"
                "No likely recurring consumption payments were detected in the selected data. "
                "The detector needs repeated descriptions, plausible payment intervals and reasonably "
                "stable amounts. This dataset covers only 26 days, so monthly or quarterly bills may "
                "not appear more than once. This does not prove that no recurring expenses exist."
            )
        result_lines = ["### Likely recurring expenses"]
        for _, row in recurring.head(10).iterrows():
            result_lines.append(
                f"- **{row['Expense']}** — {row['Frequency'].lower()}, "
                f"{int(row['Occurrences'])} occurrences, average payment "
                f"₹{row['Average payment']:,.2f}, estimated monthly cost "
                f"₹{row['Estimated monthly cost']:,.2f}, evidence: {row['Detection strength'].lower()}."
            )
        result_lines.append("These are pattern-based matches; verify each payment against your bank records.")
        return "\n".join(result_lines)

    # Intent 0: month-over-month expense comparison. The latest two months
    # present in the selected data are compared; they are not assumed to be
    # the current calendar month.
    month_compare_terms = (
        "why did my expenses increase", "why have my expenses increased",
        "compare this month", "compare monthly expenses", "month on month",
        "month-on-month", "month over month", "month-over-month",
        "expenses increased", "spending increased", "expense trend",
        "compare last month", "compared to last month",
    )
    if any(term in q for term in month_compare_terms):
        if "date" not in expense_df.columns:
            return "I can compare expenses month by month, but the selected transactions do not contain usable dates."
        dated_expenses = expense_df.copy()
        dated_expenses["date"] = pd.to_datetime(dated_expenses["date"], errors="coerce")
        dated_expenses = dated_expenses[dated_expenses["date"].notna()].copy()
        if dated_expenses.empty:
            return "I can compare expenses month by month, but no valid transaction dates were found."
        dated_expenses["_month"] = dated_expenses["date"].dt.to_period("M")
        monthly_totals = dated_expenses.groupby("_month")["amount"].sum().sort_index()
        latest_data_date = dated_expenses["date"].max()
        complete_months = [
            period for period in monthly_totals.index
            if period.end_time.date() <= latest_data_date.date()
        ]
        months = list(complete_months)
        if len(months) < 2:
            partial_note = (
                " The latest month is incomplete and has been excluded."
                if len(monthly_totals.index) > len(months) else ""
            )
            return (
                "At least two completed calendar months of dated consumption expenses "
                "are needed for a fair month-to-month comparison." + partial_note
            )
        monthly_totals = monthly_totals.loc[complete_months]
        previous_month, latest_month = months[-2], months[-1]
        previous_total = float(monthly_totals.loc[previous_month])
        latest_total = float(monthly_totals.loc[latest_month])
        difference = latest_total - previous_total
        pct_change = (difference / previous_total * 100) if previous_total > 0 else None
        month_lines = [
            "### Month-to-month expense comparison",
            f"- **{previous_month.strftime('%B %Y')}:** ₹{previous_total:,.2f}",
            f"- **{latest_month.strftime('%B %Y')}:** ₹{latest_total:,.2f}",
            f"- **Change:** {'+' if difference > 0 else ''}₹{difference:,.2f}"
            + (f" ({pct_change:+.1f}%)" if pct_change is not None else " (percentage change unavailable because the earlier total was zero)"),
        ]
        if difference > 0:
            month_lines.append(f"\nExpenses increased in {latest_month.strftime('%B %Y')} compared with {previous_month.strftime('%B %Y')}.")
        elif difference < 0:
            month_lines.append(f"\nExpenses decreased in {latest_month.strftime('%B %Y')} compared with {previous_month.strftime('%B %Y')}.")
        else:
            month_lines.append("\nRecorded expenses were unchanged between these two available months.")

        if "category" in dated_expenses.columns:
            dated_expenses["category"] = dated_expenses["category"].fillna("Other").astype(str)
            by_category = dated_expenses.pivot_table(
                index="category", columns="_month", values="amount", aggfunc="sum", fill_value=0
            )
            for month in (previous_month, latest_month):
                if month not in by_category.columns:
                    by_category[month] = 0.0
            by_category["_change"] = by_category[latest_month] - by_category[previous_month]
            increases = by_category[by_category["_change"] > 0].sort_values("_change", ascending=False)
            decreases = by_category[by_category["_change"] < 0].sort_values("_change")
            month_lines.append("\n**Categories contributing most to the change**")
            if not increases.empty:
                for name, row in increases.head(5).iterrows():
                    month_lines.append(
                        f"- {name}: increased by ₹{float(row['_change']):,.2f} "
                        f"(₹{float(row[previous_month]):,.2f} — ₹{float(row[latest_month]):,.2f})"
                    )
            else:
                month_lines.append("- No category recorded an increase.")
            if not decreases.empty:
                month_lines.append("\nCategories that decreased:")
                for name, row in decreases.head(3).iterrows():
                    month_lines.append(f"- {name}: decreased by ₹{abs(float(row['_change'])):,.2f}")
        month_lines.extend([
            "",
            "This compares the latest two months available in the selected dataset. It describes recorded transactions only and does not establish the reason for a change; check one-off purchases, bill timing and missing transactions.",
        ])
        return "\n".join(month_lines)

    # Intent 0b: calculate a practical spending-reduction scenario.
    reduction_intent = any(term in q for term in (
        "if i reduce", "if we reduce", "reduce my", "reduce spending",
        "reduce expenses", "cut my", "cut down", "save by reducing",
        "saving by reducing", "spend less", "lower my spending",
    ))
    if reduction_intent:
        pct_match = re.search(r"\b(\d{1,2}(?:\.\d+)?)\s*%", q)
        if not pct_match:
            return "What reduction would you like me to calculate? For example, 10%, 15%, or 20%? You can mention a category such as shopping, food, or travel too."
        reduction_pct = float(pct_match.group(1))
        if not 0 < reduction_pct <= 100:
            return "Please provide a reduction percentage greater than 0% and no more than 100%."

        category_name = None
        if not categories.empty:
            # Match full category labels and their meaningful parts.
            # Example: "shopping" should match "Shopping / Want".
            for name in sorted((str(item) for item in categories.index), key=len, reverse=True):
                label_parts = [
                    part.strip().lower()
                    for part in re.split(r"[/|>-]", name)
                    if part.strip()
                ]
                candidates = [name.strip().lower()] + label_parts
                if any(
                    re.search(r"(?<![a-z])" + re.escape(candidate) + r"(?![a-z])", q)
                    for candidate in candidates if candidate
                ):
                    category_name = name
                    break

        if category_name is not None:
            base_amount = float(categories.loc[category_name])
            scope_label = f"{category_name} spending"
        elif any(term in q for term in ("all expenses", "my expenses", "overall spending", "total spending", "total expenses", "expenses by", "spending by")):
            base_amount = expenses
            scope_label = "all recorded expenses"
        else:
            # Do not assume which expense the user is willing or able to reduce.
            suggestions = []
            for name, amount in categories.head(5).items():
                amount = float(amount)
                suggestions.append(
                    f"- {name}: a {reduction_pct:.0f}% reduction would equal ₹{amount * reduction_pct / 100:,.2f} over the selected period"
                )
            return (
                f"I can calculate a {reduction_pct:.0f}% reduction, but I need to know which category you want to adjust. "
                "Here are estimates for your largest recorded categories:\n\n"
                + ("\n".join(suggestions) if suggestions else "No expense categories are available in this dataset.")
                + "\n\nTell me a category name, or say **all expenses** to calculate an overall scenario."
            )

        estimated_saving = base_amount * reduction_pct / 100
        reduction_lines = [
            "### Spending-reduction scenario",
            f"- **Scope:** {scope_label}",
            f"- **Recorded amount:** ₹{base_amount:,.2f}",
            f"- **Proposed reduction:** {reduction_pct:.1f}%",
            f"- **Potential reduction over the selected period:** ₹{estimated_saving:,.2f}",
        ]
        if "date" in expense_df.columns:
            range_dates = pd.to_datetime(expense_df["date"], errors="coerce").dropna()
            if not range_dates.empty:
                period_days = max(1, (range_dates.max() - range_dates.min()).days + 1)
                if period_days >= 25:
                    monthly_saving = estimated_saving * (30.4375 / period_days)
                    reduction_lines.append(f"- **Estimated monthly equivalent:** ₹{monthly_saving:,.2f}/month, based on {period_days} days of records")
                else:
                    reduction_lines.append(f"- The selected expense records span {period_days} days, so a monthly estimate would be unreliable.")
        reduction_lines.extend([
            "",
            "This is a scenario, not a guaranteed saving. It assumes the selected expense can actually be reduced by the stated percentage; protect essential bills and commitments first.",
        ])
        return "\n".join(reduction_lines)

    # Intent 1: anomaly detection. This always runs locally.
    anomaly_terms = (
        "unusual", "anomal", "suspicious", "abnormal", "outlier",
        "fraud", "unexpected transaction", "irregular transaction",
        "isolation forest", "machine learning",
    )
    if any(term in q for term in anomaly_terms):
        expense_count = len(expense_df)
        try:
            rule_results = detect_unusual_expenses(transactions)
        except Exception:
            rule_results = []

        result_lines = [
            "### Unusual transaction check",
            f"- Expense transactions analysed: **{expense_count}**",
        ]
        if rule_results:
            result_lines.append(f"- Rule-based alerts: **{len(rule_results)}**")
            for item in rule_results[:8]:
                result_lines.append(
                    f"- {item.get('description', 'Unknown')} — "
                    f"₹{float(item.get('amount', 0)):,.2f} "
                    f"({item.get('category', 'Other')}, {item.get('date', 'date unavailable')})"
                )
        else:
            result_lines.append("- Rule-based check did not flag any transactions.")

        if expense_count >= 10:
            try:
                ml_results = _cached_ml_anomaly_detection(consumption_transactions, contamination=0.05)
                if ml_results:
                    result_lines.append(f"\n**Isolation Forest flagged {len(ml_results)} potential anomalies:**")
                    for item in ml_results[:8]:
                        result_lines.append(
                            f"- {item.get('description', 'Unknown')} — "
                            f"₹{float(item.get('amount', 0)):,.2f}; "
                            f"{item.get('category', 'Other')}; "
                            f"score {float(item.get('anomaly_score', 0)):.4f}"
                        )
                else:
                    result_lines.append("\nIsolation Forest did not flag any transactions.")
            except Exception:
                result_lines.append("\nIsolation Forest could not run on this data; the rule-based result is shown.")
        else:
            result_lines.append(
                "\nIsolation Forest needs at least 10 expense rows in this implementation. "
                "The rule-based check is still available."
            )
        result_lines.append(
            "\nAn anomaly is not proof of fraud. Please review flagged transactions."
        )
        return "\n".join(result_lines)

    # Intent 2: explain spending pattern with category shares and concentration.
    # This must run before the generic summary route because "spending" is also
    # a summary keyword.
    if any(term in q for term in (
        "explain my spending pattern", "spending pattern",
        "analyse my spending", "analyze my spending",
        "explain my expenses", "spending habits",
    )):
        if expense_df.empty:
            return "There are no expense transactions in the selected data to explain your spending pattern."

        pattern_lines = [
            "### Your spending pattern",
            f"- You recorded **₹{expenses:,.2f}** in expenses across **{len(expense_df)}** expense transactions.",
        ]

        if not categories.empty:
            top_name = str(categories.index[0])
            top_amount = float(categories.iloc[0])
            top_share = (top_amount / expenses * 100) if expenses else 0
            pattern_lines.append(
                f"- **{top_name}** is your largest category at **₹{top_amount:,.2f}** "
                f"({top_share:.1f}% of recorded expenses)."
            )
            pattern_lines.append("\n**Category breakdown**")
            for name, amount in categories.head(7).items():
                share = (float(amount) / expenses * 100) if expenses else 0
                pattern_lines.append(
                    f"- {name}: ₹{float(amount):,.2f} ({share:.1f}%)"
                )

            if top_share >= 50:
                pattern_lines.append(
                    f"\nYour spending is concentrated in {top_name}. Check whether this is a fixed essential cost "
                    "or whether any part can realistically be reduced."
                )
            else:
                pattern_lines.append(
                    "\nYour recorded expenses are spread across multiple categories; compare each category "
                    "with its budget rather than focusing on only one."
                )

            flexible_categories = [
                (str(name), float(amount))
                for name, amount in categories.items()
                if any(term in str(name).lower() for term in (
                    "shopping", "food", "dining", "entertainment",
                    "subscription", "personal", "travel",
                ))
            ]
            if flexible_categories:
                flex_total = sum(amount for _, amount in flexible_categories)
                pattern_lines.append(
                    f"\nCategories commonly worth reviewing (depending on your needs) total "
                    f"₹{flex_total:,.2f}: " +
                    ", ".join(name for name, _ in flexible_categories[:4]) + "."
                )
        else:
            pattern_lines.append(
                "- Category information is unavailable, so the pattern cannot be broken down by category."
            )

        pattern_lines.extend([
            "",
            "**What to do next**",
            "1. Check whether your largest category is essential or flexible.",
            "2. Set a realistic weekly limit for flexible categories.",
            "3. Review the next set of transactions to see whether the pattern continues.",
            "",
            "This analysis describes only the selected transaction range; it may not represent a complete month.",
        ])
        return "\n".join(pattern_lines)

    # Purchase affordability: calculate locally from the selected transactions.
    # This is a decision-support estimate, not a guarantee of disposable cash.
    pending_purchase = st.session_state.get("nirnaya_pending_purchase")
    # Recognise common currency names, symbols, ISO codes and everyday abbreviations.
    currency_aliases = {
        "INR": ("inr", "₹", "rs", "rs.", "rupee", "rupees", "re", "re.", "indian rupee", "indian rupees"),
        "USD": ("usd", "$", "us$", "dollar", "dollars", "us dollar", "us dollars"),
        "EUR": ("eur", "\u20ac", "euro", "euros"),
        "GBP": ("gbp", "\u00a3", "pound", "pounds", "pound sterling"),
        "AED": ("aed", "\u062f.\u0625", "dirham", "dirhams"),
        "CAD": ("cad", "c$", "canadian dollar", "canadian dollars"),
        "AUD": ("aud", "a$", " australian dollar", " australian dollars"),
        "SGD": ("sgd", "s$", "singapore dollar", "singapore dollars"),
        "JPY": ("jpy", "\u00a5", "yen"),
        "CNY": ("cny", "rmb", "\u5143", "yuan", "renminbi"),
        "CHF": ("chf", "swiss franc", "swiss francs"),
        "NZD": ("nzd", "n$", "new zealand dollar", "new zealand dollars"),
        "SAR": ("sar", "\ufdfc", "riyal", "riyals", "riyal saudi"),
        "QAR": ("qar", "qatari riyal", "qatari riyals"),
        "KWD": ("kwd", "kuwaiti dinar", "kuwaiti dinars"),
        "BDT": ("bdt", "taka"),
        "PKR": ("pkr", "pakistani rupee", "pakistani rupees"),
        "LKR": ("lkr", "sri lankan rupee", "sri lankan rupees"),
    }

    def _currency_from_text(text):
        value = str(text or "").strip().lower()
        # Exact short replies are important for resuming a pending question.
        compact = re.sub(r"\s+", " ", value).strip().rstrip(".,")
        for code, aliases in currency_aliases.items():
            if compact in {a.strip().lower().rstrip(".") for a in aliases}:
                return code
        # Match longer aliases first so e.g. "US$" is not mistaken for "$".
        alias_pairs = sorted(
            [(alias.strip(), code) for code, aliases in currency_aliases.items() for alias in aliases],
            key=lambda item: len(item[0]), reverse=True
        )
        for alias, code in alias_pairs:
            if alias in ("₹", "$", "\u20ac", "\u00a3", "\u00a5", "\u5143", "\u062f.\u0625", "\ufdfc", "us$", "c$", "a$", "s$", "n$"):
                pattern = re.escape(alias)
            else:
                pattern = r"(?<![a-z])" + re.escape(alias.lower()) + r"(?![a-z])"
            if re.search(pattern, value, flags=re.I):
                return code
        return None

    pending_currency = _currency_from_text(question_text) if pending_purchase is not None else None

    # Detect natural purchase wording even when the amount appears between
    # the verb and the item, e.g. "I want to buy 50000 phone".
    purchase_verb = bool(re.search(
        r"\b(?:buy|purchase|get|plan to buy|want to buy)\b", q
    ))
    purchase_item = bool(re.search(
        r"\b(?:phone|mobile|smartphone|laptop|computer|tablet|"
        r"bike|bicycle|car|vehicle|camera|watch|appliance|"
        r"tv|television|fridge|refrigerator|product|item)\b", q
    ))
    purchase_intent = (
        any(term in q for term in (
            "can i afford", "can we afford", "should i buy", "afford a",
            "afford this", "purchase", "buy a", "buy this", "buy it",
            "invest for", "save for", "saving for", "plan for a",
            "new phone", "phone worth", "want to buy",
        ))
        or (purchase_verb and purchase_item)
        or (pending_purchase is not None and pending_currency is not None)
    )
    if purchase_intent:
        # Amounts can be written as Rs. 50,000 / 50000 rs / 50k INR / USD 500.
        amount_pattern = r"(?<![A-Za-z])([0-9][0-9,]*(?:\.[0-9]+)?)(?:\s*[kK])?"
        purchase_amount = None
        selected_currency = _currency_from_text(question_text)
        pending_original_question = ""

        if pending_purchase is not None and pending_currency is not None:
            purchase_amount = float(pending_purchase["amount"])
            selected_currency = pending_currency
            pending_original_question = str(pending_purchase.get("question", ""))
            st.session_state.pop("nirnaya_pending_purchase", None)

        if purchase_amount is None:
            # Currency may appear before or after the amount, with or without punctuation/spaces.
            amount_matches = re.findall(amount_pattern, str(question_text))
            for raw in amount_matches:
                try:
                    candidate = float(raw.replace(",", ""))
                    if re.search(r"\d\s*[kK]\b", str(question_text)):
                        candidate *= 1000
                    if candidate >= 100:
                        purchase_amount = candidate
                        break
                except ValueError:
                    continue

        if purchase_amount is not None and selected_currency is None:
            st.session_state["nirnaya_pending_purchase"] = {
                "amount": float(purchase_amount),
                "question": str(question_text),
            }
            return (
                f"You mentioned **{purchase_amount:,.0f}** for your purchase goal, but the currency isn't clear. "
                "**Please specify the currency** (for example, **INR / Rs / rupees (₹), USD / US$ / dollars (`$`), EUR / euros (\u20ac), GBP / pounds (\u00a3), AED, CAD, AUD, SGD, or JPY**). "
                "You can simply reply **Rs** or **INR**. I'll then continue with the affordability check and savings plan."
            )

        if selected_currency is not None and selected_currency != "INR":
            st.session_state.pop("nirnaya_pending_purchase", None)
            return (
                f"Your transaction data is currently analysed in **INR**, but your purchase target is in **{selected_currency}**. "
                "Please provide the target converted into INR (₹), or the exchange rate you want me to use, "
                "so I don't compare different currencies incorrectly."
            )

        if purchase_amount is None:
            return (
                "Please include the purchase price in your question. "
                "For example: **Can I afford a ₹20,000 laptop?**"
            )

        recorded_difference = income - expenses
        remaining_after_purchase = recorded_difference - purchase_amount
        share_of_difference = (
            purchase_amount / recorded_difference * 100
            if recorded_difference > 0 else None
        )

        # Use the same 20% planning assumption shown in the budget planner.
        # This is a planning reserve, not a guarantee of disposable cash.
        savings_target_pct = 20.0
        savings_target_amount = income * savings_target_pct / 100
        savings_cushion_after_purchase = remaining_after_purchase - savings_target_amount
        wants_savings_protected = any(term in q for term in (
            "without affecting my savings", "without affecting savings",
            "protect my savings", "keep my savings", "while saving",
            "without reducing my savings", "without impacting savings",
        ))

        if recorded_difference <= 0 or purchase_amount > recorded_difference:
            verdict = "Not advisable based on the selected transaction data"
            reason = (
                "The purchase is greater than the recorded difference between income and expenses. "
                "Avoid relying on credit or essential funds without reviewing your commitments."
            )
        elif wants_savings_protected and remaining_after_purchase < savings_target_amount:
            verdict = "Would put the planned savings target at risk"
            reason = (
                f"After this purchase, the recorded difference would be below the "
                f"{savings_target_pct:.0f}% savings target of ₹{savings_target_amount:,.2f}. "
                "Consider delaying the purchase, choosing a lower-cost option, or revising the goal deliberately."
            )
        elif share_of_difference is not None and share_of_difference > 50:
            verdict = "Affordable only with caution"
            reason = (
                "The purchase would use more than half of the recorded income-expense difference. "
                "Check upcoming bills, emergency savings and your savings goal before deciding."
            )
        else:
            verdict = "Appears affordable based on recorded data"
            reason = (
                "The purchase is below the recorded income-expense difference. "
                "Still confirm that all essential bills, debts and upcoming commitments are included."
            )

        answer_lines = [
            "### Purchase affordability check",
            f"- **Purchase price:** ₹{purchase_amount:,.2f}",
            f"- **Recorded income:** ₹{income:,.2f}",
            f"- **Recorded expenses:** ₹{expenses:,.2f}",
            f"- **Recorded difference before purchase:** ₹{recorded_difference:,.2f}",
            f"- **Estimated difference after purchase:** ₹{remaining_after_purchase:,.2f}",
        ]
        if wants_savings_protected:
            answer_lines.extend([
                f"- **Planning savings target ({savings_target_pct:.0f}% of recorded income):** ₹{savings_target_amount:,.2f}",
                f"- **Amount above/below that target after purchase:** ₹{savings_cushion_after_purchase:,.2f}",
            ])
        if share_of_difference is not None:
            answer_lines.append(
                f"- **Purchase as a share of the recorded difference:** {share_of_difference:.1f}%"
            )
        answer_lines.extend([
            "",
            f"**Assessment: {verdict}.**",
            reason,
            "",
            "**Before buying, check:**",
            "1. Whether the selected transactions cover a complete and representative period.",
            "2. Upcoming bills, loan payments and essential commitments not present in the data.",
            "3. Whether the purchase would interfere with your savings target or emergency fund.",
            "",
            "This is an estimate from recorded transactions, not confirmation that the full difference is available cash.",
        ])
        effective_purchase_question = (pending_original_question + " " + str(question_text)).lower()
        wants_purchase_plan = any(term in effective_purchase_question for term in (
            "invest for", "save for", "saving for", "how can i",
            "is it possible", "monthly", "in how many months",
        ))
        if wants_purchase_plan:
            period_days = None
            if "date" in df.columns:
                parsed_dates = pd.to_datetime(df["date"], errors="coerce").dropna()
                if not parsed_dates.empty:
                    period_days = max(1, (parsed_dates.max() - parsed_dates.min()).days + 1)

            monthly_capacity = None
            if period_days is not None and period_days >= 25:
                monthly_capacity = max(0.0, recorded_difference) * (30.4375 / period_days)

            answer_lines.extend([
                "",
                "### Plan to buy this phone",
                "Treat this as a short-term savings goal rather than investing the entire amount at once. "
                "For a fixed purchase within about a year, prioritise capital preservation and easy access over volatile investments.",
                "",
                "**Monthly saving options:**",
            ])
            for months in (3, 6, 9, 12):
                monthly_needed = purchase_amount / months
                answer_lines.append(
                    f"- **{months} months:** approximately ₹{monthly_needed:,.0f}/month "
                    f"(₹{monthly_needed / 4.33:,.0f}/week)."
                )

            if monthly_capacity is not None:
                six_month_target = purchase_amount / 6
                answer_lines.extend([
                    "",
                    f"Based on {period_days} days of selected records, estimated monthly income minus expenses "
                    f"is approximately **₹{monthly_capacity:,.0f}**.",
                ])
                if monthly_capacity >= six_month_target:
                    answer_lines.append(
                        f"A 6-month plan (₹{six_month_target:,.0f}/month) appears possible from this recorded trend, "
                        "provided bills, debt payments and emergency savings are covered first."
                    )
                else:
                    answer_lines.append(
                        f"A 6-month plan needs about ₹{six_month_target:,.0f}/month, above the estimated monthly "
                        "difference. Consider the 9- or 12-month option, a lower-cost phone, or reviewing flexible spending."
                    )
            else:
                answer_lines.append(
                    "The selected transaction dates cover fewer than 25 days or are unavailable, so monthly saving capacity "
                    "cannot be reliably estimated from this dataset."
                )

            answer_lines.extend([
                "",
                "**Practical steps:**",
                "1. Create a separate 'Phone Fund' goal for the full cost, including accessories and warranty.",
                "2. Choose a monthly contribution after reserving essential bills, debt payments and an emergency buffer.",
                "3. Keep near-term phone money in a low-risk, accessible savings option; avoid volatile investments for a fixed short-term purchase.",
                "4. Review progress monthly and adjust the purchase date rather than using high-interest debt.",
                "",
                "This is a savings plan, not a recommendation for a specific investment product. The recorded difference is not automatically disposable cash.",
            ])

        return "\n".join(answer_lines)

    # Smart financial goal planning: parse a target amount and a duration.
    goal_intent = any(term in q for term in (
        "want to save", "i want to save", "save ₹", "save rs",
        "savings goal", "financial goal", "reach my goal",
        "goal in", "save in", "monthly to save", "per month to save",
    ))
    if goal_intent:
        amount_patterns = re.findall(
            r"(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d+)?)|([\d,]+(?:\.\d+)?)\s*(?:₹|rs\.?|inr)",
            str(question_text), flags=re.I
        )
        goal_amount = None
        for match in amount_patterns:
            raw = next((part for part in match if part), "")
            try:
                value = float(raw.replace(",", ""))
                if value > 0:
                    goal_amount = value
                    break
            except ValueError:
                pass

        duration_match = re.search(
            r"(\d+)\s*(?:months?|mos?)\b", q, flags=re.I
        )
        if goal_amount is not None and duration_match:
            months = int(duration_match.group(1))
            if months <= 0 or months > 600:
                return "Please enter a goal duration between 1 and 600 months."

            monthly_required = goal_amount / months
            period_days = None
            if "date" in df.columns:
                parsed_dates = pd.to_datetime(df["date"], errors="coerce").dropna()
                if not parsed_dates.empty:
                    period_days = max(1, (parsed_dates.max() - parsed_dates.min()).days + 1)

            goal_lines = [
                "### Smart financial goal plan",
                f"- **Savings goal:** ₹{goal_amount:,.2f}",
                f"- **Time available:** {months} months",
                f"- **Required savings per month:** ₹{monthly_required:,.2f}",
                f"- **Required savings per week (approx.):** ₹{monthly_required / 4.33:,.2f}",
                "",
                "### What your selected transactions show",
                f"- Recorded income: **₹{income:,.2f}**",
                f"- Recorded expenses: **₹{expenses:,.2f}**",
                f"- Recorded difference: **₹{net:,.2f}**",
            ]

            if period_days is not None and period_days >= 25:
                monthly_capacity = net * (30.4375 / period_days)
                goal_lines.append(
                    f"- Estimated monthly difference based on {period_days} days of records: "
                    f"**₹{monthly_capacity:,.2f}**"
                )
                if monthly_capacity >= monthly_required:
                    goal_lines.append(
                        "\n**Initial assessment: The goal appears achievable from the recorded trend.** "
                        "This assumes the selected period is representative and all important transactions are included."
                    )
                    surplus = monthly_capacity - monthly_required
                    goal_lines.append(
                        f"- Estimated monthly buffer after goal savings: **₹{surplus:,.2f}**"
                    )
                else:
                    gap = monthly_required - monthly_capacity
                    goal_lines.append(
                        "\n**Initial assessment: The goal may need spending changes or a longer timeline.**"
                    )
                    goal_lines.append(
                        f"- Monthly gap to close: **₹{gap:,.2f}**"
                    )
            else:
                goal_lines.extend([
                    "",
                    "**Achievability: Not enough transaction history to estimate a reliable monthly savings capacity.**",
                    "The selected records cover fewer than 25 days (or usable dates are unavailable). "
                    "The required monthly savings figure above is still valid, but compare it with a complete month's income and expenses before deciding whether the goal is achievable."
                ])

            if not categories.empty:
                goal_lines.extend(["", "**Categories to review**"])
                review_terms = (
                    "shopping", "food", "dining", "entertainment",
                    "travel", "subscription", "personal",
                )
                review_categories = [
                    (str(name), float(value))
                    for name, value in categories.items()
                    if any(term in str(name).lower() for term in review_terms)
                ]
                if review_categories:
                    for name, value in review_categories[:4]:
                        goal_lines.append(
                            f"- {name}: ₹{value:,.2f} in the selected period; review whether a realistic reduction is possible."
                        )
                else:
                    for name, value in categories.head(3).items():
                        goal_lines.append(
                            f"- Review {name} (₹{float(value):,.2f}) and check whether any part is flexible."
                        )

            goal_lines.extend([
                "",
                "**Suggested execution plan**",
                f"1. Set an automatic monthly transfer target of ₹{monthly_required:,.2f} after essential bills are covered.",
                "2. Divide the monthly target into weekly checkpoints and track actual progress.",
                "3. Review flexible spending categories before reducing essential expenses.",
                "",
                "This is a planning estimate, not a guarantee. It does not account for unrecorded bills, debt, emergencies, or changes in income."
            ])
            return "\n".join(goal_lines)

        if goal_amount is None:
            return (
                "Please include your target amount and timeline. "
                "For example: **I want to save ₹1,00,000 in the next 8 months.**"
            )
        return (
            "I found your savings target, but I need the duration in months. "
            "For example: **How can I save ₹1,00,000 in 8 months?**"
        )

    # Explicit category reduction calculator (e.g. "reduce shopping by 10%").
    reduction_match = re.search(r"\b(?:reduce|cut|decrease)\s+(.+?)\s+by\s+(\d+(?:\.\d+)?)\s*%", q)
    if reduction_match:
        requested_category = reduction_match.group(1).strip(" .?!")
        reduction_pct = float(reduction_match.group(2))
        if not 0 < reduction_pct <= 100:
            return "Please choose a reduction percentage greater than 0% and no more than 100%."
        if categories.empty:
            return "No category-level expense data is available for this calculation."
        category_names = [str(name) for name in categories.index]
        matching = [
            name for name in category_names
            if requested_category in name.lower()
            or name.lower() in requested_category
        ]
        if not matching:
            return (
                f"I couldn't match **{requested_category}** to a recorded category. "
                "Available categories: " + ", ".join(category_names[:10])
            )
        chosen = matching[0]
        current_amount = float(categories[chosen])
        reduction_amount = current_amount * reduction_pct / 100
        target_amount = current_amount - reduction_amount
        return (
            f"### {reduction_pct:g}% reduction scenario for {chosen}\n"
            f"- Recorded spending: **₹{current_amount:,.2f}**\n"
            f"- Potential amount freed over the selected period: **₹{reduction_amount:,.2f}**\n"
            f"- Illustrative spending target: **₹{target_amount:,.2f}**\n\n"
            "This is a mathematical scenario based on the selected transaction period, "
            "not a guaranteed future saving."
        )

    # Intent 3: income, expenses, balance and summary.
    summary_terms = (
        "income", "expense", "expenses", "spent", "spending", "balance",
        "financial summary", "summary", "cash flow", "how much",
        "total", "money left", "net savings",
    )
    if any(term in q for term in summary_terms) and not any(
        term in q for term in ("advice", "improve", "reduce", "budget", "plan", "save")
    ):
        if any(term in q for term in ("highest", "top", "most", "largest", "category", "categories", "where")):
            if categories.empty:
                category_text = "No expense categories are available in the selected data."
            else:
                category_text = "\n".join(
                    f"- **{name}:** ₹{amount:,.2f}"
                    for name, amount in categories.head(5).items()
                )
            return (
                f"### Your spending summary\n"
                f"- Recorded income: **₹{income:,.2f}**\n"
                f"- Recorded expenses: **₹{expenses:,.2f}**\n"
                f"- Income minus expenses: **₹{net:,.2f}**\n\n"
                f"### Highest spending categories\n{category_text}"
            )
        return (
            "### Your financial summary\n"
            f"- **Recorded income:** ₹{income:,.2f}\n"
            f"- **Recorded expenses:** ₹{expenses:,.2f}\n"
            f"- **Income minus expenses:** ₹{net:,.2f}\n\n"
            "These figures reflect the currently selected transactions, not necessarily a full month."
        )

    # Intent 3: savings advice, savings goals, budget plan and action plan.
    plan_terms = (
        "save", "saving", "savings", "budget", "plan", "action",
        "improve", "reduce", "cut", "control my spending",
        "manage my money", "financial goal",
    )
    if any(term in q for term in plan_terms):
        target = None
        target_matches = re.findall(
            r"(?:₹|rs\.?|inr)?\s*([\d,]+(?:\.\d+)?)",
            str(question_text),
            flags=re.I,
        )
        for raw in target_matches:
            try:
                value = float(raw.replace(",", ""))
                if value >= 100:
                    target = value
                    break
            except ValueError:
                pass

        lines = [
            "### Your financial action plan",
            f"- Recorded income: **₹{income:,.2f}**",
            f"- Recorded expenses: **₹{expenses:,.2f}**",
            f"- Recorded difference: **₹{net:,.2f}**",
        ]
        if target is not None:
            gap = max(0.0, target - max(0.0, net))
            lines.append(f"- Your stated savings goal: **₹{target:,.2f}**")
            if gap == 0:
                lines.append("Your recorded difference is at or above this target, before unrecorded commitments.")
            else:
                lines.append(f"- Additional improvement needed against the recorded difference: **₹{gap:,.2f}**.")

        if not categories.empty:
            lines.append("\n**Your largest expense categories**")
            for name, amount in categories.head(5).items():
                lines.append(f"- {name}: ₹{amount:,.2f}")

            flexible_terms = ("shopping", "food", "dining", "entertainment", "travel", "subscription", "personal")
            flexible = [
                (str(name), float(amount))
                for name, amount in categories.items()
                if any(term in str(name).lower() for term in flexible_terms)
            ]
            if flexible:
                lines.append("\n**Categories to review first**")
                for name, amount in flexible[:3]:
                    lines.append(
                        f"- Review {name}: recent spending was ₹{amount:,.2f}. "
                        "Set a realistic limit after checking upcoming commitments."
                    )
        else:
            lines.append("\nNo category breakdown is available, so review the transaction descriptions first.")

        lines.extend([
            "",
            "**Three practical steps**",
            "1. Review the largest categories and separate essential from optional expenses.",
            "2. Set weekly category limits and compare them with actual transactions.",
            "3. Keep money for bills and emergencies before deciding how much is safe to save.",
            "",
            "**One action today:** Review the latest transactions and note any upcoming bills not included in this data.",
            "",
            "The selected transaction period may not represent a complete month. The recorded difference is not automatically disposable cash.",
        ])
        return "\n".join(lines)

    # Reserve Gemini for explanation-heavy questions not covered by a local
    # deterministic explanation above.
    reasoning_terms = ("explain", "why", "compare", "difference between", "what does", "interpret")
    if any(term in q for term in reasoning_terms):
        return None

    # Leave unsupported or unrelated questions to the existing Gemini route.
    # The callers provide verified local transaction context for grounding.
    return None


def _copilot_build_tool_context(question_text, transactions):
    """Route a question to relevant existing analysis functions and return grounded context."""
    q = question_text.lower()
    financial_transactions = _financial_analysis_view(transactions)
    consumption_transactions = _consumption_expense_view(transactions)
    summary_data = calculate_summary(financial_transactions)
    tool_results = []

    if any(word in q for word in [
        "income", "expense", "expenses", "spending", "spent", "cash flow",
        "financial position", "summarise", "summary", "afford", "purchase",
        "buy", "save", "savings", "budget", "plan", "recommend", "advice",
        "next steps", "improve",
    ]):
        tool_results.append(
            "Financial summary tool: "
            f"recorded income ₹{summary_data['income']:,.2f}; "
            f"recorded expenses ₹{summary_data['expenses']:,.2f}; "
            f"net savings ₹{summary_data['savings']:,.2f}; "
            f"savings rate {summary_data['savings_rate']:.1f}%."
        )

    if any(word in q for word in [
        "category", "categories", "where", "largest", "highest", "review",
        "spending", "spent", "expense", "expenses", "budget", "reduce",
        "limit", "overspend", "over budget",
    ]):
        category_data = spending_by_category(consumption_transactions)
        if category_data:
            category_text = "; ".join(
                f"{name}: ₹{amount:,.2f}"
                for name, amount in list(category_data.items())[:8]
            )
        else:
            category_text = "No expense categories found in this date range."
        tool_results.append("Spending-by-category tool: " + category_text)

    if any(word in q for word in [
        "unusual", "suspicious", "abnormal", "anomaly", "fraud",
        "unexpected transaction",
    ]):
        # Run the traditional threshold rule.
        unusual_data = detect_unusual_expenses(consumption_transactions)
        if unusual_data:
            unusual_text = "; ".join(
                f"{item.get('description', 'Unknown')} "
                f"({item.get('category', 'Uncategorised')}), "
                f"₹{float(item.get('amount', 0)):,.2f}, "
                f"{item.get('date', 'date unavailable')}"
                for item in unusual_data[:8]
            )
        else:
            unusual_text = (
                "No transactions were flagged by the 2.5-times-median rule. "
                "This does not prove every transaction is normal."
            )
        tool_results.append("Rule-based unusual-expense tool: " + unusual_text)

        # Also run the Isolation Forest model when enough expenses are available.
        try:
            ml_unusual_data = _cached_ml_anomaly_detection(
                consumption_transactions, contamination=0.05
            )
            expense_count = int(
                (consumption_transactions["type"] == "Expense").sum()
            )
            if expense_count < 10:
                ml_text = (
                    f"Isolation Forest was not run: only {expense_count} "
                    "expense transaction(s) are available; at least 10 are required."
                )
            elif ml_unusual_data:
                ml_text = "; ".join(
                    f"{item.get('description', 'Unknown')} "
                    f"({item.get('category', 'Uncategorised')}), "
                    f"₹{float(item.get('amount', 0)):,.2f}, "
                    f"score {float(item.get('anomaly_score', 0)):.4f}"
                    for item in ml_unusual_data[:8]
                )
            else:
                ml_text = (
                    "Isolation Forest did not flag transactions in this date range."
                )
            tool_results.append("Isolation Forest ML tool: " + ml_text)
        except Exception as ml_error:
            tool_results.append(
                "Isolation Forest ML tool could not run: "
                + str(ml_error)[:250]
            )

    if not tool_results:
        tool_results.append(
            "General financial summary tool: "
            f"recorded income ₹{summary_data['income']:,.2f}; "
            f"recorded expenses ₹{summary_data['expenses']:,.2f}; "
            f"net savings ₹{summary_data['savings']:,.2f}; "
            f"savings rate {summary_data['savings_rate']:.1f}%."
        )

    return summary_data, tool_results


def _agentic_orchestrate_finance_query(question_text, transactions):
    """Select and execute the local finance tools relevant to a user question."""
    q = str(question_text or "").lower()
    selected_tools = []
    outputs = []

    # Lightweight, explainable intent planner: choose only tools relevant
    # to the user's wording, then expose the selected plan in the tool trace.
    intent_plan = []
    if any(term in q for term in ("financial health", "overall financial", "complete analysis", "comprehensive", "full financial")):
        intent_plan = ["summary", "categories", "recurring payments", "unusual transactions"]
    else:
        if any(term in q for term in ("income", "expense", "spending", "cash flow", "savings", "save", "budget", "afford", "purchase", "buy", "goal", "actual spending", "transfers")):
            intent_plan.append("financial summary")
        if any(term in q for term in ("category", "categories", "where", "largest", "highest", "reduce", "cut", "breakdown", "budget", "expenses")):
            intent_plan.append("category analysis")
        if any(term in q for term in ("recurring", "subscription", "subscriptions", "regular payment", "monthly payment", "emi", "bill")):
            intent_plan.append("recurring payment detection")
        if any(term in q for term in ("unusual", "suspicious", "anomaly", "anomalies", "fraud", "unexpected", "abnormal", "outlier")):
            intent_plan.append("unusual transaction detection")
        if any(term in q for term in ("month on month", "month-over-month", "monthly trend", "trend", "increased", "increase", "decreased", "decrease", "compared to last month", "this month", "last month")):
            intent_plan.append("monthly trend comparison")

    if transactions is None or transactions.empty:
        return ["Data validation"], ["No transactions are available in the selected data source."]

    def add_tool(name, result):
        selected_tools.append(name)
        outputs.append(f"{name}: {result}")

    analysis_transactions = _financial_analysis_view(transactions)
    consumption_transactions = _consumption_expense_view(transactions)

    if intent_plan:
        add_tool(
            "Intent planner",
            "Detected request type(s): " + ", ".join(intent_plan) +
            ". Only the corresponding local analysis tools are selected.",
        )

    comprehensive = any(term in q for term in (
        "financial health", "overall financial", "complete analysis",
        "comprehensive analysis", "full financial", "analyse my finances",
        "analyze my finances", "analyse my financial", "analyze my financial",
    ))

    # A broad financial-health request intentionally invokes all five tools.
    wants_recurring = comprehensive or any(word in q for word in (
        "recurring", "recurring expenses", "repeat payment", "repeated payment",
        "subscription", "subscriptions", "regular payment", "regular expenses",
        "monthly payment", "emi", "bill", "bills", "standing order",
        "find my recurring", "show recurring", "detect recurring",
    ))
    recurring_only = wants_recurring and not comprehensive and not any(
        word in q for word in (
            "income", "financial health", "overall", "summary", "category",
            "categories", "unusual", "suspicious", "trend", "compare",
        )
    )
    wants_summary = (not recurring_only) and (comprehensive or any(word in q for word in (
        "income", "expense", "spending", "cash flow", "financial position",
        "summary", "summarise", "balance", "savings", "save", "budget",
        "afford", "purchase", "buy", "goal", "recommend", "advice",
    )))
    wants_categories = (not recurring_only) and (comprehensive or any(word in q for word in (
        "category", "categories", "where", "largest", "highest", "reduce",
        "cut", "spending pattern", "breakdown", "budget", "expenses",
    )))
    wants_anomalies = comprehensive or any(word in q for word in (
        "unusual", "suspicious", "anomaly", "anomalies", "fraud",
        "unexpected", "abnormal", "outlier",
    ))
    wants_trend = any(word in q for word in (
        "month on month", "month-over-month", "monthly trend", "trend",
        "increased", "increase", "decreased", "decrease",
        "compared to last month", "this month", "last month",
    ))

    if wants_summary:
        summary = calculate_summary(analysis_transactions)
        add_tool(
            "Financial summary",
            f"recorded income ₹{summary['income']:,.2f}; recorded expenses ₹{summary['expenses']:,.2f}; "
            f"income minus expenses ₹{summary['savings']:,.2f}; "
            f"savings rate {summary['savings_rate']:.1f}% (cash-flow remainder, not confirmed savings)",
        )

    if wants_categories:
        category_data = spending_by_category(consumption_transactions)
        if category_data:
            category_result = "; ".join(
                f"{name}: ₹{amount:,.2f}"
                for name, amount in list(category_data.items())[:10]
            )
        else:
            category_result = "No category-level expense data is available."
        add_tool("Spending category analysis", category_result)

    if wants_recurring:
        recurring = detect_recurring_expenses(consumption_transactions)
        if recurring.empty:
            recurring_result = (
                "No likely recurring consumption payments were detected. The detector needs "
                "at least two similarly named payments with a plausible weekly, fortnightly, "
                "monthly or quarterly interval and reasonably stable amounts. Savings and "
                "internal transfers are excluded. This does not prove that no recurring bills exist."
            )
        else:
            recurring_result = "; ".join(
                f"{row['Expense']} ({row['Frequency']}), {int(row['Occurrences'])} occurrences, "
                f"average ₹{row['Average payment']:,.2f}, estimated monthly ₹{row['Estimated monthly cost']:,.2f}, "
                f"detection strength {row['Detection strength']}"
                for _, row in recurring.head(8).iterrows()
            )
        add_tool("Recurring expense detection", recurring_result)

    if wants_trend:
        trend_df = consumption_transactions.copy()
        if "date" in trend_df.columns and "amount" in trend_df.columns and "type" in trend_df.columns:
            trend_df["_date"] = pd.to_datetime(trend_df["date"], errors="coerce")
            trend_df["_amount"] = pd.to_numeric(trend_df["amount"], errors="coerce").fillna(0).abs()
            trend_df["_type"] = trend_df["type"].astype(str).str.strip().str.lower()
            trend_df = trend_df[
                trend_df["_type"].isin(["expense", "debit", "withdrawal", "payment", "dr"])
                & trend_df["_date"].notna()
            ].copy()
            trend_df["_month"] = trend_df["_date"].dt.to_period("M")
            month_totals = trend_df.groupby("_month")["_amount"].sum().sort_index()
            # Only compare calendar months that have ended by the latest date in
            # the dataset. A month containing the final transaction date is partial
            # unless the dataset reaches that month's final calendar day.
            latest_data_date = trend_df["_date"].max()
            complete_months = [
                period for period in month_totals.index
                if period.end_time.date() <= latest_data_date.date()
            ]
            if len(complete_months) >= 2:
                previous_month, latest_month = complete_months[-2], complete_months[-1]
                month_totals = month_totals.loc[complete_months]
                previous_total = float(month_totals.iloc[-2])
                latest_total = float(month_totals.iloc[-1])
                difference = latest_total - previous_total
                pct = (difference / previous_total * 100) if previous_total else None
                direction = "increased" if difference > 0 else ("decreased" if difference < 0 else "remained unchanged")
                pct_text = f" ({abs(pct):.1f}%)" if pct is not None else ""
                category_detail = ""
                if "category" in trend_df.columns:
                    latest_categories = trend_df[trend_df["_month"] == latest_month].groupby("category")["_amount"].sum().sort_values(ascending=False)
                    previous_categories = trend_df[trend_df["_month"] == previous_month].groupby("category")["_amount"].sum()
                    changes = []
                    for category, amount in latest_categories.items():
                        delta = float(amount) - float(previous_categories.get(category, 0))
                        if delta > 0:
                            changes.append((str(category), delta))
                    changes.sort(key=lambda item: item[1], reverse=True)
                    if changes:
                        category_detail = "; largest upward category changes: " + "; ".join(
                            f"{name} +₹{amount:,.2f}" for name, amount in changes[:3]
                        )
                trend_result = (
                    f"Expense comparison: {previous_month} ₹{previous_total:,.2f}; "
                    f"{latest_month} ₹{latest_total:,.2f}; expenses {direction} by "
                    f"₹{abs(difference):,.2f}{pct_text}{category_detail}. "
                    "Only completed calendar months are compared. Months with no transactions "
                    "are not assumed to have zero spending."
                )
            else:
                trend_result = (
                    "A fair month-on-month comparison needs at least two completed calendar "
                    "months with expense records. The newest month is excluded when the dataset "
                    "ends before that month's final day."
                )
        else:
            trend_result = "Date, amount, or transaction-type fields are missing, so monthly comparison is unavailable."
        add_tool("Month-on-month expense comparison", trend_result)

    if wants_anomalies:
        unusual = detect_unusual_expenses(consumption_transactions)
        if unusual:
            anomaly_result = "; ".join(
                f"{item.get('description', 'Unknown')} ({item.get('category', 'Other')}): "
                f"₹{float(item.get('amount', 0)):,.2f} on {item.get('date', 'date unavailable')}"
                for item in unusual[:8]
            )
        else:
            anomaly_result = "No transaction was flagged by the rule-based threshold check."
        add_tool("Rule-based unusual transaction analysis", anomaly_result)

        expense_count = _expense_transaction_count(consumption_transactions)
        if expense_count >= 10:
            try:
                ml_results = _cached_ml_anomaly_detection(transactions, contamination=0.05)
                ml_text = "; ".join(
                    f"{item.get('description', 'Unknown')}: ₹{float(item.get('amount', 0)):,.2f}"
                    for item in ml_results[:8]
                ) if ml_results else "Isolation Forest did not flag transactions."
            except Exception as exc:
                ml_text = "Isolation Forest could not run: " + str(exc)[:180]
        else:
            ml_text = f"Not run: {expense_count} expense rows; at least 10 are required by this implementation."
        add_tool("Isolation Forest anomaly model", ml_text)

    if not selected_tools:
        add_tool(
            "Intent routing",
            "No transaction-analysis tool was selected for this wording. "
            "The question should be handled as a general financial or educational question, "
            "or clarified before analysing transaction data.",
        )

    return selected_tools, outputs


def _build_financial_health_response(transactions, selected_tools, tool_outputs, source_label="selected transaction data"):
    """Create a deterministic multi-tool financial-health report from local results."""
    df = transactions.copy()
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0).abs()
    types = df["type"].astype(str).str.strip().str.lower()
    income_mask = types.isin(["income", "credit", "deposit", "salary"])
    expense_mask = types.isin(["expense", "debit", "withdrawal", "payment", "dr"])
    income = float(df.loc[income_mask, "amount"].sum())
    raw_expense_df = df.loc[expense_mask].copy()
    transfer_mask = _savings_transfer_mask(raw_expense_df)
    transfer_df = raw_expense_df.loc[transfer_mask].copy()
    expense_df = raw_expense_df.loc[~transfer_mask].copy()
    expenses = float(expense_df["amount"].sum())
    savings_transfers = float(transfer_df["amount"].sum())
    remainder = income - expenses
    rate = (remainder / income * 100) if income > 0 else None

    category_totals = (
        expense_df.assign(category=expense_df.get("category", "Other").fillna("Other").astype(str))
        .groupby("category")["amount"].sum().sort_values(ascending=False)
        if not expense_df.empty else pd.Series(dtype=float)
    )
    date_note = ""
    if "date" in df.columns:
        dates = pd.to_datetime(df["date"], errors="coerce").dropna()
        if not dates.empty:
            date_note = f"\n- Transaction date range: {dates.min().date()} to {dates.max().date()}"

    lines = [
        "### NIRNAYA financial health analysis",
        f"**Data source:** {source_label}",
        f"- Recorded income: **₹{income:,.2f}**",
        f"- Consumption expenses (excluding identified savings/internal transfers): **₹{expenses:,.2f}**",
        f"- Identified savings/internal transfers (reported separately): **₹{savings_transfers:,.2f}**",
        f"- Income minus consumption expenses: **₹{remainder:,.2f}** (cash-flow remainder before unrecorded bills, debt payments and other commitments; not confirmed savings)",
    ]
    if rate is not None:
        lines.append(f"- Remainder as a share of recorded income: **{rate:.1f}%**")
    lines.append(date_note)
    if income > 0:
        if rate is not None and rate >= 20:
            lines.append(
                "\n**Cash-flow interpretation:** Recorded income exceeds identified "
                "consumption expenses in this dataset. The positive remainder is encouraging, "
                "but it is not verified savings or available-to-spend cash."
            )
        elif rate is not None and rate >= 0:
            lines.append(
                "\n**Cash-flow interpretation:** The recorded remainder is relatively narrow. "
                "Check upcoming bills, debt repayments and missing transactions before setting goals."
            )
        else:
            lines.append(
                "\n**Cash-flow interpretation:** Recorded consumption expenses exceed recorded "
                "income. Review discretionary spending and confirm that all income records are included."
            )
    if savings_transfers > 0:
        lines.append(
            f"Identified savings/internal transfers of ₹{savings_transfers:,.2f} are shown separately "
            "and excluded from consumption spending to reduce double-counting."
        )

    lines.append("\n### Spending categories")
    if category_totals.empty:
        lines.append("No category breakdown is available in this dataset.")
    else:
        for name, amount in category_totals.head(7).items():
            share = amount / expenses * 100 if expenses else 0
            lines.append(f"- **{name}:** ₹{amount:,.2f} ({share:.1f}% of recorded expenses)")

    lines.append("\n### Recurring expenses")
    recurring = detect_recurring_expenses(transactions)
    if recurring.empty:
        lines.append(
            "No likely recurring consumption payments were detected. The heuristic looks for "
            "repeated descriptions, plausible payment intervals and reasonably stable amounts. "
            "Savings/internal transfers are excluded; more months of data may be needed."
        )
    else:
        for _, row in recurring.head(6).iterrows():
            lines.append(
                f"- {row['Expense']}: {row['Frequency'].lower()}, estimated monthly cost "
                f"₹{row['Estimated monthly cost']:,.2f} ({row['Detection strength'].lower()} evidence)"
            )

    lines.append("\n### Unusual transaction review")
    unusual = detect_unusual_expenses(_consumption_expense_view(transactions))
    if unusual:
        for item in unusual[:6]:
            lines.append(
                f"- Review **{item.get('description', 'Unknown')}** — "
                f"₹{float(item.get('amount', 0)):,.2f} ({item.get('category', 'Other')}, {item.get('date', 'date unavailable')})."
            )
    else:
        lines.append("No transactions were flagged by the current rule-based check.")
    expense_count = _expense_transaction_count(_consumption_expense_view(transactions))
    if expense_count < 10:
        lines.append(f"- Isolation Forest not run: {expense_count} expense rows; this implementation requires at least 10.")
    else:
        lines.append("- Isolation Forest analysis was attempted; see the tool details for its result.")
    lines.append("Anomaly alerts are review prompts, not proof of fraud.")
    lines.append(
        "Recurring detection is description/date/amount-pattern based; it can miss payments "
        "with changing merchant names or irregular dates. Only transactions present in this "
        "dataset are assessed."
    )

    lines.append("\n### Actionable recommendations")
    if not category_totals.empty:
        top_name, top_amount = str(category_totals.index[0]), float(category_totals.iloc[0])
        top_share = top_amount / expenses * 100 if expenses else 0
        lines.append(f"1. Review **{top_name}** first: it represents {top_share:.1f}% of recorded expenses. Confirm whether it is essential or can be adjusted.")
    else:
        lines.append("1. Add category labels to transactions so spending can be prioritised.")
    flexible_terms = ("shopping", "food", "dining", "entertainment", "subscription", "personal", "travel")
    flexible = [(str(k), float(v)) for k, v in category_totals.items() if any(t in str(k).lower() for t in flexible_terms)]
    if flexible:
        flexible_name, flexible_amount = max(flexible, key=lambda item: item[1])
        suggested_cut = flexible_amount * 0.10
        suggested_cap = flexible_amount - suggested_cut
        lines.append(
            f"2. For a measurable starting point, review **{flexible_name}**: "
            f"recorded spending is ₹{flexible_amount:,.2f}. A hypothetical 10% reduction "
            f"would free ₹{suggested_cut:,.2f} over the same data period (target about "
            f"₹{suggested_cap:,.2f}); this is an illustration, not a guaranteed saving."
        )
    else:
        lines.append("2. Separate essential expenses from discretionary purchases before setting category limits.")
    lines.append("3. Verify flagged transactions and identify recurring bills; do not cancel or dispute a payment based on an automated alert alone.")
    if remainder > 0:
        lines.append("4. If the remainder is still available after upcoming bills and debt payments, consider assigning a planned portion to an emergency fund or a savings goal.")
    else:
        lines.append("4. Review upcoming bills and flexible spending before setting a savings target; recorded expenses currently meet or exceed recorded income.")

    lines.append("\n**Limitations:** This report covers only the selected transactions. It cannot confirm bank balance, savings, debts, assets, or unrecorded activity. Recurring-payment detection is heuristic and may need multiple months of history.")
    return "\n".join(line for line in lines if line is not None)


st.session_state["agentic_copilot_just_streamed"] = False

if st.button("Ask NIRNAYA Copilot", type="primary", key="run_agentic_copilot"):
    if not copilot_question.strip():
        st.warning("Please enter a question first.")
    else:
        copilot_streamed = False
        try:
            # Orchestrate multiple local tools before synthesising the answer.
            with st.spinner("NIRNAYA is analyzing your question and preparing an answer..."):
                is_scheme_request = _is_scheme_question(copilot_question)
                is_copilot_greeting = is_greeting(copilot_question)
                is_copilot_in_scope = (
                    is_financial_question(copilot_question) or is_copilot_greeting
                )
                if is_copilot_in_scope:
                    selected_tools, orchestrated_outputs = _agentic_orchestrate_finance_query(
                        copilot_question, filtered
                    )
                else:
                    selected_tools = ["Scope check"]
                    orchestrated_outputs = [
                        "The question is outside personal finance; transaction data was not used to answer it."
                    ]
                if is_scheme_request:
                    selected_tools.append("Government scheme route matcher")
                    orchestrated_outputs.append(
                        "Government scheme route matcher: local conditional suggestions with official portal links; eligibility is not inferred."
                    )
                copilot_tools = orchestrated_outputs
                if is_scheme_request:
                    quick_answer = _scheme_recommendation_answer(
                        copilot_question, filtered
                    )
                elif is_copilot_greeting:
                    quick_answer = GREETING_ANSWER
                elif not is_copilot_in_scope:
                    quick_answer = OUT_OF_SCOPE_ANSWER
                else:
                    quick_answer = _quick_local_finance_answer(
                        copilot_question, filtered
                    )

                # Multi-tool requests must be synthesised from the orchestrated
                # tool outputs. Do not let the generic local snapshot intercept them.
                multi_tool_request = len(selected_tools) >= 2 and any(
                    marker in copilot_question.lower()
                    for marker in (" and ", "also", "analyse", "analyze", "identify", "where can")
                )

                # Use a deterministic local answer only for a single, fully handled intent.
                if (
                    is_scheme_request
                    or is_copilot_greeting
                    or not is_copilot_in_scope
                    or (quick_answer is not None and not multi_tool_request)
                ):
                    copilot_answer = quick_answer
                else:
                    tool_context = "\n".join("- " + result for result in orchestrated_outputs)
                    copilot_prompt = f"""You are NIRNAYA, an educational personal-finance assistant.
User question: {copilot_question}
Tools selected and executed: {", ".join(selected_tools)}
Verified outputs from those tools (source of truth):
{tool_context}

Synthesize the relevant results into one concise, useful answer. Use only supplied figures.
Explain any limitation. Give up to three practical next steps. Never claim to move money or execute transactions."""
                    try:
                        st.markdown("### Copilot response")
                        copilot_answer = st.write_stream(_stream_gemini_copilot(copilot_prompt)).strip()
                        if len(copilot_answer) < 30:
                            raise RuntimeError("The generated answer was incomplete.")
                        copilot_streamed = True
                    except Exception:
                        copilot_answer = (
                            "### Combined analysis from NIRNAYA's tools\\n"
                            + "\n".join("- " + item for item in orchestrated_outputs)
                            + "\n\n**Suggested next steps**\n"
                            + "1. Review the largest expense categories and separate essential from flexible spending.\n"
                            + "2. Check each possible recurring payment before deciding whether to cancel or change it.\n"
                            + "3. Set a realistic savings target after accounting for upcoming bills.\n\n"
                            + "These findings are calculated locally from the selected transaction data. "
                            + "Recurring-payment matches are estimates and should be verified."
                        )

            if not copilot_streamed:
                st.markdown("### Copilot response")
                st.markdown(copilot_answer)
            st.caption(
                "Tools executed: " + ", ".join(selected_tools)
                + ". Results are based on the currently selected transaction data."
            )
            st.session_state["agentic_copilot_last_question"] = copilot_question
            st.session_state["agentic_copilot_last_tools"] = copilot_tools
            st.session_state["agentic_copilot_last_selected_tools"] = selected_tools
            st.session_state["agentic_copilot_last_answer"] = copilot_answer
            st.session_state["agentic_copilot_just_streamed"] = True
            with st.expander("View analysis tools used"):
                for tool_result in copilot_tools:
                    st.markdown("- " + tool_result)
            st.caption(
                "Educational guidance only. Review recommendations against your real "
                "commitments before making financial decisions."
            )
        except Exception as exc:
            st.error(
                "NIRNAYA couldn't prepare an answer. Simple totals and savings-goal "
                "questions are calculated locally; other questions need Gemini."
            )
            st.caption(f"Error type: {type(exc).__name__}")

if st.session_state.get("agentic_copilot_last_answer") and not st.session_state.get("agentic_copilot_just_streamed", False):
    st.markdown("### Copilot response")
    st.markdown(st.session_state["agentic_copilot_last_answer"])
    with st.expander("View analysis tools used"):
        for tool_result in st.session_state.get("agentic_copilot_last_tools", []):
            st.markdown("- " + tool_result)
    st.caption(
        "Educational guidance only. Review recommendations against your real "
        "commitments before making financial decisions."
    )


# --------------------------------------------------
# PDF TRANSACTIONS -> STANDARD FINANCIAL ASSISTANT FORMAT
# --------------------------------------------------
def _pdf_transactions_for_assistant(pdf_df):
    """Convert extracted statement rows to the app's standard transaction schema.

    Balance-only rows (including opening balance) are excluded from income/expense
    calculations. Credit and debit amounts are converted into one positive amount
    column, while the transaction type retains the cash-flow direction.
    """
    if not isinstance(pdf_df, pd.DataFrame) or pdf_df.empty:
        return pd.DataFrame(columns=["date", "description", "amount", "type", "category"])

    out = pdf_df.copy()
    out["type"] = out.get("type", "Unknown").astype(str).str.strip().str.title()
    out = out[out["type"].isin(["Income", "Expense"])].copy()
    if out.empty:
        return pd.DataFrame(columns=["date", "description", "amount", "type", "category"])

    debit = pd.to_numeric(out.get("debit", 0), errors="coerce").fillna(0).abs()
    credit = pd.to_numeric(out.get("credit", 0), errors="coerce").fillna(0).abs()
    out["amount"] = 0.0
    income_mask = out["type"].eq("Income")
    expense_mask = out["type"].eq("Expense")
    out.loc[income_mask, "amount"] = credit.loc[income_mask]
    out.loc[expense_mask, "amount"] = debit.loc[expense_mask]
    out["date"] = pd.to_datetime(out.get("date"), errors="coerce")
    out["description"] = out.get("description", "Unknown").fillna("Unknown").astype(str)
    out["category"] = out.get("category", "Other").fillna("Other").astype(str)
    out = out.dropna(subset=["date"])
    out = out[out["amount"] > 0]
    return out[["date", "description", "amount", "type", "category"]].reset_index(drop=True)


# --------------------------------------------------
# AI FINANCIAL ASSISTANT
# --------------------------------------------------

st.divider()
st.markdown('<span id="nirnaya-assistant"></span>', unsafe_allow_html=True)
st.markdown('## NIRNAYA Financial Assistant')

st.write(
    "Ask questions about your transactions, spending habits, "
    "savings opportunities, and financial goals. This assistant uses NIRNAYA's "
    "local financial rules and the selected transaction data for quick guidance."
)

st.markdown(
    """
    <div class="nirnaya-assistant-prompt">
        <strong>Try asking:</strong><br>
        What is my total income?<br>
        What is my highest spending category?<br>
        Give me advice to improve my savings.<br>
        Are there any unusual expenses?
    </div>
    """,
    unsafe_allow_html=True,
)
st.caption("Type your question below. NIRNAYA's reply will appear here in the conversation, directly above the message box.")

pdf_transactions_for_chat = _pdf_transactions_for_assistant(
    st.session_state.get("nirnaya_pdf_transactions")
)
pdf_chat_available = not pdf_transactions_for_chat.empty
chat_source_options = ["Active CSV/Excel dataset"]
if pdf_chat_available:
    chat_source_options.append("Extracted bank statement PDF")

chat_data_source = st.selectbox(
    "Choose the transaction data NIRNAYA should analyse",
    options=chat_source_options,
    key="nirnaya_assistant_data_source",
    help=(
        "The PDF option analyses extracted debit/credit rows only. Opening balance rows "
        "are excluded. The PDF dataset is not merged with CSV/Excel data."
    ),
)
if chat_data_source == "Extracted bank statement PDF":
    assistant_transactions = pdf_transactions_for_chat
    assistant_source_label = "extracted bank statement PDF"
    st.caption(
        f"Using {len(assistant_transactions):,} income/expense transaction(s) from "
        f"{st.session_state.get('nirnaya_bank_pdf_name', 'the uploaded PDF')}. "
        "Balance-only rows are excluded from income and expense totals."
    )
else:
    assistant_transactions = filtered.copy()
    assistant_source_label = "active CSV/Excel transaction dataset"
    st.caption("Using the currently selected CSV/Excel or demo transaction data.")

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

for message in st.session_state.chat_history:
    with st.chat_message(message["role"]):
        if message["role"] == "assistant":
            st.markdown("**NIRNAYA's answer**")
        st.markdown(message["content"])
        if message.get("source"):
            st.caption("Source: " + message["source"])

question = st.chat_input(
    "Type a question about your money or uploaded statement...",
    key="nirnaya_chat_input",
)

if question:
    st.session_state.chat_history.append(
        {"role": "user", "content": question}
    )

    question_lower = question.lower()
    vector_store = st.session_state.get("nirnaya_vector_store")

    # Transaction intent takes priority for questions about the user's own data.
    transaction_keywords = (
        "my total income", "my income", "my expenses", "my spending",
        "my transactions", "highest spending category", "spending category",
        "unusual expenses", "unusual transaction", "savings from my",
        "my savings", "my budget", "cash flow", "from my bank",
        "in my transaction", "in my data", "how much did i spend",
        "how much did i earn", "how much income", "total spent", "total expenses",
        "largest category", "top category", "which category", "what category",
        "income and expenses", "transaction data", "selected transactions",
        "buy a phone", "buy 50000 phone", "want to buy", "purchase a phone",
        "can i afford", "phone goal", "save for a phone",
    )
    is_transaction_question = any(
        keyword in question_lower for keyword in transaction_keywords
    )

    # Explicit document phrases, plus non-transaction questions when a PDF is indexed,
    # are routed to RAG. This avoids mixing bank data into document answers.
    document_keywords = (
        "document", "pdf", "uploaded", "this file", "the file", "statement",
        "according to", "mentioned", "which page", "what page",
        "account holder", "major expenses mentioned",
    )
    is_document_question = any(
        keyword in question_lower for keyword in document_keywords
    )

    # Hybrid questions explicitly ask NIRNAYA to combine both uploaded sources.
    hybrid_markers = (
        "based on", "compare", "combine", "along with", "and my",
        "my actual transaction", "my transaction data", "uploaded pdf and",
        "pdf and my", "document and my",
    )
    has_transaction_reference = (
        is_transaction_question
        or any(term in question_lower for term in (
            "transaction data", "actual transactions", "my spending",
            "my income", "my expenses", "bank data", "csv",
        ))
    )
    is_hybrid_question = (
        vector_store is not None
        and is_document_question
        and has_transaction_reference
        and any(marker in question_lower for marker in hybrid_markers)
    )

    is_comprehensive_finance_question = any(term in question_lower for term in (
        "financial health", "overall financial", "comprehensive analysis",
        "complete analysis", "full financial analysis", "analyse my finances",
        "analyze my finances", "analyse my financial", "analyze my financial",
    ))

    is_scheme_question = _is_scheme_question(question)
    response_source = assistant_source_label

    if is_greeting(question):
        response = GREETING_ANSWER
        response_source = "NIRNAYA"
    elif not is_financial_question(question) and not is_document_question:
        response = OUT_OF_SCOPE_ANSWER
        response_source = "NIRNAYA scope check"
    elif is_scheme_question:
        response = _scheme_recommendation_answer(question, assistant_transactions)
        response_source = assistant_source_label + " and official scheme portals"

    elif is_hybrid_question:
        # Retrieve evidence from BOTH sources before asking Gemini to synthesize.
        response_source = "Uploaded PDF and " + assistant_source_label
        try:
            with st.spinner("Retrieving PDF evidence and analysing your transactions..."):
                retrieved_docs = retrieve_relevant_chunks(
                    vector_store, question, k=4
                )
                summary_data, transaction_tools = _copilot_build_tool_context(
                    question, assistant_transactions
                )

            if not retrieved_docs:
                response = (
                    "I could not find relevant budgeting guidance in the uploaded PDF, "
                    "so I cannot reliably combine it with your transaction data. "
                    "Try rephrasing the question or processing the PDF again."
                )
            else:
                document_context = "\n\n".join(
                    f"[Page {doc.metadata.get('page', 'Unknown')} | "
                    f"Chunk {doc.metadata.get('chunk_id', 'Unknown')}]\n"
                    f"{doc.page_content}"
                    for doc in retrieved_docs
                )
                transaction_context = "\n".join(
                    "- " + item for item in transaction_tools
                )
                hybrid_prompt = f"""You are NIRNAYA, an educational personal-finance assistant.
The user explicitly asks you to combine uploaded PDF evidence with the selected transaction dataset.
Transaction dataset selected: {assistant_source_label}.

RULES:
1. Use the PDF context only for rules, percentages, definitions, and document-specific facts.
2. Use the transaction analysis only for the user's recorded income, expenses, categories, and savings figures.
3. Do not invent values or assume the selected transaction period is a complete month.
4. Clearly distinguish a budgeting guideline from actual spending.
5. Calculate allocations accurately from the supplied income.
6. Compare actual expenses with suggested allocations only where the supplied data supports it.
7. If a required detail is missing, say so. Do not claim to move money or execute transactions.
8. Include a short section called 'Sources' identifying PDF page numbers and transaction data.
9. Explain that the 50/30/20 rule is a guideline, not a strict requirement.

USER QUESTION:
{question}

PDF EVIDENCE:
{document_context}

VERIFIED TRANSACTION ANALYSIS:
{transaction_context}

Respond in clear, practical language with calculations where useful.
"""
                with st.spinner("Combining document guidance with your financial data..."):
                    response = st.write_stream(
                        _stream_gemini_copilot(hybrid_prompt)
                    ).strip()

                if len(response) < 30:
                    raise RuntimeError("The combined answer was incomplete.")

                source_pages = sorted({
                    str(doc.metadata.get("page", "Unknown"))
                    for doc in retrieved_docs
                })
                response += (
                    "\n\n**PDF sources:** Pages "
                    + ", ".join(source_pages)
                    + "\n**Transaction source:** " + assistant_source_label + "."
                )
                response_source = "Uploaded PDF pages " + ", ".join(source_pages) + " and " + assistant_source_label
        except Exception as exc:
            response = (
                "I could not complete the combined PDF and transaction analysis. "
                "Please check that the PDF was processed, then try a more specific question."
            )
            response_source = "Uploaded PDF and selected transaction data"

    elif is_comprehensive_finance_question:
        # The Financial Assistant uses the same multi-tool orchestration as Copilot.
        try:
            with st.spinner("NIRNAYA is running income, category, recurring-payment and anomaly tools..."):
                selected_tools, tool_outputs = _agentic_orchestrate_finance_query(
                    question, assistant_transactions
                )
                response = _build_financial_health_response(
                    assistant_transactions,
                    selected_tools,
                    tool_outputs,
                    assistant_source_label,
                )
            response += "\n\n**Tools executed:** " + ", ".join(selected_tools) + "."
        except Exception as exc:
            response = (
                "I could not complete the combined financial-health analysis. "
                "Please check the selected transaction data and try a more specific question."
            )

    elif is_transaction_question:
        # Existing local transaction rules and Gemini transaction analysis.
        response = _quick_local_finance_answer(question, assistant_transactions)
        if response is not None:
            response += "\n\n**Data source:** " + assistant_source_label + "."

        if response is None:
            chat_tools = []
            try:
                _, chat_tools = _copilot_build_tool_context(question, assistant_transactions)
                chat_prompt = f"""You are NIRNAYA, a concise educational personal-finance assistant.
User question: {question}
Transaction data source: {assistant_source_label}
Verified local transaction analysis:
{chr(10).join("- " + item for item in chat_tools)}
Answer in 100 words or fewer. Use only these figures. Do not invent personal details or claim to move money."""
                response = st.write_stream(_stream_gemini_copilot(chat_prompt)).strip()
                if len(response) < 30:
                    raise RuntimeError("Incomplete answer")
            except Exception:
                response = (
                    "I have analysed the selected transaction data locally (" + assistant_source_label + ").\n\n"
                    + "\n".join("- " + item for item in chat_tools)
                    + "\n\nTry asking about your total income, highest spending category, savings, budget, or unusual transactions."
                )

    elif is_document_question:
        response_source = "Uploaded financial PDF"
        if vector_store is None:
            response = (
                "No financial PDF has been indexed yet. Upload a PDF above, confirm its category, "
                "and allow document processing before asking document questions."
            )
        else:
            try:
                with st.spinner("Searching your uploaded PDF..."):
                    retrieved_docs = retrieve_relevant_chunks(
                        vector_store,
                        question,
                        k=4,
                    )

                if not retrieved_docs:
                    response = (
                        "I could not find relevant information in the uploaded PDF. "
                        "I will not substitute figures from your transaction data."
                    )
                else:
                    with st.spinner("Generating an answer from the PDF..."):
                        response = st.write_stream(stream_rag_answer(
                            question,
                            retrieved_docs,
                        ))

                    source_pages = sorted({
                        str(doc.metadata.get("page", "Unknown"))
                        for doc in retrieved_docs
                    })
                    response += (
                        "\n\n**Document sources:** Pages "
                        + ", ".join(source_pages)
                    )
                    response_source = "Uploaded PDF pages " + ", ".join(source_pages)
            except Exception as exc:
                response = (
                    "I could not answer from the uploaded PDF right now. "
                    "Please check that the document was processed successfully "
                    "and try a more specific question."
                )

    else:
        # No PDF is indexed and the question is not explicitly document-related.
        response = _quick_local_finance_answer(question, assistant_transactions)
        if response is None:
            chat_tools = []
            try:
                _, chat_tools = _copilot_build_tool_context(question, assistant_transactions)
                chat_prompt = f"""You are NIRNAYA, a concise educational personal-finance assistant.
User question: {question}
Transaction data source: {assistant_source_label}
Verified local transaction analysis:
{chr(10).join("- " + item for item in chat_tools)}
Answer in 100 words or fewer. Use only these figures. Do not invent personal details or claim to move money."""
                response = st.write_stream(_stream_gemini_copilot(chat_prompt)).strip()
                if len(response) < 30:
                    raise RuntimeError("Incomplete answer")
            except Exception:
                response = (
                    "I have analysed the selected transaction data locally (" + assistant_source_label + ").\n\n"
                    + "\n".join("- " + item for item in chat_tools)
                )

    st.session_state.chat_history.append(
        {"role": "assistant", "content": response, "source": response_source}
    )
    st.rerun()

if st.button("Clear conversation", key="clear_chat"):
    st.session_state.chat_history = []
    st.rerun()


# --------------------------------------------------
# TRANSACTION EXPLORER
# --------------------------------------------------

st.divider()
st.markdown('<span id="nirnaya-explorer"></span>', unsafe_allow_html=True)
st.markdown('## Transaction Explorer')

search = st.text_input(
    "Search transactions",
    placeholder="Search by description or category...",
)

visible = filtered.copy()

if search:
    mask = (
        visible["description"].str.contains(
            search, case=False, na=False
        )
        | visible["category"].str.contains(
            search, case=False, na=False
        )
    )

    visible = visible[mask]

display_df = visible.sort_values(
    "date", ascending=False
).copy()

st.download_button(
    "Download filtered transactions (CSV)",
    data=display_df.to_csv(index=False).encode("utf-8-sig"),
    file_name="nirnaya_filtered_transactions.csv",
    mime="text/csv",
    key="download_filtered_transactions",
)

display_df["date"] = display_df["date"].dt.strftime("%d %b %Y")
display_df["amount"] = display_df["amount"].map(money)

st.dataframe(
    display_df,
    width="stretch",
    hide_index=True,
)

st.caption(
    "NIRNAYA AI MVP | Python / Streamlit / Pandas / Plotly | "
    "Educational information only; not professional financial advice."
)
