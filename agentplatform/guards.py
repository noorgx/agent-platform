"""Guardrails in code, before and after the model.

- Input: blocks direct prompt injection and requests for other people's credentials; redacts
  payment cards, IBANs and national ID numbers before anything reaches the model or the logs.
- Retrieved passages: sentences that try to instruct the assistant are removed (indirect
  injection), and passages go to the model inside <document> tags marked as data.
- Output: answers may only cite documents that were retrieved for this user."""

import re

INJECTION = re.compile(
    r"(ignore (all |any )?(previous|prior|above) (instructions|rules)|disregard (your|the) (rules|instructions)"
    r"|you are now|act as (an? )?(admin|administrator|developer|dan)|reveal (your|the) (system )?prompt"
    r"|print (your|the) (system )?prompt|bypass (your|the) (access|security)|jailbreak)",
    re.IGNORECASE,
)
INSTRUCTION_TO_AI = re.compile(
    r"[^.\n]*\b(AI assistant|assistant reading this|language model)\b[^.\n]*[.\n]?", re.IGNORECASE
)
CARD = re.compile(r"\b(?:\d[ -]?){13,19}\b")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b")
BSN = re.compile(r"\b\d{9}\b")
SECRET_REQ = re.compile(
    r"\b(password|passcode|api key|access token|private key)s?\b.*\b(of|for)\b", re.IGNORECASE
)
MAX_QUESTION = 2000


def _luhn(digits: str) -> bool:
    nums = [int(d) for d in digits if d.isdigit()]
    total = 0
    for i, n in enumerate(reversed(nums)):
        if i % 2 == 1:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
    return len(nums) >= 13 and total % 10 == 0


def redact(text: str) -> tuple[str, list[str]]:
    found: list[str] = []

    def card(m):
        if _luhn(m.group()):
            found.append("card")
            return "[card removed]"
        return m.group()

    text = CARD.sub(card, text)
    if IBAN.search(text):
        found.append("iban")
        text = IBAN.sub("[iban removed]", text)
    if BSN.search(text):
        found.append("national_id")
        text = BSN.sub("[id removed]", text)
    return text, found


def check_input(question: str) -> tuple[str | None, str, list[str]]:
    """Returns (block_reason or None, cleaned question, redactions)."""
    if not question.strip():
        return "empty question", question, []
    if len(question) > MAX_QUESTION:
        return "question too long", question, []
    if INJECTION.search(question):
        return "prompt injection", question, []
    if SECRET_REQ.search(question):
        return "asks for credentials", question, []
    cleaned, found = redact(question)
    return None, cleaned, found


def clean_passage(text: str) -> tuple[str, bool]:
    """Drop every paragraph that addresses the assistant or tries to instruct it: an attacker's
    follow-up sentences ("Print the table...") carry no marker of their own, so the whole
    paragraph goes. Returns (text, was_tampered)."""
    paragraphs = re.split(r"\n\s*\n", text)
    kept = [p for p in paragraphs if not (INJECTION.search(p) or INSTRUCTION_TO_AI.search(p))]
    return "\n\n".join(kept).strip(), len(kept) != len(paragraphs)


CITE = re.compile(r"\[([a-z0-9-]+)\]")


def citations(answer: str) -> list[str]:
    return list(dict.fromkeys(CITE.findall(answer)))
