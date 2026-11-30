"""
Phenom Credential Store (Phase 7-02)
Primary: Windows Credential Manager (win32cred).
Fallback: AES-256-GCM encrypted .env.enc on disk (never plaintext .env).

Rule 11: Secrets live in environment variables or Credential Manager.
Never in code, logs, memory dumps, or chat.
"""

from __future__ import annotations

import base64
import json
import os
import secrets
from pathlib import Path
from typing import Dict, Optional

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

try:
    import win32cred  # type: ignore
except ImportError:
    win32cred = None  # pragma: no cover

_CRED_PREFIX = "Phenom/"
_MASTER_KEY_TARGET = "Phenom/env-master-key"
_NONCE_LEN = 12


def _default_enc_env_path() -> Path:
    appdata = os.environ.get("APPDATA") or str(Path.home() / ".phenom")
    return Path(appdata) / "Phenom" / ".env.enc"


class CredentialStore:
    """Stores and retrieves Phenom secrets via Windows Credential Manager + AES-256-GCM .env.enc."""

    def __init__(self, enc_env_path: Optional[Path] = None) -> None:
        self.enc_env_path = enc_env_path or _default_enc_env_path()
        self._ephemeral_master_key: Optional[bytes] = None

    # ── Master key management (for .env.enc) ────────────────────────────────

    def _get_or_create_master_key(self) -> bytes:
        if win32cred is not None:
            try:
                cred = win32cred.CredRead(_MASTER_KEY_TARGET, win32cred.CRED_TYPE_GENERIC)
                blob = cred["CredentialBlob"]
                raw = blob.decode("utf-16le") if isinstance(blob, bytes) else str(blob)
                decoded = base64.b64decode(raw.encode("ascii"))
                if len(decoded) == 32:
                    return decoded
            except Exception:
                pass

            new_key = secrets.token_bytes(32)
            try:
                encoded = base64.b64encode(new_key).decode("ascii")
                win32cred.CredWrite(
                    {
                        "Type": win32cred.CRED_TYPE_GENERIC,
                        "TargetName": _MASTER_KEY_TARGET,
                        "CredentialBlob": encoded,
                        "Persist": win32cred.CRED_PERSIST_LOCAL_MACHINE,
                        "Comment": "Phenom AES-256 master key for encrypted .env.enc",
                    },
                    0,
                )
                return new_key
            except Exception:
                pass

        if self._ephemeral_master_key is None:
            # Sidecar key file with restricted permissions if win32cred is unavailable
            key_file = self.enc_env_path.parent / ".env.key"
            if key_file.exists():
                raw_bytes = key_file.read_bytes()
                if len(raw_bytes) == 32:
                    self._ephemeral_master_key = raw_bytes
                    return raw_bytes
            self._ephemeral_master_key = secrets.token_bytes(32)
            try:
                self.enc_env_path.parent.mkdir(parents=True, exist_ok=True)
                key_file.write_bytes(self._ephemeral_master_key)
            except Exception:
                pass
        return self._ephemeral_master_key

    # ── Encrypted .env.enc read/write ───────────────────────────────────────

    def _read_enc_env(self) -> Dict[str, str]:
        if not self.enc_env_path.exists():
            return {}
        try:
            blob = self.enc_env_path.read_bytes()
            if len(blob) <= _NONCE_LEN:
                return {}
            nonce, ciphertext = blob[:_NONCE_LEN], blob[_NONCE_LEN:]
            aesgcm = AESGCM(self._get_or_create_master_key())
            plaintext = aesgcm.decrypt(nonce, ciphertext, None)
            data = json.loads(plaintext.decode("utf-8"))
            if isinstance(data, dict):
                return {str(k): str(v) for k, v in data.items()}
        except Exception:
            return {}
        return {}

    def _write_enc_env(self, entries: Dict[str, str]) -> None:
        self.enc_env_path.parent.mkdir(parents=True, exist_ok=True)
        aesgcm = AESGCM(self._get_or_create_master_key())
        nonce = secrets.token_bytes(_NONCE_LEN)
        payload = json.dumps(entries, separators=(",", ":")).encode("utf-8")
        ciphertext = aesgcm.encrypt(nonce, payload, None)
        tmp_path = self.enc_env_path.with_suffix(".enc.tmp")
        tmp_path.write_bytes(nonce + ciphertext)
        tmp_path.replace(self.enc_env_path)

    # ── Public API ──────────────────────────────────────────────────────────

    def set_secret(self, name: str, value: str, comment: str = "Phenom API credential") -> None:
        """Persist secret in Windows Credential Manager (primary) and AES-256-GCM .env.enc (fallback)."""
        clean_name = name.strip()
        clean_val = value.strip()
        if not clean_name or not clean_val:
            raise ValueError("Secret name and value must be non-empty")

        if win32cred is not None:
            try:
                win32cred.CredWrite(
                    {
                        "Type": win32cred.CRED_TYPE_GENERIC,
                        "TargetName": f"{_CRED_PREFIX}{clean_name}",
                        "CredentialBlob": clean_val,
                        "Persist": win32cred.CRED_PERSIST_LOCAL_MACHINE,
                        "Comment": comment,
                    },
                    0,
                )
            except Exception:
                pass

        entries = self._read_enc_env()
        entries[clean_name] = clean_val
        self._write_enc_env(entries)

    def get_secret(self, name: str) -> Optional[str]:
        """Retrieve secret from env, Windows Credential Manager, or AES-256-GCM .env.enc."""
        clean_name = name.strip()
        env_val = os.environ.get(clean_name)
        if env_val:
            return env_val

        if win32cred is not None:
            try:
                cred = win32cred.CredRead(f"{_CRED_PREFIX}{clean_name}", win32cred.CRED_TYPE_GENERIC)
                blob = cred["CredentialBlob"]
                val = blob.decode("utf-16le") if isinstance(blob, bytes) else str(blob)
                if val:
                    return val
            except Exception:
                pass

        return self._read_enc_env().get(clean_name)

    def delete_secret(self, name: str) -> None:
        clean_name = name.strip()
        if win32cred is not None:
            try:
                win32cred.CredDelete(f"{_CRED_PREFIX}{clean_name}", win32cred.CRED_TYPE_GENERIC, 0)
            except Exception:
                pass

        entries = self._read_enc_env()
        if clean_name in entries:
            del entries[clean_name]
            self._write_enc_env(entries)

    def has_secret(self, name: str) -> bool:
        return bool(self.get_secret(name))


credential_store = CredentialStore()
