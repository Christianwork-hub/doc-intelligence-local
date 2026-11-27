"""Invoice data extraction using Ollama + Pydantic structured output.

Steps:
  1. Run the LLM over page text to extract JSON.
  2. Parse with InvoiceExtraction Pydantic model.
  3. Run arithmetic validation (subtotal + VAT ≈ total).
  4. Flag missing required fields.
"""
from __future__ import annotations

import json
import re

from langchain_ollama import OllamaLLM

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.models import InvoiceExtraction, InvoiceLineItem

logger = get_logger(__name__)

_EXTRACT_PROMPT = """You are a document extraction assistant.
Extract structured data from the following invoice text.
Return ONLY valid JSON — no markdown, no explanation, no extra text.

Important rules:
- European/Italian numbers use "." for thousands and "," for decimals: e.g. "€ 1.025,00" MUST be 1025.00, "€ 225,50" MUST be 225.50.
- Use ISO currency code (e.g. "EUR" for "€").
- Double-check that subtotal + vat_amount == total_amount and quantity * unit_price == item total.

Schema:
{{
  "supplier": string | null,
  "invoice_number": string | null,
  "invoice_date": "YYYY-MM-DD" | null,
  "due_date": "YYYY-MM-DD" | null,
  "total_amount": number | null,
  "subtotal": number | null,
  "vat_amount": number | null,
  "vat_rate": number | null,
  "currency": string,
  "items": [
    {{
      "description": string | null,
      "quantity": number | null,
      "unit_price": number | null,
      "total": number | null
    }}
  ]
}}

Document text:
---
{text}
---

JSON output:"""

_RETRY_PROMPT = """Your previous JSON extraction had validation errors:
{errors}

Previous JSON:
{previous_json}

Re-read the invoice text carefully (note: "1.025,00" = 1025.00) and return ONLY the corrected valid JSON.

Document text:
---
{text}
---

Corrected JSON output:"""


def _extract_json_block(raw: str) -> str:
    """Pull the first JSON object from the raw LLM output."""
    # Try to find a ```json ... ``` block
    md_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    if md_match:
        return md_match.group(1)
    # Fallback: first { ... }
    brace_match = re.search(r"\{.*\}", raw, re.DOTALL)
    if brace_match:
        return brace_match.group(0)
    return raw


def _validate_arithmetic(inv: InvoiceExtraction) -> None:
    """Add validation errors for arithmetic inconsistencies."""
    errors: list[str] = []

    if inv.subtotal is not None and inv.vat_amount is not None and inv.total_amount is not None:
        expected = round(inv.subtotal + inv.vat_amount, 2)
        if abs(expected - inv.total_amount) > 0.05:
            errors.append(
                f"Arithmetic mismatch: subtotal ({inv.subtotal}) + VAT ({inv.vat_amount})"
                f" = {expected}, but total is {inv.total_amount}"
            )

    if inv.vat_rate is not None and inv.vat_amount is not None and inv.subtotal is not None:
        expected_vat = round(inv.subtotal * inv.vat_rate / 100, 2)
        if abs(expected_vat - inv.vat_amount) > 0.10:
            errors.append(
                f"VAT rate mismatch: {inv.vat_rate}% of {inv.subtotal}"
                f" should be {expected_vat}, got {inv.vat_amount}"
            )

    # Check item totals
    for i, item in enumerate(inv.items):
        if item.quantity is not None and item.unit_price is not None and item.total is not None:
            expected_item = round(item.quantity * item.unit_price, 2)
            if abs(expected_item - item.total) > 0.05:
                errors.append(
                    f"Line {i+1} total mismatch: {item.quantity} × {item.unit_price}"
                    f" = {expected_item}, got {item.total}"
                )

    inv.validation_errors.extend(errors)


def _check_required_fields(inv: InvoiceExtraction) -> None:
    required = ["supplier", "invoice_number", "invoice_date", "total_amount"]
    for f in required:
        if getattr(inv, f) is None:
            inv.validation_errors.append(f"Missing required field: {f}")


def _parse_and_validate(raw_output: str) -> InvoiceExtraction:
    """Parse raw LLM JSON output and run arithmetic + required-field checks."""
    json_str = _extract_json_block(raw_output)
    data = json.loads(json_str)
    inv = InvoiceExtraction(**data)

    required_fields = ["supplier", "invoice_number", "invoice_date", "total_amount"]
    filled = sum(1 for f in required_fields if getattr(inv, f) is not None)
    inv.confidence = round(filled / len(required_fields), 2)

    _validate_arithmetic(inv)
    _check_required_fields(inv)
    return inv


def extract_invoice(text: str, max_retries: int = 1) -> InvoiceExtraction:
    """Run extraction pipeline on invoice text with retry on validation errors."""
    s = get_settings()
    llm = OllamaLLM(model=s.ollama_llm_model, base_url=s.ollama_base_url, temperature=0)

    truncated_text = text[:6000]  # guard against token overflow
    prompt = _EXTRACT_PROMPT.format(text=truncated_text)
    logger.info("invoice_extractor.start")

    last_raw = ""
    inv: InvoiceExtraction | None = None

    for attempt in range(max_retries + 1):
        try:
            last_raw = llm.invoke(prompt)
            inv = _parse_and_validate(last_raw)
        except (json.JSONDecodeError, ValueError) as exc:
            logger.warning("invoice_extractor.parse_error", attempt=attempt, error=str(exc))
            inv = InvoiceExtraction(validation_errors=[f"LLM output parse error: {exc}"], confidence=0.0)

        if not inv.validation_errors:
            break

        if attempt < max_retries:
            logger.info("invoice_extractor.retry", attempt=attempt + 1, errors=inv.validation_errors)
            prompt = _RETRY_PROMPT.format(
                errors="\n".join(f"- {e}" for e in inv.validation_errors),
                previous_json=last_raw[:2000],
                text=truncated_text,
            )

    assert inv is not None
    logger.info("invoice_extractor.done", confidence=inv.confidence, errors=len(inv.validation_errors))
    return inv
