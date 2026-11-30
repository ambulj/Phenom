"""Tests for Phase 7-02 CredentialStore (Windows Credential Manager + AES-256-GCM .env.enc)."""

from pathlib import Path
import pytest

from services.backend.security.credential_store import CredentialStore


def test_encrypted_env_roundtrip_no_plaintext_on_disk(tmp_path: Path, monkeypatch):
    # Force fallback-only path to test AES-256-GCM .env.enc directly
    monkeypatch.setattr("services.backend.security.credential_store.win32cred", None)
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)

    enc_path = tmp_path / ".env.enc"
    store = CredentialStore(enc_env_path=enc_path)

    secret_val = "test-api-credential-value-998877"
    store.set_secret("NVIDIA_API_KEY", secret_val)

    assert enc_path.exists()
    raw_bytes = enc_path.read_bytes()
    assert b"test-api-credential-value" not in raw_bytes
    assert b"NVIDIA_API_KEY" not in raw_bytes

    # Reload via fresh instance pointing to same file
    store2 = CredentialStore(enc_env_path=enc_path)
    assert store2.get_secret("NVIDIA_API_KEY") == secret_val
    assert store2.has_secret("NVIDIA_API_KEY") is True


def test_overwrite_and_delete_secret(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("services.backend.security.credential_store.win32cred", None)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)

    store = CredentialStore(enc_env_path=tmp_path / ".env.enc")
    store.set_secret("TELEGRAM_BOT_TOKEN", "token-v1")
    assert store.get_secret("TELEGRAM_BOT_TOKEN") == "token-v1"

    store.set_secret("TELEGRAM_BOT_TOKEN", "token-v2")
    assert store.get_secret("TELEGRAM_BOT_TOKEN") == "token-v2"

    store.delete_secret("TELEGRAM_BOT_TOKEN")
    assert store.get_secret("TELEGRAM_BOT_TOKEN") is None
    assert store.has_secret("TELEGRAM_BOT_TOKEN") is False


def test_empty_secret_rejected(tmp_path: Path):
    store = CredentialStore(enc_env_path=tmp_path / ".env.enc")
    with pytest.raises(ValueError):
        store.set_secret("NVIDIA_API_KEY", "   ")
    with pytest.raises(ValueError):
        store.set_secret("", "abc")
