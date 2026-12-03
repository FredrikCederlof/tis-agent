"""WhatsApp/session conversation helpers: greetings and follow-up rewrite."""

from __future__ import annotations

import re
from dataclasses import dataclass

from tis_agent.agent_config import DEFAULT_GREETING_MESSAGE
from tis_agent.staff_list import (
    is_email_correction,
    is_name_correction,
    is_staff_lookup_question,
)

_GREETING_RE = re.compile(
    r"(?is)^\s*(?:hi|hii+|hello|hey|yo|good\s+(?:morning|afternoon|evening)|"
    r"hej|tjena|hallå|hola|thanks|thank\s+you|tack|ok|okay|cheers|bye|goodbye)"
    r"[\s!.?]*$"
)
_CONFIRM_RE = re.compile(
    r"(?is)^\s*(?:are\s+you\s+sure|are\s+u\s+sure|sure\?|really\?|"
    r"confirm(?:\s+that)?|check\s+(?:again|the\s+calendar|calendar)|"
    r"double[- ]?check|är\s+du\s+säker|kolla\s+(?:igen|kalendern))"
    r"[\s!.?]*$"
)
_PORTAL_NUDGE_RE = re.compile(
    r"(?is)^\s*(?:yes\s+in\s+tis\s+portal|in\s+the\s+(?:tis\s+)?portal|"
    r"check\s+(?:the\s+)?(?:calendar|portal)|look\s+(?:in|at)\s+(?:the\s+)?calendar)"
    r"[\s!.?]*$"
)
_SHORT_DATE_FOLLOWUP_RE = re.compile(
    r"(?is)^\s*(?:what\s+about|and|how\s+about|och|hur\s+är\s+det\s+med)\b"
)
_DATEISH_FOLLOWUP_RE = re.compile(
    r"(?i)\b(?:"
    r"today|tomorrow|tonight|yesterday|monday|tuesday|wednesday|thursday|"
    r"friday|saturday|sunday|this\s+week|next\s+week|this\s+month|"
    r"\d{1,2}[./-]\d{1,2}(?:[./-]\d{2,4})?|"
    r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|"
    r"nov(?:ember)?|dec(?:ember)?"
    r")\b"
)
# Vague pronoun follow-ups asking for contact details after a prior topic.
_CONTACT_FOLLOWUP_RE = re.compile(
    r"(?is)^\s*(?:"
    r"(?:do\s+you\s+(?:got|have|know)\s+)?"
    r"(?:their|the|her|his|its)\s+"
    r"(?:contact|contacts|email|emails|phone|phones|number|numbers)\b"
    r"|who\s+do\s+i\s+(?:email|call|contact)\b"
    r"|(?:got|have)\s+their\s+(?:contact|contacts|email|emails)\b"
    r"|what(?:'s|\s+is)\s+their\s+(?:email|phone|contact)\b"
    r"|can\s+(?:i|you)\s+(?:get|have|share)\s+(?:their|the)\s+"
    r"(?:contact|contacts|email|emails|phone)\b"
    r")[\s!.?]*$"
)
_HEALTH_OFFICE_RE = re.compile(
    r"(?i)\b(?:health\s+office|nurse(?:'?s)?\s+(?:room|office)|medical\s+(?:office|room))\b"
)


@dataclass(frozen=True)
class ConversationTurn:
    question: str
    reply: str


def is_greeting_or_thanks(text: str) -> bool:
    return bool(_GREETING_RE.match((text or "").strip()))


def is_confirmation_challenge(text: str) -> bool:
    return bool(_CONFIRM_RE.match((text or "").strip()))


def is_calendar_portal_nudge(text: str) -> bool:
    return bool(_PORTAL_NUDGE_RE.match((text or "").strip()))


def is_contact_followup(text: str) -> bool:
    return bool(_CONTACT_FOLLOWUP_RE.match((text or "").strip()))


def last_substantive_question(history: list[ConversationTurn] | list[dict[str, str]]) -> str | None:
    """Most recent parent question that was not a greeting/confirm/nudge."""
    turns = _as_turns(history)
    for turn in reversed(turns):
        q = (turn.question or "").strip()
        if not q:
            continue
        if is_greeting_or_thanks(q) or is_confirmation_challenge(q) or is_calendar_portal_nudge(q):
            continue
        if is_contact_followup(q) or is_name_correction(q) or is_email_correction(q):
            continue
        return q
    return None


