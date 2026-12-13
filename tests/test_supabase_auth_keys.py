import base64
import json

from nirnaya_auth import (
    _is_server_only_key,
    auth_response_user,
    clear_auth_session_state,
    exchange_auth_code,
    friendly_auth_error_message,
    get_supabase_config,
    is_valid_email_address,
    resend_signup_confirmation,
    safe_auth_error_message,
    sign_up,
    signup_password_error,
    send_sign_in_link,
    verify_email_link,
)


def _fake_jwt(role):
    payload = base64.urlsafe_b64encode(
        json.dumps({"role": role}).encode("utf-8")
    ).decode("ascii").rstrip("=")
    return f"header.{payload}.signature"


def test_rejects_modern_supabase_secret_key():
    assert _is_server_only_key("sb_secret_example")


def test_rejects_legacy_service_role_key():
    assert _is_server_only_key(_fake_jwt("service_role"))


def test_accepts_legacy_anon_key():
    assert not _is_server_only_key(_fake_jwt("anon"))


def test_publishable_key_takes_precedence_over_server_key(monkeypatch):
    publishable = "sb_publishable_example"
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", publishable)
    monkeypatch.setenv("SUPABASE_ANON_KEY", _fake_jwt("service_role"))

    assert get_supabase_config() == (
        "https://example.supabase.co",
        publishable,
    )


def test_rejects_server_key_when_it_is_the_only_key(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.delenv("SUPABASE_PUBLISHABLE_KEY", raising=False)
    monkeypatch.setenv("SUPABASE_ANON_KEY", "sb_secret_example")

    assert get_supabase_config() is None


def test_reports_supabase_auth_error_message():
    class FakeAuthError(Exception):
        status = 400
        message = "User already registered"

    assert safe_auth_error_message(FakeAuthError()) == (
        "Supabase Auth returned HTTP 400: User already registered"
    )


def test_friendly_auth_errors_explain_existing_account_without_red_details():
    class FakeAuthError(Exception):
        message = "User already registered"

    assert "Try the Sign in tab" in friendly_auth_error_message(FakeAuthError())


def test_friendly_auth_error_explains_supabase_password_complexity():
    class FakeAuthError(Exception):
        message = "Password should contain at least one character from each case and number set."

    message = friendly_auth_error_message(FakeAuthError())
    assert "uppercase letter" in message
    assert "lowercase letter" in message
    assert "number" in message


def test_friendly_auth_error_explains_unallowed_return_url():
    class FakeAuthError(Exception):
        message = "Redirect URL is not allowed by project URL configuration"

    message = friendly_auth_error_message(FakeAuthError())
    assert "URL Configuration" in message
    assert "localhost:8501" in message


def test_friendly_signup_network_error_avoids_duplicate_signup_retries():
    from urllib.error import URLError

    message = friendly_auth_error_message(
        URLError(ConnectionRefusedError(10061, "refused"))
    )
    assert "Try signing in once" in message


def test_email_validation_is_lightweight_and_trims_spaces():
    assert is_valid_email_address(" person@example.com ")
    assert not is_valid_email_address("not-an-email")


def test_signup_password_is_checked_before_supabase_requirements():
    assert signup_password_error("short1A")
    assert signup_password_error("lowercase1")
    assert signup_password_error("UPPERCASE1")
    assert signup_password_error("Password")
    assert signup_password_error("GoodPass1") is None


def test_sign_up_passes_email_confirmation_redirect_when_provided():
    class FakeAuth:
        def sign_up(self, credentials):
            self.credentials = credentials
            return "accepted"

    class FakeClient:
        auth = FakeAuth()

    client = FakeClient()
    result = sign_up(
        client,
        " person@example.com ",
        "GoodPass1",
        redirect_to="http://localhost:8501",
    )

    assert result == "accepted"
    assert client.auth.credentials == {
        "email": "person@example.com",
        "password": "GoodPass1",
        "options": {"email_redirect_to": "http://localhost:8501"},
    }


def test_auth_code_exchange_uses_the_supabase_pkce_session_method():
    class FakeAuth:
        def exchange_code_for_session(self, credentials):
            self.credentials = credentials
            return "verified-session"

    class FakeClient:
        auth = FakeAuth()

    client = FakeClient()
    assert exchange_auth_code(client, "signup-confirmation-code") == "verified-session"
    assert client.auth.credentials == {"auth_code": "signup-confirmation-code"}


def test_sign_out_cleanup_clears_all_user_scoped_session_data():
    state = {
        "nirnaya_authenticated_user_id": "user-1",
        "nirnaya_universal_transactions": "private transactions",
        "nirnaya_vector_store": "private document index",
        "chat_history": [{"role": "assistant", "content": "private answer"}],
        "nirnaya_supabase_client": "client",
    }

    clear_auth_session_state(state)

    assert state == {}


def test_redacts_credentials_from_auth_error_message():
    class FakeAuthError(Exception):
        message = "Failed sb_secret_example Bearer eyJabc.def.ghi"

    message = safe_auth_error_message(FakeAuthError())
    assert "sb_secret_example" not in message
    assert "eyJabc.def.ghi" not in message


def test_explains_network_errors_without_exposing_request_details():
    from urllib.error import URLError

    message = safe_auth_error_message(URLError(ConnectionRefusedError(10061, "refused")))
    assert message.startswith("Could not connect to Supabase Auth.")


def test_resend_confirmation_uses_signup_email():
    class FakeAuth:
        def resend(self, credentials):
            self.credentials = credentials
            return "accepted"

    class FakeClient:
        auth = FakeAuth()

    client = FakeClient()
    result = resend_signup_confirmation(client, "  person@example.com  ")

    assert result == "accepted"
    assert client.auth.credentials == {
        "type": "signup",
        "email": "person@example.com",
    }


def test_sign_up_response_user_can_be_read_from_session():
    class FakeResponse:
        user = None
        session = type("Session", (), {"user": "authenticated-user"})()

    assert auth_response_user(FakeResponse()) == "authenticated-user"


def test_optional_sign_in_link_uses_email_and_redirect():
    class FakeAuth:
        def sign_in_with_otp(self, credentials):
            self.credentials = credentials
            return "accepted"

    class FakeClient:
        auth = FakeAuth()

    client = FakeClient()
    result = send_sign_in_link(
        client, " person@example.com ", "http://localhost:8501"
    )

    assert result == "accepted"
    assert client.auth.credentials == {
        "email": "person@example.com",
        "options": {"email_redirect_to": "http://localhost:8501"},
    }


def test_email_link_uses_supabase_email_otp_exchange():
    class FakeAuth:
        def verify_otp(self, credentials):
            self.credentials = credentials
            return "session response"

    class FakeClient:
        auth = FakeAuth()

    client = FakeClient()
    assert verify_email_link(client, "token-hash") == "session response"
    assert client.auth.credentials == {
        "token_hash": "token-hash",
        "type": "email",
    }
