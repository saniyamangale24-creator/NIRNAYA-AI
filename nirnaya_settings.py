"""Read application settings from environment variables or Streamlit secrets."""

import os


_TRUE_VALUES = {"1", "true", "yes", "on"}
_FALSE_VALUES = {"0", "false", "no", "off"}


def get_setting(name, default=None):
    """Return an environment value first, then the matching Streamlit secret.

    Environment variables keep local development and hosted process settings
    working. Streamlit secrets provide the same configuration on Community
    Cloud without storing credentials in the repository.
    """
    value = os.getenv(name)
    if value is not None and value.strip():
        return value.strip()

    try:
        import streamlit as st

        value = st.secrets.get(name)
    except Exception:
        # Streamlit raises when no local secrets file is configured. That is a
        # normal case when the app is using environment variables or .env.
        value = None

    if value is None:
        return default
    if isinstance(value, str):
        value = value.strip()
        return value if value else default
    return value


def get_bool_setting(name, default=False, *, strict=False):
    """Read a boolean setting; optionally reject misspelled values."""
    value = get_setting(name)
    if isinstance(value, bool):
        return value
    if value is None:
        return default

    normalized = str(value).strip().lower()
    if normalized in _TRUE_VALUES:
        return True
    if normalized in _FALSE_VALUES:
        return False
    if strict:
        raise ValueError(f"{name} must be true or false.")
    return default
