#!/usr/bin/env python3
"""Inspect the official Euskadi work-calendar iCalendar feed before filtering it.

This deliberately does not publish a calendar. We first verify the source schema
and the locality metadata so that Bilbao and Barakaldo events are not guessed.
"""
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


def inspect(year: int) -> dict:
    url = BASE_URL.format(year=year)
    request = urllib.request.Request(
        url, headers={"User-Agent": "festivos-bizkaia/0.1 (+https://github.com/mochilooo/festivos-bizkaia)"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = response.read().decode("utf-8-sig")

    lines = unfold_ical(payload)
    events: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    for line in lines:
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

    fields = Counter(key for event in events for key in event)
    location_values = Counter(event.get("LOCATION", "(sin LOCATION)") for event in events)
    summary_samples = sorted({event.get("SUMMARY", "(sin SUMMARY)") for event in events})

    return {
        "year": year,
        "source": url,
        "events": len(events),
        "fields": dict(sorted(fields.items())),
        "location_samples": location_values.most_common(30),
        "summary_samples": summary_samples[:80],
        "event_samples": events[:5],
    }


def main() -> None:
    years = [int(value) for value in sys.argv[1:]] or [date.today().year + 1]
    reports = [inspect(year) for year in years]
    print(json.dumps(reports, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
