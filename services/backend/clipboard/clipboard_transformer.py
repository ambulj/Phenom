"""
clipboard_transformer.py
Zero-shot structured format transformations and sanitization for Phenom Clipboard.
Supports URL tracker stripping, Markdown table <-> JSON/CSV conversion, and code formatting.
"""

import io
import re
import csv
import json
from urllib.parse import urlparse, parse_qsl, urlencode, urlunparse
from typing import List, Dict, Any, Optional

TRACKING_QUERY_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "utm_id",
    "fbclid",
    "gclid",
    "gclsrc",
    "dclid",
    "msclkid",
    "mc_eid",
    "yclid",
    "_ga",
    "_gl",
    "igshid",
    "twclid",
    "ref_src",
}


class ClipboardTransformer:
    """Provides pure, deterministic transformation pipelines for clipboard data."""

    @staticmethod
    def strip_url_tracking(url: str) -> str:
        """Removes marketing and analytics tracking query parameters from URLs."""
        stripped = url.strip()
        parsed = urlparse(stripped)
        if not parsed.scheme or not parsed.netloc:
            return stripped

        query_params = parse_qsl(parsed.query, keep_blank_values=True)
        filtered_params = [
            (k, v)
            for k, v in query_params
            if k.lower() not in TRACKING_QUERY_PARAMS
            and not k.lower().startswith("utm_")
        ]

        clean_query = urlencode(filtered_params)
        clean_url = urlunparse((
            parsed.scheme,
            parsed.netloc,
            parsed.path,
            parsed.params,
            clean_query,
            parsed.fragment,
        ))
        return clean_url

    @staticmethod
    def parse_markdown_table(md_table: str) -> List[Dict[str, str]]:
        """Parses a GitHub-flavored Markdown pipe table into a list of row dictionaries."""
        lines = [line.strip() for line in md_table.strip().splitlines() if line.strip()]
        if len(lines) < 2:
            return []

        def _split_row(row_str: str) -> List[str]:
            raw = row_str.strip()
            if raw.startswith("|"):
                raw = raw[1:]
            if raw.endswith("|"):
                raw = raw[:-1]
            return [col.strip() for col in raw.split("|")]

        headers = _split_row(lines[0])
        # Find index of first data row, skipping delimiter lines like |---|---|
        data_rows = []
        for line in lines[1:]:
            if re.match(r"^\|?(?:\s*:?-+:?\s*\|?)+$", line):
                continue
            cols = _split_row(line)
            # Pad or truncate cols to match headers count
            row_dict = {}
            for i, h in enumerate(headers):
                val = cols[i] if i < len(cols) else ""
                row_dict[h] = val
            data_rows.append(row_dict)

        return data_rows

    @classmethod
    def markdown_table_to_json(cls, md_table: str, indent: int = 2) -> str:
        """Converts Markdown table text into a formatted JSON array."""
        rows = cls.parse_markdown_table(md_table)
        return json.dumps(rows, indent=indent)

    @classmethod
    def markdown_table_to_csv(cls, md_table: str) -> str:
        """Converts Markdown table text into standard CSV format."""
        rows = cls.parse_markdown_table(md_table)
        if not rows:
            return ""

        headers = list(rows[0].keys())
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=headers, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        return output.getvalue().strip()

    @staticmethod
    def json_to_markdown_table(json_str: str) -> str:
        """Converts a JSON list of objects into a formatted Markdown pipe table."""
        try:
            data = json.loads(json_str)
        except Exception as e:
            raise ValueError(f"Invalid JSON payload: {e}")

        if not isinstance(data, list) or len(data) == 0:
            return ""

        # Extract union of headers preserving order
        headers = []
        for row in data:
            if isinstance(row, dict):
                for k in row.keys():
                    if k not in headers:
                        headers.append(k)

        if not headers:
            return ""

        header_line = "| " + " | ".join(headers) + " |"
        sep_line = "| " + " | ".join("---" for _ in headers) + " |"

        row_lines = []
        for row in data:
            if isinstance(row, dict):
                vals = [str(row.get(h, "")).replace("|", "\\|") for h in headers]
                row_lines.append("| " + " | ".join(vals) + " |")

        return "\n".join([header_line, sep_line] + row_lines)

    @staticmethod
    def csv_to_markdown_table(csv_str: str) -> str:
        """Converts standard CSV text into a Markdown pipe table."""
        input_io = io.StringIO(csv_str.strip())
        reader = csv.reader(input_io)
        rows = list(reader)
        if not rows:
            return ""

        headers = [h.strip() for h in rows[0]]
        header_line = "| " + " | ".join(headers) + " |"
        sep_line = "| " + " | ".join("---" for _ in headers) + " |"

        row_lines = []
        for r in rows[1:]:
            vals = [c.strip().replace("|", "\\|") for c in r]
            # Pad with blanks if row is shorter
            while len(vals) < len(headers):
                vals.append("")
            row_lines.append("| " + " | ".join(vals[: len(headers)]) + " |")

        return "\n".join([header_line, sep_line] + row_lines)

    @staticmethod
    def format_code_block(code: str, language: str = "python") -> str:
        """Cleans and wraps code snippet in markdown fences."""
        stripped = code.strip()
        # Remove existing wrapping fences if present
        if stripped.startswith("```") and stripped.endswith("```"):
            lines = stripped.splitlines()
            if len(lines) >= 2:
                stripped = "\n".join(lines[1:-1]).strip()

        return f"```{language}\n{stripped}\n```"

    @staticmethod
    def extract_raw_code(fenced_code: str) -> str:
        """Strips markdown fences and language specifiers to return raw code."""
        stripped = fenced_code.strip()
        if stripped.startswith("```") and stripped.endswith("```"):
            lines = stripped.splitlines()
            if len(lines) >= 2:
                return "\n".join(lines[1:-1]).strip()
        return stripped
