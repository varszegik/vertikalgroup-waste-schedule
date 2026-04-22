#!/usr/bin/env python3
"""
Parses waste collection PDFs for all cities in cities.json and writes
preparsed schedules to schedules/{year}/{slug}.ics.

Run annually after scrape_vertikal_cities.py has updated cities.json.

Requirements: pip install requests pdfplumber icalendar
Usage: python3 scripts/parse_schedules.py [--year 2026]
"""

import argparse
import json
import re
import time
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pdfplumber
import requests
from icalendar import Calendar, Event

REPO_ROOT = Path(__file__).parent.parent
CITIES_FILE = REPO_ROOT / "cities.json"
SCHEDULES_DIR = REPO_ROOT / "schedules"

_MONTH_MAP = {
    "január": 1, "február": 2, "március": 3, "április": 4,
    "május": 5, "június": 6, "július": 7, "augusztus": 8,
    "szeptember": 9, "október": 10, "november": 11, "december": 12,
}

_WASTE_TYPES = {
    "szelekt": "Szelektív hulladékgyűjtés",
    "zöld": "Zöldhulladék gyűjtés",
    "zoldhull": "Zöldhulladék gyűjtés",
}

_VEGYES_SUMMARY = "Vegyes hulladékgyűjtés"


def parse_days(cell: str) -> list[int]:
    if not cell or cell.strip() in ("-", ""):
        return []
    nums = re.findall(r"\d+", cell)
    return [int(n) for n in nums if 1 <= int(n) <= 31]


def detect_waste_type(row: list[str | None]) -> str | None:
    for cell in row:
        if not cell:
            continue
        lower = cell.lower()
        for keyword, waste_type in _WASTE_TYPES.items():
            if keyword in lower:
                return waste_type
    return None


def parse_table(table: list[list[str | None]], year: int) -> list[tuple[date, str]]:
    entries = []
    month_columns: dict[int, int] = {}
    header_row_idx = None

    for i, row in enumerate(table):
        cells = [c.strip().lower() if c else "" for c in row]
        for j, cell in enumerate(cells):
            if cell in _MONTH_MAP:
                month_columns[j] = _MONTH_MAP[cell]
                header_row_idx = i

    if not month_columns:
        return entries

    for row in table[header_row_idx + 1:]:
        if not row:
            continue
        waste_type = detect_waste_type(row)
        if not waste_type:
            continue
        for col_idx, month_num in month_columns.items():
            if col_idx >= len(row):
                continue
            for day in parse_days(row[col_idx] or ""):
                try:
                    entries.append((date(year, month_num, day), waste_type))
                except ValueError:
                    pass

    return entries


_DAY_MAP = {
    "hétfő": 0,
    "kedd": 1,
    "szerda": 2,
    "csütörtök": 3,
    "péntek": 4,
    "szombat": 5,
    "vasárnap": 6,
}


def parse_vegyes(text: str, year: int) -> list[tuple[date, str]]:
    match = re.search(r"vegyes hulladékgyűjtési nap[:\s]+(\S+)", text, re.IGNORECASE)
    if not match:
        return []
    day_name = match.group(1).strip(".,").lower()
    weekday = _DAY_MAP.get(day_name)
    if weekday is None:
        return []
    entries = []
    d = date(year, 1, 1)
    d += timedelta(days=(weekday - d.weekday()) % 7)
    while d.year == year:
        entries.append((d, _VEGYES_SUMMARY))
        d += timedelta(weeks=1)
    return entries


def parse_pdf(pdf_bytes: bytes, year: int) -> list[tuple[date, str]]:
    entries = []
    with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            for table in page.extract_tables():
                entries.extend(parse_table(table, year))
            text = page.extract_text() or ""
            entries.extend(parse_vegyes(text, year))
    return sorted(entries, key=lambda e: e[0])


def build_ics(city_name: str, entries: list[tuple[date, str]]) -> bytes:
    cal = Calendar()
    cal.add("prodid", "-//vertikalgroup-waste-schedule//HU")
    cal.add("version", "2.0")
    cal.add("x-wr-calname", f"Hulladékgyűjtés – {city_name}")

    for d, summary in entries:
        event = Event()
        event.add("summary", summary)
        event.add("dtstart", d)
        event.add("dtend", d)
        event.add("uid", str(uuid4()))
        cal.add_component(event)

    return cal.to_ical()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--year", type=int, default=date.today().year)
    parser.add_argument("--city", type=str, default=None, help="Only parse this slug")
    args = parser.parse_args()
    year = args.year

    cities_data = json.loads(CITIES_FILE.read_text())
    year_cities = cities_data.get(str(year))
    if not year_cities:
        print(f"No cities found for year {year} in cities.json")
        return

    output_dir = SCHEDULES_DIR / str(year)
    output_dir.mkdir(parents=True, exist_ok=True)

    items = year_cities.items()
    if args.city:
        items = [(n, m) for n, m in items if m["slug"] == args.city]

    total = len(list(items))
    items = year_cities.items() if not args.city else [(n, m) for n, m in year_cities.items() if m["slug"] == args.city]

    errors = []
    for i, (city_name, meta) in enumerate(items, 1):
        slug = meta["slug"]
        pdf_url = meta["pdf_url"]
        print(f"[{i:3}/{total}] {city_name}...", end=" ", flush=True)

        try:
            resp = requests.get(pdf_url, timeout=30)
            resp.raise_for_status()
            entries = parse_pdf(resp.content, year)
            ics_bytes = build_ics(city_name, entries)

            out_file = output_dir / f"{slug}.ics"
            out_file.write_bytes(ics_bytes)
            print(f"✓ {len(entries)} entries")
        except Exception as e:
            errors.append(city_name)
            print(f"✗ ERROR: {e}")

        time.sleep(0.3)

    print(f"\nDone. {total - len(errors)}/{total} cities written to {output_dir}")
    if errors:
        print(f"Failed: {errors}")


if __name__ == "__main__":
    main()
