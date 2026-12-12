#!/usr/bin/env python3
"""Inspect the official Euskadi work-calendar iCalendar feed."""
from __future__ import annotations

import json
import re
import sys
import urllib.request
from collections import Counter
from datetime import date

BASE_URL = (
    "https://opendata.euskadi.eus/contenidos/ds_eventos/"
    "calendario_laboral_{year}/opendata/calendario_laboral_{year}.ics"
)
TARGETS = ("Bilbao", "Barakaldo", "Bizkaia", "CAE", "EAE", "Todos/denak")


def unfold_ical(text: str) -> list[str]:
    lines: list[str] = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line.startswith((" ", "\t")) and lines:
            lines[-1] += line[1:]
        else:
            lines.append(line)
    return lines


def unescape(value: str) -> str:
    return (value.replace("\\n", "\n").replace("\\N", "\n")
            .replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\"))


def parse_description(value: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in value.splitlines():
        if ":" in line:
            key, val = line.split(":", 1)
            result[key.strip().casefold()] = val.strip()
    return result


def inspect(year: int) -> dict:
    url = BASE_URL.format(year=year)
    request = urllib.request.Request(
        url, headers={"User-Agent": "festivos-bizkaia/0.1 (+https://github.com/mochilooo/festivos-bizkaia)"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = response.read().decode("utf-8-sig")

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
            key = key.split(";", 1)[0].upper()
            current.setdefault(key, unescape(value))

    if not events:
        raise RuntimeError(f"No VEVENT records found in official source: {url}")

    parsed = []
    for event in events:
        item = dict(event)
        item["scope"] = parse_description(event.get("DESCRIPTION", ""))
        parsed.append(item)

    municipalities = Counter(
        item["scope"].get("municipio", "(sin municipio)") for item in parsed
    )
    territories = Counter(
        item["scope"].get("territorio", "(sin territorio)") for item in parsed
    )
    target_events = [
        {
            "date": item.get("DTSTART"),
            "summary": item.get("SUMMARY", "").strip(),
            "municipio": item["scope"].get("municipio"),
            "territorio": item["scope"].get("territorio"),
            "description": item.get("DESCRIPTION", ""),
            "categories": item.get("CATEGORIES", ""),
        }
        for item in parsed
        if any(
            target.casefold() in (
                item.get("SUMMARY", "") + " " + item.get("DESCRIPTION", "")
                + " " + item.get("CATEGORIES", "")
            ).casefold()
            for target in TARGETS
        )
    ]

    return {
        "year": year,
        "source": url,
        "events": len(parsed),
        "fields": dict(sorted(Counter(key for event in parsed for key in event).items())),
        "municipality_counts": dict(sorted(municipalities.items())),
        "territory_counts": dict(sorted(territories.items())),
        "target_events": target_events,
        "event_samples": [
            {
                "date": item.get("DTSTART"),
                "summary": item.get("SUMMARY", "").strip(),
                "scope": item["scope"],
            }
            for item in parsed[:5]
        ],
    }


def main() -> None:
    years = [int(value) for value in sys.argv[1:]] or [date.today().year + 1]
    print(json.dumps([inspect(year) for year in years], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
