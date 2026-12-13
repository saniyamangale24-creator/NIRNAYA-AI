"""Small per-Streamlit-session Supabase email/password auth helpers."""

import os
import base64
import json
import re

from dotenv import load_dotenv


load_dotenv()


def _is_server_only_key(key):
    """Return True for Supabase keys that must never be used by the app client."""
    if key.startswith("sb_secret_"):
        return True

    # Legacy service_role keys are JWTs. Inspect only the role claim; never log
    # or return the token itself.
    parts = key.split(".")
    if len(parts) != 3:
        return False
    try:
        payload = parts[1] + "=" * (-len(parts[1]) % 4)
        claims = json.loads(base64.urlsafe_b64decode(payload))
    except (ValueError, TypeError, json.JSONDecodeError):
        return False
    return claims.get("role") == "service_role"


def get_supabase_config():
    """Return public Supabase connection settings, or None if not configured."""
    try:
        import streamlit as st
        secrets = st.secrets
    except Exception:
        secrets = {}

    def secret_value(name):
        try:
            return secrets.get(name)
        except Exception:
            return None

    url = (os.getenv("SUPABASE_URL") or secret_value("SUPABASE_URL") or "").strip()
    key_candidates = (
        os.getenv("SUPABASE_PUBLISHABLE_KEY"),
        secret_value("SUPABASE_PUBLISHABLE_KEY"),
        os.getenv("SUPABASE_ANON_KEY"),
        secret_value("SUPABASE_ANON_KEY"),
    )
    key = next(
        (
            candidate.strip()
            for candidate in key_candidates
            if candidate and candidate.strip() and not _is_server_only_key(candidate.strip())
        ),
        "",
    )
    return (url, key) if url and key else None


def safe_auth_error_message(exc):
    """Return an actionable Auth error without exposing keys or bearer tokens."""
    error_type = type(exc)
    module = error_type.__module__.split(".", 1)[0]
    if (
        module in {"httpx", "httpcore", "urllib"}
        or isinstance(exc, (ConnectionError, TimeoutError, OSError))
        or error_type.__name__ == "AuthRetryableError"
    ):
        return (
            "Could not connect to Supabase Auth. Check the app server's internet "
            "access and the configured project URL."
        )

    message = getattr(exc, "message", None)
    if not message:
        return f"Supabase Auth request failed ({error_type.__name__})."

    message = " ".join(str(message).split())
    message = re.sub(
        r"sb_(?:secret|publishable)_[A-Za-z0-9_-]+",
        "[Supabase key redacted]",
        message,
    )
    message = re.sub(r"(?i)\bBearer\s+\S+", "Bearer [redacted]", message)
    message = re.sub(
        r"\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b",
        "[token redacted]",
        message,
    )
    status = getattr(exc, "status", None) or getattr(exc, "status_code", None)
    prefix = f"Supabase Auth returned HTTP {status}: " if status else "Supabase Auth: "
    return prefix + message[:240]


def friendly_auth_error_message(exc):
    """Turn common signup failures into clear instructions without exposing secrets."""
    safe_message = safe_auth_error_message(exc)
    message = str(getattr(exc, "message", safe_message) or safe_message).casefold()

    if any(term in message for term in ("already registered", "already exists", "user exists")):
        return (
            "An account may already exist for this email. Try the Sign in tab; "
            "if you just created the account, do not submit signup again."
        )
    if any(term in message for term in ("invalid email", "email address is invalid", "valid email")):
        return "Enter a valid email address and try again."
    if "password" in message and any(
        term in message
        for term in ("weak", "short", "character", "strength", "contain", "uppercase", "lowercase")
    ):
        return (
            "Use at least 8 characters, including at least one uppercase letter, "
            "one lowercase letter, and one number."
        )
    if any(term in message for term in ("over_email_send_rate_limit", "rate limit", "too many requests")):
        return "Too many account or email requests were made. Wait a few minutes, then try again."
    if "email not confirmed" in message or "email_not_confirmed" in message:
        return (
            "This account is waiting for email confirmation. Check your inbox and spam folder, "
            "open the confirmation link, then return here and sign in."
        )
    if "redirect" in message and any(
        term in message for term in ("allow", "invalid", "not permitted", "url")
    ):
        return (
            "Supabase rejected the return URL. Add this app URL to Authentication > URL Configuration > "
            "Redirect URLs (for local development, usually http://localhost:8501), then try again."
        )
    if safe_message.startswith("Could not connect to Supabase Auth."):
        return (
            "Supabase did not respond in time. It may still have received the signup request. "
            "Try signing in once before submitting signup again."
        )
    return safe_message


def is_valid_email_address(email):
    """Perform lightweight email validation before making a hosted Auth request."""
    value = str(email or "").strip()
    return bool(
        len(value) <= 254
        and re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value)
    )


def signup_password_error(password):
    """Return clear signup password guidance before sending a request to Supabase."""
    value = str(password or "")
    if (
        len(value) < 8
        or not re.search(r"[a-z]", value)
        or not re.search(r"[A-Z]", value)
        or not re.search(r"\d", value)
    ):
        return (
            "Use at least 8 characters, including at least one uppercase letter, "
            "one lowercase letter, and one number."
        )
    return None


def create_auth_client(url, key):
    """Create a client for the current user session; never use a service key."""
    from supabase import create_client

    return create_client(url, key)


def sign_in(client, email, password):
    return client.auth.sign_in_with_password(
        {"email": email.strip(), "password": password}
    )


def auth_response_user(response):
    """Get the authenticated user from either the response or its session."""
    user = getattr(response, "user", None)
    if user is not None:
        return user
    session = getattr(response, "session", None)
    return getattr(session, "user", None)


def sign_up(client, email, password, redirect_to=None):
    """Create an email account and optionally return confirmation to this app."""
    credentials = {"email": email.strip(), "password": password}
    if redirect_to:
        credentials["options"] = {"email_redirect_to": redirect_to}
    return client.auth.sign_up(credentials)


def send_sign_in_link(client, email, redirect_to=None):
    """Request an optional passwordless email sign-in link."""
    options = {}
    if redirect_to:
        options["email_redirect_to"] = redirect_to
    credentials = {"email": email.strip()}
    if options:
        credentials["options"] = options
    return client.auth.sign_in_with_otp(credentials)


def verify_email_link(client, token_hash):
    """Verify a Supabase email-link token and establish its session."""
    token_hash = str(token_hash or "").strip()
    if not token_hash:
        raise ValueError("The email sign-in link is missing its token.")
    return client.auth.verify_otp(
        {"token_hash": token_hash, "type": "email"}
    )


def resend_signup_confirmation(client, email):
    """Resend a confirmation email for an existing email/password signup."""
    return client.auth.resend(
        {"type": "signup", "email": email.strip()}
    )


def google_oauth_url(client, redirect_to):
    """Start Supabase Google OAuth and return its provider authorization URL."""
    response = client.auth.sign_in_with_oauth(
        {
            "provider": "google",
            "options": {"redirect_to": redirect_to},
        }
    )
    url = getattr(response, "url", None)
    if not url:
        raise RuntimeError("Supabase did not return an OAuth authorization URL.")
    return url


def exchange_oauth_code(client, auth_code):
    return client.auth.exchange_code_for_session({"auth_code": auth_code})


def exchange_auth_code(client, auth_code):
    """Exchange a Supabase PKCE callback code, including email-confirmation codes."""
    return client.auth.exchange_code_for_session({"auth_code": auth_code})


def sign_out(client):
    client.auth.sign_out()


def clear_auth_session_state(session_state):
    """Clear per-session financial data when the authenticated user changes."""
    session_state.clear()
