#!/usr/bin/env python3
"""Build a rolling, multi-year all-day calendar for Bizkaia, Bilbao and Barakaldo."""
from __future__ import annotations

import hashlib
import os
import re
import sys
import unicodedata
import urllib.error
import urllib.request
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

# Emoji prefixes are visual labels only; official holiday names remain unchanged.
HOLIDAY_EMOJIS = {
    "Natividad del Señor": "🎄",
    "Año Nuevo": "🎆",
    "Epifanía del Señor": "👑",
    "Jueves Santo": "🕊️",
    "Viernes Santo": "✝️",
    "Lunes de Pascua de Resurrección": "🐣",
    "Fiesta del Trabajo": "🛠️",
    "Nuestra Señora del Carmen": "🌊",
    "San Ignacio de Loyola": "⛪",
    "Viernes de la Semana Grande": "🎉",
    "Aniversario Primer Gobierno de Euskadi": "🏛️",
    "Fiesta Nacional de España": "🇪🇸",
    "Todos los Santos": "🕯️",
    "Día de la Constitución Española": "📜",
    "Inmaculada Concepción": "🕊️"
}

# Corrections backed by the published official labour-calendar decree where
# the reusable Open Data Euskadi iCalendar feed is incomplete.
OFFICIAL_CORRECTIONS = {
    # The 2026 source feed uses a legacy event schema that does not expose
    # municipality/territory metadata consistently. Only the remaining
    # Christmas holiday is needed when building the rolling calendar in 2026.
    2026: [
        ("20261225", "Natividad del Señor", {"General (Euskadi)"}),
    ],
    2027: [
        # The decree lists Todos los Santos; this event is absent from the
        # reusable iCalendar feed and is restored from the official decree.
        ("20271101", "Todos los Santos", {"General (Euskadi)"}),
    ],
}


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
    decoded = unescape_ical(value).replace("\\\n", "\n")
    for line in decoded.splitlines():
        if ":" in line:
            key, val = line.split(":", 1)
            fields[norm(key)] = val.strip().rstrip("\\").strip()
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
            current.setdefault(key.split(";", 1)[0].upper(), value)
    return events


def scope_for(event: dict[str, str]) -> set[str]:
    fields = parse_description(event.get("DESCRIPTION", ""))
    municipality = norm(fields.get("municipio", ""))
    territory = norm(fields.get("territorio", ""))

    if municipality in UNIVERSAL and territory in UNIVERSAL:
        return {"General (Euskadi)"}
    if municipality in UNIVERSAL and territory in BIZKAIA:
        return {"Bizkaia"}
    if municipality in BIZKAIA and territory in BIZKAIA:
        return {"Bizkaia"}
    if municipality in TARGETS and (territory in BIZKAIA or territory in UNIVERSAL):
        return {TARGETS[municipality]}
    return set()


def clean_summary(summary: str, event: dict[str, str]) -> str:
    municipality = norm(parse_description(event.get("DESCRIPTION", "")).get("municipio", ""))
    title = summary.strip()
    parts = re.split(r"\s+[-–—]\s+", title, maxsplit=1)
    if len(parts) == 2 and norm(parts[1]) == municipality:
        title = parts[0].strip()
    return title


def select_and_deduplicate(events: list[dict[str, str]]) -> list[dict[str, object]]:
    grouped: dict[tuple[str, str, tuple[str, ...]], dict[str, object]] = {}
    for event in events:
        scopes = scope_for(event)
        if not scopes:
            continue
        start_value = event.get("DTSTART", "")
        match = re.match(r"^(\d{8})", start_value)
        if not match:
            raise ValueError(f"Expected DTSTART beginning with YYYYMMDD, got {start_value!r}")
        start = match.group(1)
        title = clean_summary(event.get("SUMMARY", "Festivo"), event)
        # Merge a general/territorial entry with a matching local entry,
        # but never merge two different local municipalities.
        matching = next((value for value in grouped.values()
                         if value["date"] == start and norm(str(value["title"])) == norm(title)
                         and ({"General (Euskadi)", "Bizkaia"} & (set(value["scopes"]) | scopes))), None)
        if matching is not None:
            matching["scopes"].update(scopes)
            continue
        key = (start, norm(title), tuple(sorted(scopes, key=norm)))
        if key not in grouped:
            grouped[key] = {"date": start, "title": title, "scopes": set()}
        grouped[key]["scopes"].update(scopes)
    return sorted(grouped.values(), key=lambda item: (str(item["date"]), norm(str(item["title"]))))


