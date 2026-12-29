"""Compact voice card kept on the board and read by every later scene writer."""

from __future__ import annotations

import re
from typing import Any

from pvse.colony.board import Board

BANNED_CLICHES = [
    "in today's world",
    "let's dive in",
    "game-changer",
    "game changer",
    "unlock the power",
    "tapestry",
    "delve",
    "revolutionize",
    "in conclusion",
    "it's important to note",
    "at the end of the day",
    "take it to the next level",
]

_STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "of", "to", "in", "on", "for", "with", "at", "by", "from",
    "that", "this", "these", "those", "is", "are", "was", "were", "be", "been", "being", "it", "its",
    "as", "how", "why", "what", "when", "where", "who", "which", "into", "about", "than", "then",
    "you", "your", "we", "our", "they", "their", "can", "will", "would", "could", "should", "not",
    "have", "has", "had", "do", "does", "did", "make", "makes", "made", "using", "use", "used",
}

_YOU_RE = re.compile(r"\b(you|your|yours)\b", re.IGNORECASE)
_WILL_RE = re.compile(r"\bwill\b", re.IGNORECASE)
_PAST_RE = re.compile(r"\b(was|were|had|did|built|made|grew|became|took|went|came|put|set)\b", re.IGNORECASE)
_WORD_RE = re.compile(r"[A-Za-z][A-Za-z'-]{2,}")


def _scenes_text(board: Board) -> list[str]:
    out: list[str] = []
    for event in board.accepted_list("scene"):
        data = event.get("candidate") or {}
        for key in ("on_screen_text", "narration"):
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                out.append(value.strip())
    return out


def key_nouns(text: str, limit: int = 8) -> list[str]:
    counts: dict[str, int] = {}
    order: list[str] = []
    for raw in _WORD_RE.findall(text or ""):
        word = raw.lower().strip("-'")
        if len(word) < 4 or word in _STOPWORDS:
            continue
        if word not in counts:
            order.append(word)
            counts[word] = 0
        counts[word] += 1
    ranked = sorted(order, key=lambda word: (-counts[word], order.index(word)))
    return ranked[:limit]


def style_card(idea: str, board: Board, title: str | None = None) -> dict[str, Any]:
    lines = _scenes_text(board)
    joined = " ".join(lines)
    if _YOU_RE.search(joined):
        pov = "second person (you)"
    else:
        pov = "impersonal (no I/we/you)"
    if _WILL_RE.search(joined):
        tense = "future"
    elif _PAST_RE.search(joined):
        tense = "past"
    else:
        tense = "present"
    facts = re.findall(r"\d+(?:\.\d+)?", idea or "")
    return {
        "title": title,
        "pov": pov,
        "tense": tense,
        "banned_cliches": list(BANNED_CLICHES),
        "key_nouns": key_nouns(idea or "", 8),
        "facts": sorted(set(facts)),
        "running_words": max((len(line.split()) for line in lines), default=0),
    }


def render_style_card(card: dict[str, Any]) -> str:
    if not card:
        return ""
    lines = [
        "STYLE CARD (match this voice in every scene):",
        f"- point of view: {card.get('pov', 'impersonal')}",
        f"- tense: {card.get('tense', 'present')}",
    ]
    if card.get("title"):
        lines.append(f"- title: {card['title']}")
    if card.get("key_nouns"):
        lines.append("- key nouns from the idea: " + ", ".join(card["key_nouns"]))
    if card.get("facts"):
        lines.append("- numbers from the idea (the only numbers allowed): " + ", ".join(card["facts"]))
    if card.get("banned_cliches"):
        lines.append("- never use these phrases: " + ", ".join(card["banned_cliches"]))
    return "\n".join(lines)


def banned_cliche(text: str) -> str | None:
    low = (text or "").lower()
    for phrase in BANNED_CLICHES:
        if phrase in low:
            return phrase
    return None
