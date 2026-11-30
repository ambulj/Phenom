"""
ssml_compiler.py
Zero-shot SSML compiler and acoustic text normalizer for Phenom (Milestone 64).
Translates raw conversational text into valid W3C SSML markup with micro-pauses,
prosody attributes, dynamic emphasis, and numerical expansions in < 20ms SLA.
Enforces Rule 8 anti-checkout gates and Guardian emergency halt interlocks.
"""

import re
import html
import time
from typing import Tuple, List, Optional
from services.backend.schemas.voice_schemas import ProsodyConfig, SSMLCompilationResult
from services.backend.safety.guardian import guardian
from services.backend.safety.action_log import action_log


class Rule8ViolationError(Exception):
    """Raised when voice or SSML synthesis contains payment or checkout directives."""
    pass


_CHECKOUT_PATTERN = re.compile(
    r"(?i)(?:\b|_)(checkout|pay|payment|purchase|buy|order|credit.?card|cvv|billing|stripe|paypal)(?:\b|_)",
)

# Number conversion dictionaries
_ONES = {
    0: "zero", 1: "one", 2: "two", 3: "three", 4: "four",
    5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine",
    10: "ten", 11: "eleven", 12: "twelve", 13: "thirteen", 14: "fourteen",
    15: "fifteen", 16: "sixteen", 17: "seventeen", 18: "eighteen", 19: "nineteen"
}

_TENS = {
    20: "twenty", 30: "thirty", 40: "forty", 50: "fifty",
    60: "sixty", 70: "seventy", 80: "eighty", 90: "ninety"
}

_ORDINALS = {
    "1st": "first", "2nd": "second", "3rd": "third", "4th": "fourth",
    "5th": "fifth", "6th": "sixth", "7th": "seventh", "8th": "eighth",
    "9th": "ninth", "10th": "tenth"
}


