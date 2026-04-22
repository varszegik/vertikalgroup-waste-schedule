#!/usr/bin/env python3
"""
One-off scraper to build the city -> PDF URL mapping for cities.json.
Run annually when new PDFs are published.

Requirements: pip install requests beautifulsoup4
Usage: python3 scripts/scrape_vertikal_cities.py [--year 2026]
"""

import argparse
import json
import re
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://ugyfelszolgalat-vertikalgroup.hu"
LISTING_URL = f"{BASE_URL}/lakossagi-ugyfelek"
REPO_ROOT = Path(__file__).parent.parent
CITIES_FILE = REPO_ROOT / "cities.json"


def slugify(name: str) -> str:
    accents = str.maketrans("áéíóöőúüűÁÉÍÓÖŐÚÜŰ", "aeiooouuuAEIOOOUUU")
    slug = name.lower().translate(accents)
    slug = re.sub(r"[^a-z0-9]+", "-", slug).strip("-")
    return slug


def get_city_slugs(year: int) -> list[tuple[str, str]]:
    cities = []
    page = 1
    while True:
        print(f"  Fetching listing page {page}...", flush=True)
        resp = requests.get(LISTING_URL, params={"page": page}, timeout=10)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        posts = soup.select(".ba-blog-post")
        if not posts:
            print(f"  No more cities found at page {page}, stopping.")
            break
        for post in posts:
            link = post.select_one(".ba-blog-post-title a")
            if link:
                cities.append((link.get_text(strip=True), BASE_URL + link["href"]))
        print(f"  Page {page}: {len(posts)} cities (total so far: {len(cities)})")
        page += 1
        time.sleep(0.3)
    return cities


def get_pdf_url(city_url: str, year: int) -> str | None:
    resp = requests.get(city_url, timeout=10)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    for a in soup.select(f'a[href*="hulladeknaptar{year}"]'):
        href = a["href"]
        return href if href.startswith("http") else BASE_URL + href
    return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--year", type=int, default=2026)
    args = parser.parse_args()
    year = args.year

    print(f"=== Scraping city list for {year} ===")
    cities = get_city_slugs(year)
    print(f"\nFound {len(cities)} cities total. Fetching PDF URLs...\n")

    cities_data = json.loads(CITIES_FILE.read_text()) if CITIES_FILE.exists() else {}
    year_data: dict[str, dict] = {}
    missing: list[str] = []

    for i, (name, url) in enumerate(cities, 1):
        pdf_url = get_pdf_url(url, year)
        if pdf_url:
            year_data[name] = {"slug": slugify(name), "pdf_url": pdf_url}
            print(f"[{i:3}/{len(cities)}] ✓ {name}")
        else:
            missing.append(name)
            print(f"[{i:3}/{len(cities)}] ✗ {name} — no PDF found")
        time.sleep(0.3)

    cities_data[str(year)] = year_data
    CITIES_FILE.write_text(json.dumps(cities_data, ensure_ascii=False, indent=2))
    print(f"\n✓ Written to {CITIES_FILE} ({len(year_data)} cities)")

    if missing:
        print(f"\n✗ No {year} PDF found for {len(missing)} cities: {missing}")


if __name__ == "__main__":
    main()
