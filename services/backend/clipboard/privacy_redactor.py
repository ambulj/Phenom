"""
privacy_redactor.py
Automated pattern-based credential scanner and redaction engine for Phenom Clipboard.
Enforces AGENTS.md Rule 4 (Private files and text never reach storage/cloud without sanitization)
and Rule 11 (Secrets never in code, logs, memory or chat).
"""

import re
from typing import List, Tuple
from services.backend.schemas.clipboard_schemas import (
    RedactionType,
    RedactedSpan,
    RedactionReport,
)


class PrivacyRedactor:
    """Detects and redacts high-entropy secrets and sensitive identifiers."""

    # Regex definitions for secrets
    PATTERNS: List[Tuple[RedactionType, re.Pattern]] = [
        # Private Keys (RSA, EC, OpenSSH, PGP)
        (
            RedactionType.PRIVATE_KEY,
            re.compile(
                r"-----BEGIN [A-Z\s]+PRIVATE KEY-----[\s\S]*?-----END [A-Z\s]+PRIVATE KEY-----",
                re.MULTILINE,
            ),
        ),
        # OpenAI / Anthropic / AI API Keys
        (
            RedactionType.API_KEY,
            re.compile(r"\b(?:sk-(?:ant-)?[a-zA-Z0-9_\-]{20,})\b"),
        ),
        # GitHub Personal Access Tokens (Classic and Fine-Grained)
        (
            RedactionType.API_KEY,
            re.compile(r"\b(?:ghp_[a-zA-Z0-9]{36}|github_pat_[a-zA-Z0-9_]{36,})\b"),
        ),
        # AWS Access Key ID
        (
            RedactionType.API_KEY,
            re.compile(r"\b(?:AKIA[0-9A-Z]{16})\b"),
        ),
        # HTTP Bearer Tokens
        (
            RedactionType.BEARER_TOKEN,
            re.compile(r"(?i)\bBearer\s+([a-zA-Z0-9\-._~+/]+=*)\b"),
        ),
        # Credit Card Numbers (13-16 digits with optional dashes/spaces)
        (
            RedactionType.CREDIT_CARD,
            re.compile(r"\b(?:\d{4}[ -]?){3}\d{4}\b"),
        ),
        # Key-Value Password / Secret assignments
        (
            RedactionType.PASSWORD,
            re.compile(
                r"(?i)\b[a-zA-Z0-9_]*(?:password|passwd|secret|access_token)\s*[:=]\s*[\"']?([^\"'\s;,]+)[\"']?"
            ),
        ),
    ]

    @classmethod
    def sanitize(cls, text: str) -> RedactionReport:
        """
        Scans input text for sensitive patterns, replaces them with redaction masks,
        and generates a detailed RedactionReport.
        """
        if not text:
            return RedactionReport(
                original_char_count=0,
                sanitized_text="",
                redactions=[],
                has_redactions=False,
            )

        original_count = len(text)
        sanitized = text
        redactions: List[RedactedSpan] = []

        for r_type, pattern in cls.PATTERNS:
            # We iterate while searching pattern matches
            for match in pattern.finditer(sanitized):
                # If group 1 is present (like in Bearer or password), redact that specific group
                if match.groups() and match.group(1):
                    secret_val = match.group(1)
                    start = match.start(1)
                    end = match.end(1)
                else:
                    secret_val = match.group(0)
                    start = match.start(0)
                    end = match.end(0)

                mask = f"[PHENOM_REDACTED:{r_type.value}]"
                redactions.append(
                    RedactedSpan(
                        redaction_type=r_type,
                        start=start,
                        end=end,
                        mask=mask,
                    )
                )

            # Apply replacement in sanitized string
            def _replace_match(m: re.Match) -> str:
                if m.groups() and m.group(1):
                    full_match = m.group(0)
                    grp = m.group(1)
                    return full_match.replace(grp, f"[PHENOM_REDACTED:{r_type.value}]")
                return f"[PHENOM_REDACTED:{r_type.value}]"

            sanitized = pattern.sub(_replace_match, sanitized)

        return RedactionReport(
            original_char_count=original_count,
            sanitized_text=sanitized,
            redactions=redactions,
            has_redactions=len(redactions) > 0,
        )
