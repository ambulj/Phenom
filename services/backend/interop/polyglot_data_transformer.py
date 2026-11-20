"""
Phenom Polyglot Data Transformer & Structural Formatter (Milestone 57.0 - Phase 2).
Provides sub-50ms, 100% offline local bidirectional data conversions between
JSON, CSV, Markdown tables, YAML, and Python data structures.

Invariants:
- Rule 4: 100% offline local processing; zero external API dependencies.
- Sub-50ms SLA: High-performance memory-only parsing and serialization.
- Lossless Tabular Fidelity: Preserves nested keys, row orders, and column alignment.
"""

import ast
import csv
import io
import json
import time
import pprint
from typing import Optional, List, Dict, Any, Tuple
import yaml

from services.backend.schemas.context_interop import (
    DataFormat,
    TransformRequest,
    TransformResult,
)


class PolyglotDataTransformer:
    """Universal structural data converter."""

    @classmethod
    def detect_format(cls, text: str) -> DataFormat:
        """Infer format of input text string."""
        trimmed = text.strip()
        if not trimmed:
            return DataFormat.PLAIN_TEXT

        # 1. JSON Check
        if (trimmed.startswith("{") and trimmed.endswith("}")) or (trimmed.startswith("[") and trimmed.endswith("]")):
            try:
                json.loads(trimmed)
                return DataFormat.JSON
            except Exception:
                pass

        # 2. Markdown Table Check
        lines = [line.strip() for line in trimmed.splitlines() if line.strip()]
        if len(lines) >= 2 and any("|" in line for line in lines):
            has_sep = any(re_match_sep(l) for l in lines)
            if has_sep:
                return DataFormat.MARKDOWN_TABLE

        # 3. CSV Check
        if len(lines) >= 2 and all("," in line for line in lines):
            col_counts = [len(line.split(",")) for line in lines]
            if len(set(col_counts)) == 1 and col_counts[0] >= 2:
                return DataFormat.CSV

        # 4. Python Literal Check
        if (trimmed.startswith("{") and trimmed.endswith("}")) or (trimmed.startswith("[") and trimmed.endswith("]")):
            try:
                val = ast.literal_eval(trimmed)
                if isinstance(val, (dict, list)):
                    return DataFormat.PYTHON_LITERAL
            except Exception:
                pass

        # 5. YAML Check
        if ":" in trimmed and "\n" in trimmed:
            try:
                loaded = yaml.safe_load(trimmed)
                if isinstance(loaded, (dict, list)):
                    return DataFormat.YAML
            except Exception:
                pass

        return DataFormat.PLAIN_TEXT

    @classmethod
    def parse_to_intermediate(cls, text: str, source_format: DataFormat) -> Any:
        """Parse source text into canonical Python data structure."""
        trimmed = text.strip()
        if not trimmed:
            return None

        if source_format == DataFormat.JSON:
            return json.loads(trimmed)

        elif source_format == DataFormat.CSV:
            reader = csv.DictReader(io.StringIO(trimmed))
            rows = [dict(row) for row in reader]
            return rows

        elif source_format == DataFormat.MARKDOWN_TABLE:
            return cls._parse_markdown_table(trimmed)

        elif source_format == DataFormat.YAML:
            return yaml.safe_load(trimmed)

        elif source_format == DataFormat.PYTHON_LITERAL:
            return ast.literal_eval(trimmed)

        elif source_format == DataFormat.PLAIN_TEXT:
            return trimmed

        return trimmed

    @classmethod
    def _parse_markdown_table(cls, text: str) -> List[Dict[str, Any]]:
        """Parse GitHub-flavored Markdown table into list of dictionaries."""
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        table_lines = [l for l in lines if l.startswith("|") or "|" in l]
        if len(table_lines) < 2:
            return []

        # Header row
        header_raw = table_lines[0].strip("|").split("|")
        headers = [h.strip() for h in header_raw]

        rows = []
        for line in table_lines[1:]:
            # Skip separator line (|---| or |:---|)
            if re_match_sep(line):
                continue
            cells = [c.strip() for c in line.strip("|").split("|")]
            # Pad cells if needed
            while len(cells) < len(headers):
                cells.append("")
            row_dict = {headers[i]: cells[i] for i in range(min(len(headers), len(cells)))}
            rows.append(row_dict)

        return rows

    @classmethod
    def serialize_from_intermediate(cls, data: Any, target_format: DataFormat) -> str:
        """Serialize canonical Python data structure to target format."""
        if data is None:
            return ""

        if target_format == DataFormat.JSON:
            return json.dumps(data, indent=2, ensure_ascii=False)

        elif target_format == DataFormat.YAML:
            return yaml.dump(data, sort_keys=False, allow_unicode=True).strip()

        elif target_format == DataFormat.PYTHON_LITERAL:
            return pprint.pformat(data, indent=4, width=100)

        elif target_format == DataFormat.CSV:
            return cls._serialize_csv(data)

        elif target_format == DataFormat.MARKDOWN_TABLE:
            return cls._serialize_markdown_table(data)

        elif target_format == DataFormat.PLAIN_TEXT:
            return str(data)

        return str(data)

    @classmethod
    def _serialize_csv(cls, data: Any) -> str:
        """Convert arbitrary intermediate data into valid CSV string."""
        if isinstance(data, dict):
            data = [data]
        elif not isinstance(data, list):
            data = [{"value": data}]

        if not data:
            return ""

        # Extract union of all keys preserving first-seen order
        headers = []
        for row in data:
            if isinstance(row, dict):
                for k in row.keys():
                    if k not in headers:
                        headers.append(k)

        if not headers:
            headers = ["value"]
            data = [{"value": v} for v in data]

        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=headers)
        writer.writeheader()
        for row in data:
            if isinstance(row, dict):
                writer.writerow(row)
            else:
                writer.writerow({"value": row})

        return output.getvalue().strip()

    @classmethod
    def _serialize_markdown_table(cls, data: Any) -> str:
        """Convert intermediate data into GitHub-flavored Markdown table."""
        if isinstance(data, dict):
            data = [data]
        elif not isinstance(data, list):
            data = [{"value": data}]

        if not data:
            return ""

        headers = []
        for row in data:
            if isinstance(row, dict):
                for k in row.keys():
                    if k not in headers:
                        headers.append(k)

        if not headers:
            headers = ["value"]
            data = [{"value": v} for v in data]

        # Construct header and divider
        header_str = "| " + " | ".join(str(h) for h in headers) + " |"
        divider_str = "| " + " | ".join("---" for _ in headers) + " |"

        rows_str = []
        for row in data:
            if isinstance(row, dict):
                vals = [str(row.get(h, "")).replace("|", "\\|").replace("\n", " ") for h in headers]
            else:
                vals = [str(row).replace("|", "\\|").replace("\n", " ")]
            rows_str.append("| " + " | ".join(vals) + " |")

        return "\n".join([header_str, divider_str] + rows_str)

    @classmethod
    def transform(cls, request: TransformRequest) -> TransformResult:
        """
        Execute structural transformation in volatile RAM with sub-50ms SLA.
        100% offline local processing (Rule 4).
        """
        t0 = time.perf_counter()

        detected = request.source_format or cls.detect_format(request.source_text)

        try:
            intermediate = cls.parse_to_intermediate(request.source_text, detected)
            transformed = cls.serialize_from_intermediate(intermediate, request.target_format)

            row_count = len(intermediate) if isinstance(intermediate, list) else (
                len(intermediate.keys()) if isinstance(intermediate, dict) else 1
            )

            duration_ms = (time.perf_counter() - t0) * 1000.0

            return TransformResult(
                success=True,
                detected_format=detected,
                target_format=request.target_format,
                transformed_text=transformed,
                row_count=row_count,
                execution_duration_ms=round(duration_ms, 2),
            )
        except Exception as e:
            duration_ms = (time.perf_counter() - t0) * 1000.0
            return TransformResult(
                success=False,
                detected_format=detected,
                target_format=request.target_format,
                transformed_text=request.source_text,
                execution_duration_ms=round(duration_ms, 2),
                error_message=str(e),
            )


def re_match_sep(line: str) -> bool:
    """Helper to check if line is markdown separator: |---| or |:---|."""
    clean = line.strip().replace(" ", "").replace(":", "")
    return clean.startswith("|---") or clean.startswith("---") or ("|-" in clean and set(clean.replace("|", "")) == {"-"})
