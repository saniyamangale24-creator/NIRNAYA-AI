import sys
from types import SimpleNamespace

import pytest

from nirnaya_settings import get_bool_setting, get_setting


def test_environment_setting_takes_precedence_over_streamlit_secret(monkeypatch):
    monkeypatch.setenv("NIRNAYA_TEST_SETTING", "environment-value")
    monkeypatch.setitem(
        sys.modules,
        "streamlit",
        SimpleNamespace(secrets={"NIRNAYA_TEST_SETTING": "cloud-value"}),
    )

    assert get_setting("NIRNAYA_TEST_SETTING") == "environment-value"


def test_setting_reads_streamlit_secret_when_environment_is_missing(monkeypatch):
    monkeypatch.delenv("NIRNAYA_TEST_SETTING", raising=False)
    monkeypatch.setitem(
        sys.modules,
        "streamlit",
        SimpleNamespace(secrets={"NIRNAYA_TEST_SETTING": "cloud-value"}),
    )

    assert get_setting("NIRNAYA_TEST_SETTING") == "cloud-value"


def test_missing_setting_returns_default_when_streamlit_secrets_are_unavailable(
    monkeypatch,
):
    monkeypatch.delenv("NIRNAYA_TEST_SETTING", raising=False)
    monkeypatch.setitem(
        sys.modules,
        "streamlit",
        SimpleNamespace(secrets=SimpleNamespace(get=raise_missing_secrets)),
    )

    assert get_setting("NIRNAYA_TEST_SETTING", "fallback") == "fallback"


def raise_missing_secrets(_name):
    raise FileNotFoundError("No Streamlit secrets configured")


def test_boolean_settings_accept_toml_boolean_values(monkeypatch):
    monkeypatch.delenv("NIRNAYA_TEST_SETTING", raising=False)
    monkeypatch.setitem(
        sys.modules,
        "streamlit",
        SimpleNamespace(secrets={"NIRNAYA_TEST_SETTING": True}),
    )

    assert get_bool_setting("NIRNAYA_TEST_SETTING") is True


def test_boolean_settings_accept_environment_strings_and_default_unknown_values(
    monkeypatch,
):
    monkeypatch.setenv("NIRNAYA_TEST_SETTING", "false")
    assert get_bool_setting("NIRNAYA_TEST_SETTING", default=True) is False

    monkeypatch.setenv("NIRNAYA_TEST_SETTING", "unknown")
    assert get_bool_setting("NIRNAYA_TEST_SETTING", default=True) is True

    with pytest.raises(ValueError, match="NIRNAYA_TEST_SETTING must be true or false"):
        get_bool_setting("NIRNAYA_TEST_SETTING", strict=True)
