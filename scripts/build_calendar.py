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
    if municipality in TARGETS and (territory in BIZKAIA or territory in UNIVERSAL):
        result.add(TARGETS[municipality])
    return result


def clean_summary(summary: str, event: dict[str, str]) -> str:
    fields = parse_description(event.get("DESCRIPTION", ""))
    municipality = fields.get("municipio", "")
    title = summary.strip()
    # The source sometimes appends the municipality to the summary. Keep the
    # locality as scope metadata instead, so identical holidays can be merged.
    if municipality:
        suffix = re.compile(r"\s*[-–—]\s*" + re.escape(municipality.strip()) + r"\s*$", re.I)
        title = suffix.sub("", title).strip()
    return title


def select_and_deduplicate(events: list[dict[str, str]]) -> list[dict[str, object]]:
    grouped: dict[tuple[str, str], dict[str, object]] = {}
    for event in events:
        scopes = scope_for(event)
        if not scopes:
            continue
        start = event.get("DTSTART", "")
        if not re.fullmatch(r"\d{8}", start):
            raise ValueError(f"Expected all-day DTSTART in YYYYMMDD form, got {start!r}")
        title = clean_summary(event.get("SUMMARY", "Festivo"), event)
        key = (start, norm(title))
        if key not in grouped:
            grouped[key] = {"date": start, "title": title, "scopes": set(), "source_uids": []}
        grouped[key]["scopes"].update(scopes)
        if event.get("UID"):
            grouped[key]["source_uids"].append(event["UID"])
    result = list(grouped.values())
    result.sort(key=lambda item: (str(item["date"]), norm(str(item["title"]))))
    return result


def stable_uid(item: dict[str, object]) -> str:
    raw = f'{item["date"]}|{norm(str(item["title"]))}'
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]
    return f"{digest}@festivos-bizkaia"


def render_calendar(year: int, items: list[dict[str, object]]) -> str:
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//mochilooo//Festivos Bizkaia//ES",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:Festivos Bizkaia, Bilbao y Barakaldo",
        "X-WR-TIMEZONE:Europe/Madrid",
    ]
    for item in items:
        start = date.fromisoformat(f'{str(item["date"])[:4]}-{str(item["date"])[4:6]}-{str(item["date"])[6:]}')
        end = start + timedelta(days=1)
        scopes = sorted(item["scopes"], key=norm)
        scope_text = ", ".join(scopes)
        lines.extend([
            "BEGIN:VEVENT",
            f'UID:{stable_uid(item)}',
            f"DTSTAMP:{now}",
            f'DTSTART;VALUE=DATE:{start:%Y%m%d}',
            f'DTEND;VALUE=DATE:{end:%Y%m%d}',
            f'SUMMARY:{escape_ical(str(item["title"]))}',
            f'DESCRIPTION:{escape_ical("Ámbito: " + scope_text + ". Fuente: Open Data Euskadi, calendario laboral " + str(year) + ".")}',
            f'CATEGORIES:{escape_ical(scope_text)}',
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ])
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold_ical_line(line) for line in lines) + "\r\n"


def fetch_source(year: int) -> str:
    url = BASE_URL.format(year=year)
    request = urllib.request.Request(url, headers={"User-Agent": "festivos-bizkaia/0.2"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8-sig")


def build(year: int, payload: str) -> list[dict[str, object]]:
    events = parse_events(payload)
    if not events:
        raise RuntimeError("The official source contains no VEVENT records")
    selected = select_and_deduplicate(events)
    if not any("General (Euskadi)" in item["scopes"] for item in selected):
        raise RuntimeError("No general Euskadi holidays found; refusing to publish")
    covered = {scope for item in selected for scope in item["scopes"]}
    missing = {"Bilbao", "Barakaldo"} - covered
    if missing:
        raise RuntimeError("Missing official local-holiday coverage for: " + ", ".join(sorted(missing)))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(render_calendar(year, selected), encoding="utf-8", newline="")
    REPORT.write_text(
        f"Year: {year}\nSource events: {len(events)}\nPublished events after deduplication: {len(selected)}\n"
        f"Scopes: {', '.join(sorted(covered))}\n",
        encoding="utf-8",
    )
    return selected


def main() -> None:
    year = int(sys.argv[1]) if len(sys.argv) > 1 else date.today().year + 1
    selected = build(year, fetch_source(year))
    print(f"Built {OUTPUT}: {len(selected)} unique holiday entries")


if __name__ == "__main__":
    main()
