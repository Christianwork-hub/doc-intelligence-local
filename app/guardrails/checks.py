"""Guardrails for input validation and output safety.

Checks:
  1. Prompt injection detection (keywords in question).
  2. Off-topic / non-document questions.
  3. Output confidence threshold → "not enough evidence" refusal.
  4. PII scrubbing (email, phone, fiscal codes) in logged data.
  5. Source citation enforcement.
"""
from __future__ import annotations

import re

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_OFFTOPIC_PATTERNS = [
    r"\b(meteo|weather|temperatura|temperature|cinema|film|ricetta|recipe|sport|calcio)\b",
    r"\bchi\s+(sei|è|sono)\b",
    r"\bwho\s+are\s+you\b",
    r"\bcosa\s+(sai fare|puoi fare)\b",
    r"\bwrite\s+(me\s+)?(a\s+)?(poem|story|song|code)\b",
]
_OFFTOPIC_RE = re.compile("|".join(_OFFTOPIC_PATTERNS), re.IGNORECASE)

_PII_PATTERNS = {
    "email": re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"),
    "phone_it": re.compile(r"\b(\+39|0039)?[\s\-]?3\d{2}[\s\-]?\d{6,7}\b"),
    "codice_fiscale": re.compile(r"\b[A-Z]{6}\d{2}[A-Z]\d{2}[A-Z]\d{3}[A-Z]\b"),
    "iban": re.compile(r"\bIT\d{2}[A-Z0-9]{23}\b"),
}


class GuardrailViolation(Exception):
    """Raised when a guardrail blocks the request."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


# ── Input guardrails ──────────────────────────────────────────────────────────

def check_prompt_injection(question: str) -> None:
    """Raise if the question contains known injection patterns."""
    s = get_settings()
    q_lower = question.lower()
    for pattern in s.injection_pattern_list:
        if pattern in q_lower:
            logger.warning("guardrail.injection_detected", pattern=pattern)
            raise GuardrailViolation(
                "La domanda contiene un pattern non consentito. "
                "Fai una domanda sui documenti caricati."
            )


def check_offtopic(question: str) -> None:
    """Raise if the question is clearly off-topic."""
    if _OFFTOPIC_RE.search(question):
        logger.warning("guardrail.offtopic", question=question[:100])
        raise GuardrailViolation(
            "La domanda sembra fuori tema. "
            "Posso rispondere solo a domande basate sui documenti caricati."
        )


def check_question_length(question: str) -> None:
    if len(question) < 3:
        raise GuardrailViolation("La domanda è troppo breve.")
    if len(question) > 2000:
        raise GuardrailViolation("La domanda supera i 2000 caratteri.")


def validate_input(question: str) -> None:
    """Run all input guardrails. Raises GuardrailViolation on failure."""
    check_question_length(question)
    check_prompt_injection(question)
    check_offtopic(question)


# ── Output guardrails ─────────────────────────────────────────────────────────

def check_confidence(confidence: float) -> bool:
    """Return True if confidence is above threshold."""
    s = get_settings()
    return confidence >= s.confidence_threshold


def enforce_citations(sources: list) -> bool:
    """Return True if at least one source is present."""
    return len(sources) > 0


# ── PII scrubbing ─────────────────────────────────────────────────────────────

def scrub_pii(text: str) -> str:
    """Replace PII patterns with placeholders (for logging only)."""
    for label, pattern in _PII_PATTERNS.items():
        text = pattern.sub(f"[{label.upper()}_REDACTED]", text)
    return text


# ── Document content guardrails ───────────────────────────────────────────────

def check_document_injection(text: str) -> bool:
    """
    Check if a document's extracted text contains injection attempts.
    Returns True if suspicious content is found.
    """
    s = get_settings()
    text_lower = text.lower()
    for pattern in s.injection_pattern_list:
        if pattern in text_lower:
            logger.warning("guardrail.document_injection_detected", pattern=pattern)
            return True
    return False