def int_to_words(n: int) -> str:
    """Converts an integer (0 to 999,999) to English words."""
    if n < 0:
        return "negative " + int_to_words(-n)
    if n in _ONES:
        return _ONES[n]
    if n < 100:
        tens = (n // 10) * 10
        rem = n % 10
        return _TENS[tens] + (f"-{_ONES[rem]}" if rem > 0 else "")
    if n < 1000:
        hundreds = n // 100
        rem = n % 100
        if rem == 0:
            return f"{_ONES[hundreds]} hundred"
        return f"{_ONES[hundreds]} hundred {int_to_words(rem)}"
    if n < 1_000_000:
        thousands = n // 1000
        rem = n % 1000
        if rem == 0:
            return f"{int_to_words(thousands)} thousand"
        return f"{int_to_words(thousands)} thousand {int_to_words(rem)}"
    return str(n)


def enforce_anti_checkout(text: str) -> None:
    """Enforces Rule 8 anti-checkout restrictions on text to be synthesized."""
    if _CHECKOUT_PATTERN.search(text):
        raise Rule8ViolationError(
            f"Rule 8 Violation: Payment, checkout, or billing directive detected in text synthesis: '{text}'"
        )


class SSMLCompiler:
    """Compiles normalized text and prosody parameters into W3C compliant SSML markup."""

    @classmethod
    def normalize_numbers(cls, text: str) -> str:
        """Expands currency, percentages, versions, ordinals, and standalone numbers."""
        # 1. Currency: e.g. $45.20, $100, $0.50, $1
        def replace_currency(match: re.Match) -> str:
            dollars = int(match.group(1))
            cents_str = match.group(2)
            cents = int(cents_str) if cents_str else 0

            d_str = "one dollar" if dollars == 1 else f"{int_to_words(dollars)} dollars"
            if cents == 0:
                return d_str
            c_str = "one cent" if cents == 1 else f"{int_to_words(cents)} cents"
            if dollars == 0:
                return c_str
            return f"{d_str} and {c_str}"

        text = re.sub(r"\$(\d+)(?:\.(\d{1,2}))?", replace_currency, text)

        # 2. Percentages: e.g. 95%, 12.5%
        def replace_percentage(match: re.Match) -> str:
            num = match.group(1)
            if "." in num:
                whole, dec = num.split(".", 1)
                dec_words = " ".join(_ONES[int(d)] if int(d) in _ONES else d for d in dec)
                return f"{int_to_words(int(whole))} point {dec_words} percent"
            return f"{int_to_words(int(num))} percent"

        text = re.sub(r"(\d+(?:\.\d+)?)%", replace_percentage, text)

        # 3. Versions: e.g. v2.0, V1.4, v3.11
        def replace_version(match: re.Match) -> str:
            prefix = "version "
            ver_nums = match.group(1).split(".")
            ver_words = [int_to_words(int(vn)) if vn.isdigit() else vn for vn in ver_nums]
            return prefix + " point ".join(ver_words)

        text = re.sub(r"\b[vV](\d+\.\d+)\b", replace_version, text)

        # 4. Ordinals: e.g. 1st, 2nd, 3rd, 4th
        for ord_tok, ord_word in _ORDINALS.items():
            text = re.sub(rf"\b{ord_tok}\b", ord_word, text, flags=re.IGNORECASE)

        # 5. Standalone decimals: e.g. 3.14
        def replace_decimals(match: re.Match) -> str:
            whole, dec = match.group(1), match.group(2)
            dec_words = " ".join(_ONES[int(d)] if int(d) in _ONES else d for d in dec)
            return f"{int_to_words(int(whole))} point {dec_words}"

        text = re.sub(r"\b(\d+)\.(\d+)\b", replace_decimals, text)

        # 6. Standalone integers: e.g. 42
        def replace_int(match: re.Match) -> str:
            val = int(match.group(0))
            if val <= 999_999:
                return int_to_words(val)
            return match.group(0)

        text = re.sub(r"\b\d+\b", replace_int, text)
        return text

    @classmethod
    def compile_ssml(
        cls,
        text: str,
        prosody: Optional[ProsodyConfig] = None,
        speaker_lang: str = "en-US",
    ) -> SSMLCompilationResult:
        """
        Compiles raw input text and ProsodyConfig into W3C SSML markup within < 20ms SLA.
        Enforces Rule 8 anti-checkout safety and Guardian halt checks.
        """
        t_start = time.perf_counter()

        # 1. Safety Check: Guardian halt state
        if guardian.is_halted:
            action_log.log_action(
                tool="voice_ssml_compiler",
                tier=1,
                args={"text": text[:50], "error": "Guardian kill switch is active"},
                decision="denied",
                result_status="FAILED",
                source="voice",
            )
            raise RuntimeError("Cannot compile SSML: Guardian emergency halt active.")

        # 2. Rule 8 Check: Anti-checkout
        enforce_anti_checkout(text)

        prosody = prosody or ProsodyConfig()

        # 3. Text Normalization
        normalized = cls.normalize_numbers(text)

        # 4. Parse emphasis markers (*word*, **word**, or ALL CAPS words)
        emphasis_count = 0

        def replace_markdown_emphasis(m: re.Match) -> str:
            nonlocal emphasis_count
            emphasis_count += 1
            inner = m.group(1)
            level = "strong" if prosody.emphasis_level > 0.6 else "moderate"
            return f'<emphasis level="{level}">{inner}</emphasis>'

        # **word** or *word*
        ssml_body = re.sub(r"\*{1,2}([A-Za-z0-9_ -]+?)\*{1,2}", replace_markdown_emphasis, normalized)

        # ALL CAPS words (length >= 3, excluding purely common technical abbreviations if not emphasized)
        def replace_all_caps(m: re.Match) -> str:
            nonlocal emphasis_count
            word = m.group(0)
            # Skip if common acronym like CPU, GPU, RAM, HUD unless high emphasis
            if word in {"CPU", "GPU", "RAM", "HUD", "SSML", "DSP", "SLA"} and prosody.emphasis_level < 0.8:
                return word
            emphasis_count += 1
            return f'<emphasis level="strong">{word}</emphasis>'

        # Match 2+ capital letters surrounded by word boundaries
        ssml_body = re.sub(r"\b[A-Z]{2,}\b", replace_all_caps, ssml_body)

        # 5. Micro-pause injection
        # Semicolons and em-dashes: 120ms
        # Commas: 80ms
        # Colons: 100ms
        # Sentence breaks: 180ms
        pause_count = 0

        # Replace em-dashes and semicolons
        def replace_dash(m: re.Match) -> str:
            nonlocal pause_count
            pause_count += 1
            return ' <break time="120ms"/> '

        ssml_body = re.sub(r"(?:—|--|;)", replace_dash, ssml_body)

        # Replace colons
        def replace_colon(m: re.Match) -> str:
            nonlocal pause_count
            pause_count += 1
            return ': <break time="100ms"/>'

        ssml_body = re.sub(r":(?=\s)", replace_colon, ssml_body)

        # Replace commas
        def replace_comma(m: re.Match) -> str:
            nonlocal pause_count
            pause_count += 1
            return ', <break time="80ms"/>'

        ssml_body = re.sub(r",(?=\s)", replace_comma, ssml_body)

        # Replace sentence endings before following sentence
        def replace_sentence_end(m: re.Match) -> str:
            nonlocal pause_count
            pause_count += 1
            punct = m.group(1)
            return f'{punct} <break time="180ms"/>'

        ssml_body = re.sub(r"([.!?])\s+(?=[A-Z0-9])", replace_sentence_end, ssml_body)

        # Clean multiple spaces
        ssml_body = re.sub(r"\s+", " ", ssml_body).strip()

        # 6. Prosody attributes calculation
        pitch_shift = f"{prosody.pitch_shift_hz:+.1f}Hz" if abs(prosody.pitch_shift_hz) > 0.05 else "default"
        rate_val = f"{int(round(prosody.rate_multiplier * 100))}%"
        vol_val = f"{int(round(prosody.volume * 100))}%"

        # 7. SSML Envelope construction
        ssml_markup = (
            f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{speaker_lang}">\n'
            f'  <prosody pitch="{pitch_shift}" rate="{rate_val}" volume="{vol_val}">\n'
            f'    {ssml_body}\n'
            f'  </prosody>\n'
            f'</speak>'
        )

        compilation_time = (time.perf_counter() - t_start) * 1000.0
        if compilation_time > 20.0:
            raise AssertionError(f"SSML compilation latency SLA exceeded 20ms: {compilation_time:.2f}ms")

        return SSMLCompilationResult(
            raw_text=text,
            normalized_text=normalized,
            ssml_markup=ssml_markup,
            pause_count=pause_count,
            emphasis_count=emphasis_count,
            compilation_time_ms=round(compilation_time, 3),
            prosody=prosody,
        )
