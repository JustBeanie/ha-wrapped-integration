"""Optional AI narration through ai_task.generate_data (SPEC §7).

The plain story is the product. Narration only adds an `ai` copy to cards: a rewritten headline
and subline per insight card, an intro and an outro, and a suggested order. Everything sent is the
redacted fact sheet built here; names become `<Light 1>` style placeholders unless the admin opts
in, and are substituted back afterwards. Any number the model writes that is not in the facts, any
placeholder it invents and any over-long field send that one card back to its plain copy. A
timeout, an error or a missing AI Task entity never fails the recap.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
import json
import logging
import re
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from homeassistant.util import dt as dt_util

from .const import DOMAIN, ISSUE_AI_ENTITY_MISSING
from .engine import redact

_LOGGER = logging.getLogger(__name__)

AI_DOMAIN = "ai_task"
AI_SERVICE = "generate_data"
TASK_NAME = "HA Wrapped narration"
NARRATION_TIMEOUT = 180.0
MAX_CARDS = 14
MAX_ROWS = 5
LIMITS = {"headline": 80, "subline": 160, "intro": 280, "outro": 280}
TONES = {
    "friendly": "warm and friendly, like a friend looking back on the year with you",
    "playful": "playful and upbeat, with light humour but no jokes at anyone's expense",
    "plain": "clear and matter-of-fact, without exclamation marks",
}

STATUS_OK = "ok"
STATUS_PARTIAL = "partial"
STATUS_FALLBACK = "fallback"
STATUS_TIMEOUT = "timeout"
STATUS_ERROR = "error"
STATUS_UNAVAILABLE = "unavailable"

ENTITY_ID = re.compile(r"[a-z_]+\.[a-z0-9_]+")
NUMBER = re.compile(r"(?<![A-Za-z0-9_])\d+(?:[.,]\d+)*", re.ASCII)
PLACEHOLDER = re.compile(r"<[^<>\n]{1,40}>")
THOUSANDS = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?", re.ASCII)


@dataclass(slots=True)
class CardRef:
    """One insight card as the model sees it, and how to map its answer back."""

    ref: str
    card_id: str
    numbers: set[str]
    names: dict[str, str] = field(default_factory=dict)


@dataclass(slots=True)
class NarrationRequest:
    """Exactly what is sent, plus what is needed to read the answer."""

    instructions: str
    structure: dict[str, Any]
    cards: list[CardRef]
    numbers: set[str]

    def preview(self, entity_id: str | None) -> dict[str, Any]:
        """Return the payload the status view shows before the first call."""
        return {
            "task_name": TASK_NAME,
            "entity_id": entity_id,
            "instructions": self.instructions,
            "structure": self.structure,
        }


def canonical(text: str) -> str | None:
    """Normalise a written number so `1,234.50`, `1234.5` and `1234.50` compare equal."""
    if THOUSANDS.fullmatch(text):
        text = text.replace(",", "")
    elif text.count(",") == 1 and "." not in text:
        text = text.replace(",", ".")
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None
    return format(value.normalize(), "f")


def _numbers_in(value: Any) -> set[str]:
    """Every number a fact sheet value shows, including the roundings a reader would write."""
    found: set[str] = set()
    if isinstance(value, bool) or value is None:
        return found
    if isinstance(value, int | float):
        number = abs(float(value))
        for rounded in (number, round(number), round(number, 1), round(number, 2)):
            if (text := canonical(repr(float(rounded)))) is not None:
                found.add(text)
        return found
    if isinstance(value, str):
        for match in NUMBER.findall(value):
            if (text := canonical(match)) is not None:
                found.add(text)
        return found
    if isinstance(value, dict):
        for item in value.values():
            found |= _numbers_in(item)
    elif isinstance(value, list | tuple):
        for item in value:
            found |= _numbers_in(item)
    return found


def _written_numbers(text: str) -> set[str]:
    return {number for match in NUMBER.findall(text) if (number := canonical(match)) is not None}


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return round(float(value), 2)


def _is_entity_id(label: str) -> bool:
    return bool(ENTITY_ID.fullmatch(label))


def _card_sheet(
    ref: str, card: dict[str, Any], include_names: bool
) -> tuple[dict[str, Any], dict[str, str]]:
    """Allowlisted fields of one insight card, with names swapped for placeholders."""
    fact = card["fact"]
    insight_id = str(card.get("insight_id", ""))
    share: dict[str, Any] = card["share"] if isinstance(card.get("share"), dict) else {}
    names: dict[str, str] = {}
    headline = str(card.get("headline", ""))
    if not include_names or _is_entity_id(headline):
        headline = str(
            share.get("headline")
            or redact.CATEGORY_TITLES.get(str(card.get("category", "")), "An insight")
        )
    sheet: dict[str, Any] = {
        "ref": ref,
        "category": card.get("category"),
        "title": headline,
        "value": _number(fact.get("value")),
        "unit": fact.get("unit"),
    }
    label = fact.get("label")
    named = insight_id in redact.NAMED_HEADLINES and not (
        insight_id == "energy_totals" and fact.get("details", {}).get("group") != "meter"
    )
    if named and isinstance(label, str) and label:
        if include_names and not _is_entity_id(label):
            sheet["subject"] = label
        else:
            names["<Subject>"] = label
            sheet["subject"] = "<Subject>"
    ranking = fact.get("details", {}).get("ranking")
    if isinstance(ranking, list) and ranking:
        generic: list[Any] = share["rows"] if isinstance(share.get("rows"), list) else []
        rows = []
        for index, row in enumerate(ranking[:MAX_ROWS]):
            if not isinstance(row, dict):
                continue
            real = str(row.get("label", ""))
            plain = str(generic[index]) if index < len(generic) else f"Item {index + 1}"
            if (plain == real or (include_names and real)) and not _is_entity_id(real):
                shown = real
            else:
                shown = f"<{plain}>"
                names[shown] = real
            rows.append({"label": shown, "value": _number(row.get("value"))})
        sheet["rows"] = rows
    coverage = fact.get("coverage", {}).get("fraction")
    if isinstance(coverage, int | float) and not isinstance(coverage, bool):
        sheet["coverage_percent"] = round(coverage * 100)
    return {key: value for key, value in sheet.items() if value is not None}, names


def build_request(
    cards: tuple[dict[str, Any], ...], scope: str, tone: str, include_names: bool
) -> NarrationRequest | None:
    """Build the redacted fact sheet and the structure asked for, or None if nothing to narrate."""
    insight_cards = [card for card in cards if "fact" in card and "id" in card][:MAX_CARDS]
    if not insight_cards:
        return None
    refs: list[CardRef] = []
    sheets = []
    for index, card in enumerate(insight_cards, start=1):
        ref = f"c{index}"
        sheet, names = _card_sheet(ref, card, include_names)
        sheets.append(sheet)
        refs.append(CardRef(ref, str(card["id"]), _numbers_in(sheet), names))
    period = next((card.get("period") for card in cards if card.get("id") == "intro"), None)
    facts: dict[str, Any] = {
        "recap": "a whole home" if scope == "home" else "one person",
        "cards": sheets,
    }
    if isinstance(period, dict):
        facts["period"] = {
            "from": str(period.get("start", ""))[:10],
            "until": str(period.get("end", ""))[:10],
        }
    shared = _numbers_in(facts.get("period", {})) | {canonical(str(len(sheets))) or "0"}
    for ref_card in refs:
        ref_card.numbers |= shared
    tone_text = TONES.get(tone, TONES["friendly"])
    instructions = (
        "You write the narration for a year-in-review story of a Home Assistant smart home"
        f" ({facts['recap']}). Tone: {tone_text}.\n\n"
        "For every card write a headline (at most 80 characters) and a subline (at most"
        " 160 characters). Also write an intro and an outro (at most 280 characters each)"
        " and suggest the order to show the cards in.\n\n"
        "Rules:\n"
        "- Use only the facts below. Every number you write must appear in the facts."
        " Do not invent numbers, rankings, comparisons or causes.\n"
        "- Keep placeholders such as <Light 1> or <Subject> exactly as written and never"
        " guess what they stand for. Do not use placeholders in the intro or outro.\n"
        "- Fill c1_headline, c1_subline, c2_headline and so on for every card ref, plus"
        " intro, outro and order (card refs separated by commas, e.g. c3, c1, c2).\n\n"
        "Facts (JSON):\n" + json.dumps(facts, ensure_ascii=False, indent=1, sort_keys=True)
    )
    structure: dict[str, Any] = {}
    for ref_card in refs:
        structure[f"{ref_card.ref}_headline"] = _text_field(f"Headline for card {ref_card.ref}")
        structure[f"{ref_card.ref}_subline"] = _text_field(f"Subline for card {ref_card.ref}")
    structure["intro"] = _text_field("Opening line for the whole story")
    structure["outro"] = _text_field("Closing line for the whole story")
    structure["order"] = _text_field("Card refs in the suggested order, separated by commas")
    numbers: set[str] = set().union(*(ref_card.numbers for ref_card in refs))
    return NarrationRequest(instructions, structure, refs, numbers)


def _text_field(description: str) -> dict[str, Any]:
    return {"description": description, "required": False, "selector": {"text": {}}}


def _clean(value: Any, kind: str, allowed: set[str], names: dict[str, str]) -> str | None:
    """One field of the answer after the guardrails, with names put back; None to reject."""
    if not isinstance(value, str):
        return None
    text = " ".join(value.split())
    if not text or len(text) > LIMITS[kind]:
        return None
    unnamed = text
    for placeholder in names:
        unnamed = unnamed.replace(placeholder, " ")
    if PLACEHOLDER.search(unnamed) or not _written_numbers(unnamed) <= allowed:
        return None
    for placeholder, name in names.items():
        text = text.replace(placeholder, name)
    return text


def apply(
    request: NarrationRequest, cards: tuple[dict[str, Any], ...], answer: Any
) -> tuple[tuple[dict[str, Any], ...], dict[str, Any]]:
    """Validate the model's answer and attach accepted copy as each card's `ai` block."""
    data = answer if isinstance(answer, dict) else {}
    accepted: dict[str, dict[str, str]] = {}
    fallback: list[str] = []
    for card in request.cards:
        headline = _clean(data.get(f"{card.ref}_headline"), "headline", card.numbers, card.names)
        subline = _clean(data.get(f"{card.ref}_subline"), "subline", card.numbers, card.names)
        if headline is None or subline is None:
            fallback.append(card.card_id)
            continue
        accepted[card.card_id] = {"headline": headline, "subline": subline}
    intro = _clean(data.get("intro"), "intro", request.numbers, {})
    outro = _clean(data.get("outro"), "outro", request.numbers, {})
    by_ref = {card.ref: card.card_id for card in request.cards}
    order: list[str] = []
    raw_order = data.get("order")
    if isinstance(raw_order, str):
        for ref in re.split(r"[\s,]+", raw_order.strip().lower()):
            if (card_id := by_ref.get(ref)) is not None and card_id not in order:
                order.append(card_id)
    order += [card.card_id for card in request.cards if card.card_id not in order]
    updated: list[dict[str, Any]] = []
    for story_card in cards:
        copy = accepted.get(str(story_card.get("id")))
        if story_card.get("id") == "intro" and intro is not None:
            copy = {"subline": intro}
        elif story_card.get("id") == "outro" and outro is not None:
            copy = {"subline": outro}
        updated.append({**story_card, "ai": copy} if copy else story_card)
    if not accepted:
        status = STATUS_FALLBACK
    elif fallback:
        status = STATUS_PARTIAL
    else:
        status = STATUS_OK
    return tuple(updated), {"status": status, "order": order, "fallback": fallback}


def entity_missing(hass: HomeAssistant, entity_id: str | None) -> bool:
    """Return True when an AI Task entity is chosen but no longer exists."""
    if not entity_id:
        return False
    return er.async_get(hass).async_get(entity_id) is None and hass.states.get(entity_id) is None


def async_check_entity(hass: HomeAssistant, entity_id: str | None) -> None:
    """Raise or clear the repair issue for a removed AI Task entity."""
    if entity_missing(hass, entity_id):
        ir.async_create_issue(
            hass,
            DOMAIN,
            ISSUE_AI_ENTITY_MISSING,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_AI_ENTITY_MISSING,
            translation_placeholders={"entity_id": str(entity_id)},
        )
    else:
        ir.async_delete_issue(hass, DOMAIN, ISSUE_AI_ENTITY_MISSING)


async def async_narrate(
    hass: HomeAssistant,
    cards: tuple[dict[str, Any], ...],
    *,
    scope: str,
    entity_id: str,
    tone: str,
    include_names: bool,
) -> tuple[tuple[dict[str, Any], ...], dict[str, Any] | None]:
    """Return cards with accepted AI copy and the narration record; never raises."""
    request = build_request(cards, scope, tone, include_names)
    if request is None:
        return cards, None
    record: dict[str, Any] = {
        "entity_id": entity_id,
        "generated": dt_util.utcnow().isoformat(),
        "include_names": include_names,
        "tone": tone,
    }
    if entity_missing(hass, entity_id) or not hass.services.has_service(AI_DOMAIN, AI_SERVICE):
        async_check_entity(hass, entity_id)
        return cards, {**record, "status": STATUS_UNAVAILABLE}
    try:
        async with asyncio.timeout(NARRATION_TIMEOUT):
            response = await hass.services.async_call(
                AI_DOMAIN,
                AI_SERVICE,
                {
                    "task_name": TASK_NAME,
                    "entity_id": entity_id,
                    "instructions": request.instructions,
                    "structure": request.structure,
                },
                blocking=True,
                return_response=True,
            )
    except TimeoutError:
        _LOGGER.warning("AI narration timed out; the recap keeps its plain copy")
        return cards, {**record, "status": STATUS_TIMEOUT}
    except (HomeAssistantError, ValueError) as err:
        # The provider's message can echo the prompt, so only the type is logged.
        _LOGGER.warning(
            "AI narration failed (%s); the recap keeps its plain copy", type(err).__name__
        )
        return cards, {**record, "status": STATUS_ERROR}
    answer = response.get("data") if isinstance(response, dict) else None
    updated, result = apply(request, cards, answer)
    return updated, {**record, **result}
