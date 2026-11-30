"""Search Privacy Redactor for Phenom Desktop Search (Milestone 54 Phase 2).

Enforces Rule 4 (offline local privacy), Rule 8 (financial credentials), and Rule 11
(secrets never in memory, logs, or search index) by sanitizing API keys, passwords,
private keys, credit cards, and tokens before indexing.
"""

from __future__ import annotations

import re
from typing import List, Tuple
from pydantic import BaseModel, Field


class RedactionResult(BaseModel):
    """Result of privacy redaction on indexed text."""
    sanitized_text: str = ""
    had_secrets: bool = False
    redaction_count: int = 0
    categories_redacted: List[str] = Field(default_factory=list)


class SearchPrivacyRedactor:
    """Pre-indexing sanitizer stripping sensitive credentials from searchable text."""

    PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
        # 1. Private Keys (SSH, RSA, EC, PGP)
        ("PRIVATE_KEY", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----")),
        # 2. Cloud & API Keys
        ("ANTHROPIC_KEY", re.compile(r"\bsk-ant-[a-zA-Z0-9_-]{20,}\b")),
        ("OPENAI_KEY", re.compile(r"\bsk-[a-zA-Z0-9_-]{20,}\b")),
        ("GITHUB_TOKEN", re.compile(r"\b(ghp_[a-zA-Z0-9]{30,45}|github_pat_[a-zA-Z0-9_]{60,})\b")),
        ("AWS_KEY", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
        ("GOOGLE_API_KEY", re.compile(r"\bAIza[0-9A-Za-z_\-]{30,45}\b")),
        ("JWT_TOKEN", re.compile(r"\beyJ[a-zA-Z0-9_-]+\.eyJ[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+\b")),
        ("BEARER_AUTH", re.compile(r"(?i)\bBearer\s+[a-zA-Z0-9_\-\.]{20,}\b")),
        # 3. Connection Strings with Passwords
        ("CONNECTION_STRING_PWD", re.compile(r"(?i)(postgres|mysql|mongodb|redis|amqp):\/\/[^:\s]+:([^@\s]+)@")),
        # 4. Key-Value Password / Secret Assignments
        ("PASSWORD_ASSIGNMENT", re.compile(
            r"(?i)['\"]?\b(password|passwd|pwd|secret|api_key|access_token|private_key|token)\b['\"]?\s*[:=]\s*['\"]?([^\s'\",}{]{4,})['\"]?"
        )),
        # 5. Financial Data (Rule 8)
        ("CREDIT_CARD", re.compile(r"\b(?:\d{4}[ -]?){3}\d{4}\b")),
        ("CVV", re.compile(r"(?i)\b(cvv|cvc|security\s*code)\s*[:=]?\s*\d{3,4}\b")),
    ]

    @classmethod
    def sanitize(cls, text: str) -> RedactionResult:
        """Sanitize text and replace sensitive tokens with safe redaction markers."""
        if not text:
            return RedactionResult()

        sanitized = text
        had_secrets = False
        total_redactions = 0
        categories: List[str] = []

        for category, pattern in cls.PATTERNS:
            if category == "PASSWORD_ASSIGNMENT":
                def _redact_pwd(m: re.Match[str]) -> str:
                    nonlocal had_secrets, total_redactions
                    had_secrets = True
                    total_redactions += 1
                    var_name = m.group(1)
                    return f"{var_name}=[REDACTED_SECRET]"

                new_text, count = pattern.subn(_redact_pwd, sanitized)
                if count > 0:
                    sanitized = new_text
                    categories.append(category)

            elif category == "CONNECTION_STRING_PWD":
                def _redact_conn(m: re.Match[str]) -> str:
                    nonlocal had_secrets, total_redactions
                    had_secrets = True
                    total_redactions += 1
                    proto = m.group(1)
                    return f"{proto}://user:[REDACTED_PWD]@"

                new_text, count = pattern.subn(_redact_conn, sanitized)
                if count > 0:
                    sanitized = new_text
                    categories.append(category)

            else:
                new_text, count = pattern.subn(f"[REDACTED_{category}]", sanitized)
                if count > 0:
                    sanitized = new_text
                    had_secrets = True
                    total_redactions += count
                    categories.append(category)

        return RedactionResult(
            sanitized_text=sanitized,
            had_secrets=had_secrets,
            redaction_count=total_redactions,
            categories_redacted=list(dict.fromkeys(categories)),
        )