def rewrite_followup(
    question: str,
    history: list[ConversationTurn] | list[dict[str, str]] | None,
) -> str:
    """Turn short follow-ups into a standalone retrieval question.

    Retrieval and temporal parsing should use the rewritten text. The WhatsApp
    reply can still show the parent's original wording in the user prompt.
    """
    text = (question or "").strip()
    if not text:
        return text
    turns = _as_turns(history or [])
    prior = last_substantive_question(turns)

    if is_greeting_or_thanks(text):
        return text

    if prior and (is_confirmation_challenge(text) or is_calendar_portal_nudge(text)):
        return (
            f"{prior}\n\n"
            "Re-check using the official TIS Parent Calendar as the primary source. "
            "Confirm whether students have school that day."
        )

    if prior and is_email_correction(text):
        return (
            f"{prior}\n\n"
            f"Parent correction: {text}\n"
            "Look up the name and email in Staff List School only. "
            "Do not use a weekly update."
        )

    if (
        prior
        and is_staff_lookup_question(prior)
        and _SHORT_DATE_FOLLOWUP_RE.match(text)
        and not _DATEISH_FOLLOWUP_RE.search(text)
    ):
        return (
            f"{prior}\n\n"
            f"Parent follow-up: {text}\n"
            "Look up the name and email in Staff List School only. "
            "Do not use a weekly update."
        )

    if prior and _SHORT_DATE_FOLLOWUP_RE.match(text) and not is_staff_lookup_question(text):
        return (
            f"Regarding the previous question ({prior}): {text}\n"
            "Answer from the TIS Parent Calendar when dates or school days are involved."
        )

    if prior and is_staff_lookup_question(prior) and (
        is_name_correction(text) or is_staff_lookup_question(text)
    ):
        return (
            f"{prior}\n\n"
            f"Parent correction: {text}\n"
            "Look up the name and email in Staff List School only. "
            "Do not use a weekly update."
        )

    if prior and is_contact_followup(text):
        health_hint = ""
        if _HEALTH_OFFICE_RE.search(prior):
            health_hint = (
                " Include school nurse and medical staff contact emails "
                "(Health Office / nurse room)."
            )
        return (
            f"{prior}\n\n"
            f"Parent follow-up asking for contact details: {text}\n"
            f"Find official TIS contact emails or phone numbers for that topic.{health_hint}"
        )

    return text


def history_to_chat_messages(
    history: list[ConversationTurn] | list[dict[str, str]] | None,
    *,
    limit: int = 6,
) -> list[dict[str, str]]:
    """OpenAI-style messages from prior Q&A turns (oldest first)."""
    turns = _as_turns(history or [])
    if limit > 0:
        turns = turns[-limit:]
    messages: list[dict[str, str]] = []
    for turn in turns:
        if turn.question:
            messages.append({"role": "user", "content": turn.question})
        if turn.reply:
            messages.append({"role": "assistant", "content": turn.reply})
    return messages


DEFAULT_GREETING_REPLY = DEFAULT_GREETING_MESSAGE


def greeting_reply(language: str = "en", override: str | None = None) -> str:
    """Return the fixed greeting. Optional override comes from agent_config."""
    del language  # English-only greeting copy (admin may still customize via override).
    text = (override or "").strip()
    return text or DEFAULT_GREETING_REPLY


def _as_turns(
    history: list[ConversationTurn] | list[dict[str, str]],
) -> list[ConversationTurn]:
    out: list[ConversationTurn] = []
    pending_user: str | None = None
    for item in history:
        if isinstance(item, ConversationTurn):
            out.append(item)
            continue
        role = (item.get("role") or "").lower()
        content = (item.get("content") or "").strip()
        if role == "user":
            if pending_user is not None:
                out.append(ConversationTurn(question=pending_user, reply=""))
            pending_user = content
        elif role == "assistant" and pending_user is not None:
            out.append(ConversationTurn(question=pending_user, reply=content))
            pending_user = None
        elif item.get("question") is not None:
            out.append(
                ConversationTurn(
                    question=str(item.get("question") or ""),
                    reply=str(item.get("reply") or ""),
                )
            )
    if pending_user is not None:
        out.append(ConversationTurn(question=pending_user, reply=""))
    return out