def add_official_corrections(year: int, items: list[dict[str, object]]) -> list[dict[str, object]]:
    for day, title, scopes in OFFICIAL_CORRECTIONS.get(year, []):
        key = (day, norm(title))
        existing = next((item for item in items
                         if (str(item["date"]), norm(str(item["title"]))) == key), None)
        if existing:
            existing["scopes"].update(scopes)
        else:
            items.append({"date": day, "title": title, "scopes": set(scopes)})
    return sorted(items, key=lambda item: (str(item["date"]), norm(str(item["title"]))))


def stable_uid(item: dict[str, object]) -> str:
    raw = f'{item["date"]}|{norm(str(item["title"]))}'
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]
    return f"{digest}@festivos-bizkaia"


def render_calendar(year: int, items: list[dict[str, object]]) -> str:
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0",
        "PRODID:-//mochilooo//Festivos Bizkaia//ES",
        "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
        "X-WR-CALNAME:Festivos Bizkaia, Bilbao y Barakaldo",
        "X-WR-TIMEZONE:Europe/Madrid",
    ]
    for item in items:
        raw = str(item["date"])
        event_year = int(raw[:4])
        start = date(int(raw[:4]), int(raw[4:6]), int(raw[6:]))
        end = start + timedelta(days=1)
        scopes = sorted(item["scopes"], key=norm)
        scope_text = ", ".join(scopes)
        lines.extend([
            "BEGIN:VEVENT", f'UID:{stable_uid(item)}', f"DTSTAMP:{now}",
            f"DTSTART;VALUE=DATE:{start:%Y%m%d}",
            f"DTEND;VALUE=DATE:{end:%Y%m%d}",
            f'SUMMARY:{escape_ical(HOLIDAY_EMOJIS.get(str(item["title"]), "") + (" " if str(item["title"]) in HOLIDAY_EMOJIS else "") + str(item["title"]))}',
            f'DESCRIPTION:{escape_ical("Ámbito: " + scope_text + ". Fuente: Open Data Euskadi, calendario laboral " + str(event_year) + ".")}',
            f'CATEGORIES:{escape_ical(scope_text)}',
            "TRANSP:TRANSPARENT", "END:VEVENT",
        ])
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold_ical_line(line) for line in lines) + "\r\n"


