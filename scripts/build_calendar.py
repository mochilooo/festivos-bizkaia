#!/usr/bin/env python3
"""Build a deduplicated all-day calendar for Bizkaia, Bilbao and Barakaldo."""
from __future__ import annotations

import hashlib
import re
import sys
import urllib.request
import unicodedata
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

BASE_URL = (
    "https://opendata.euskadi.eus/contenidos/ds_eventos/"
    "calendario_laboral_{year}/opendata/calendario_laboral_{year}.ics"
)
OUTPUT = Path("docs/festivos-bizkaia.ics")
REPORT = Path("docs/calendar-report.txt")
TARGETS = {"bilbao": "Bilbao", "bilbo": "Bilbao", "barakaldo": "Barakaldo"}
UNIVERSAL = {"cae", "eae", "todos/denak", "todos", "denak", "todas"}
BIZKAIA = {"bizkaia", "vizcaya"}


def norm(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9/]+", " ", value).strip()


def unfold_ical(text: str) -> list[str]:
    result: list[str] = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line.startswith((" ", "\t")) and result:
            result[-1] += line[1:]
        else:
            result.append(line)
    return result


def unescape_ical(value: str) -> str:
    return (value.replace("\\n", "\n").replace("\\N", "\n")
            .replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\"))


def escape_ical(value: str) -> str:
    return (value.replace("\\", "\\\\").replace("\n", "\\n")
            .replace("\r", "").replace(";", "\\;").replace(",", "\\,"))


def fold_ical_line(line: str, limit: int = 75) -> str:
    """Fold a content line at UTF-8 octet boundaries, not character counts."""
    chunks: list[str] = []
    current = ""
    size = 0
    for char in line:
        width = len(char.encode("utf-8"))
        if size + width > limit and current:
            chunks.append(current)
            current = " " + char
            size = 1 + width
        else:
            current += char
            size += width
    chunks.append(current)
    return "\r\n".join(chunks)


def parse_description(value: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for line in unescape_ical(value).replace("\\\n", "\n").splitlines():
        if ":" in line:
            key, val = line.split(":", 1)
            fields[norm(key)] = val.strip()
    return fields


def parse_events(payload: str) -> list[dict[str, str]]:
    events: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    for line in unfold_ical(payload):
        if line == "BEGIN:VEVENT":
            current = {}
        elif line == "END:VEVENT":
            if current is not None:
                events.append(current)
            current = None
        elif current is not None and ":" in line:
            key, value = line.split(":", 1)
            current.setdefault(key.split(";", 1)[0].upper(), unescape_ical(value))
    return events


def scope_for(event: dict[str, str]) -> set[str]:
    fields = parse_description(event.get("DESCRIPTION", ""))
    municipality = norm(fields.get("municipio", ""))
    territory = norm(fields.get("territorio", ""))
    result: set[str] = set()

    if municipality in UNIVERSAL and territory in UNIVERSAL:
        return {"General (Euskadi)"}
    if municipality in UNIVERSAL and territory in BIZKAIA:
        return {"Bizkaia"}
    if municipality in BIZKAIA and territory in BIZKAIA:
        return {"Bizkaia"}
    if municipality in TARGETS and (territory in BIZKAIA or territory in UNIVERSAL):
        result.add(TARGETS[municipality])
    return result


def clean_summary(summary: str, event: dict[str, str]) -> str:
    fields = parse_description(event.get("DESCRIPTION", ""))
    municipality = norm(fields.get("municipio", ""))
    title = summary.strip()
    # Municipality suffixes are redundant with the explicit scope metadata.
    if " - " in title or " – " in title or " — " in title:
        prefix, suffix = re.split(r"\\s+[-–—]\\s+", title, maxsplit=1)
        if norm(suffix) == municipality:
            title = prefix.strip()
    return title