def fetch_source(year: int) -> str:
    url = BASE_URL.format(year=year)
    request = urllib.request.Request(url, headers={"User-Agent": "festivos-bizkaia/0.3"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8-sig")


def validate_items(year: int, items: list[dict[str, object]]) -> None:
    seen: set[tuple[str, str, tuple[str, ...]]] = set()
    allowed = {"General (Euskadi)", "Bizkaia", "Bilbao", "Barakaldo"}
    for item in items:
        raw = str(item.get("date", ""))
        try:
            parsed = date(int(raw[:4]), int(raw[4:6]), int(raw[6:8]))
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Invalid holiday date: {raw!r}") from exc
        if parsed.year != year:
            raise ValueError(f"Holiday outside requested year {year}: {raw}")
        scopes = set(item.get("scopes", set()))
        if not scopes or not scopes <= allowed:
            raise ValueError(f"Invalid scopes: {sorted(scopes)}")
        if {"Bilbao", "Barakaldo"} <= scopes:
            raise ValueError("A local holiday cannot apply to both Bilbao and Barakaldo")
        key = (raw, norm(str(item.get("title", ""))), tuple(sorted(scopes, key=norm)))
        if key in seen:
            raise ValueError(f"Duplicate holiday entry: {key}")
        seen.add(key)


def build_year(year: int, payload: str) -> list[dict[str, object]]:
    events = parse_events(payload)
    if not events:
        raise RuntimeError(f"The official source contains no VEVENT records for {year}")
    selected = add_official_corrections(year, select_and_deduplicate(events))
    covered = {scope for item in selected for scope in item["scopes"]}
    missing = {"General (Euskadi)", "Bizkaia", "Bilbao", "Barakaldo"} - covered
    # 2026 is a legacy feed with incomplete scope metadata. Its only remaining
    # 2026 holiday is explicitly restored from the official calendar above.
    if missing and year != 2026:
        raise RuntimeError(f"Missing official holiday coverage for {year}: " + ", ".join(sorted(missing)))
    validate_items(year, selected)
    return selected


def build(years: list[int], payloads: dict[int, str]) -> list[dict[str, object]]:
    all_items: list[dict[str, object]] = []
    report_lines = []
    for year in years:
        selected = build_year(year, payloads[year])
        all_items.extend(selected)
        scopes = sorted({scope for item in selected for scope in item["scopes"]}, key=norm)
        report_lines.append(
            f"Year: {year}\nSource events: {len(parse_events(payloads[year]))}\n"
            f"Published events after deduplication/corrections: {len(selected)}\n"
            f"Scopes: {', '.join(scopes)}"
        )
    all_items.sort(key=lambda item: (str(item["date"]), norm(str(item["title"]))))
    previous = set()
    if OUTPUT.exists():
        previous_events = parse_events(OUTPUT.read_text(encoding="utf-8"))
        for event in previous_events:
            match = re.match(r"^(\d{8})", event.get("DTSTART", ""))
            if match:
                previous.add((match.group(1), norm(unescape_ical(event.get("SUMMARY", ""))),
                              norm(unescape_ical(event.get("CATEGORIES", "")))))
    candidate = render_calendar(years[-1], all_items)
    current = set()
    for event in parse_events(candidate):
        match = re.match(r"^(\d{8})", event.get("DTSTART", ""))
        if match:
            current.add((match.group(1), norm(unescape_ical(event.get("SUMMARY", ""))),
                         norm(unescape_ical(event.get("CATEGORIES", "")))))
    changes = ["Changes versus previously published calendar:"]
    changes.extend(f"ADDED: {x}" for x in sorted(current - previous))
    changes.extend(f"REMOVED: {x}" for x in sorted(previous - current))
    if not (current - previous or previous - current):
        changes.append("No changes detected.")
    report_lines.append("\n".join(changes))

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    temporary = OUTPUT.with_suffix(OUTPUT.suffix + ".tmp")
    try:
        temporary.write_text(candidate, encoding="utf-8", newline="")
        generated_events = parse_events(temporary.read_text(encoding="utf-8"))
        if len(generated_events) != len(all_items):
            raise RuntimeError("Generated calendar event count does not match validated input")
        os.replace(temporary, OUTPUT)
        REPORT.write_text("\n\n".join(report_lines) + "\n", encoding="utf-8")
    finally:
        if temporary.exists():
            temporary.unlink()
    return all_items


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "--rolling":
        current_year = date.today().year
        years = [current_year]
        payloads = {current_year: fetch_source(current_year)}
        try:
            payloads[current_year + 1] = fetch_source(current_year + 1)
            years.append(current_year + 1)
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
            print(f"Next-year calendar not published/available yet; retaining current year only: {exc}")
    else:
        years = [int(value) for value in sys.argv[1:]] or [date.today().year + 1]
        payloads = {year: fetch_source(year) for year in years}
    selected = build(years, payloads)
    print(f"Built {OUTPUT}: {len(selected)} unique holiday entries across {len(years)} year(s)")


if __name__ == "__main__":
    main()
