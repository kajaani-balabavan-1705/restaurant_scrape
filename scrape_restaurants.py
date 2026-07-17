#!/usr/bin/env python3
"""Scrape restaurant listings from srilanka.travel/restaurants (pages 1-113)."""

import argparse
import csv
import re
import time
import urllib.parse

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://www.srilanka.travel"
LISTING_URL = BASE_URL + "/restaurants"
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    )
}

FIELDS = [
    "Name",
    "Grade",
    "Address",
    "Local Authority",
    "Email",
    "District",
    "Telephone",
    "Fax",
    "Web",
    "Validity status of licence",
    "Latitude",
    "Longitude",
    "Google Maps URL",
    "Site Map URL",
]


def fetch_page(session, page, retries=3):
    params = {} if page == 1 else {"page": page}
    for attempt in range(1, retries + 1):
        try:
            resp = session.get(LISTING_URL, params=params, headers=HEADERS, timeout=30)
            resp.raise_for_status()
            return resp.text
        except requests.RequestException as exc:
            if attempt == retries:
                raise
            print(f"  page {page}: attempt {attempt} failed ({exc}), retrying...")
            time.sleep(2 * attempt)


def parse_map_link(href):
    """href looks like: map.php?latitude=6.87&longitude=79.85&box_title=...&content=..."""
    if not href:
        return None, None, None
    query = href.split("?", 1)[1] if "?" in href else ""
    qs = urllib.parse.parse_qs(query)
    lat = qs.get("latitude", [None])[0]
    lon = qs.get("longitude", [None])[0]
    site_map_url = urllib.parse.urljoin(BASE_URL + "/", href)
    return lat, lon, site_map_url


def parse_restaurants(html):
    soup = BeautifulSoup(html, "lxml")
    rows = []
    for block in soup.select("div.restaurants-inner"):
        name_tag = block.select_one("div.rname h4")
        name = name_tag.get_text(strip=True) if name_tag else ""
        if not name:
            continue

        data = {field: "" for field in FIELDS}
        data["Name"] = name

        for row in block.select("div.rname div.row"):
            label_tag = row.select_one("div.span1 p")
            value_tag = row.select_one("div.span5 p")
            if not label_tag or not value_tag:
                continue
            label = label_tag.get_text(strip=True).rstrip(":")
            value = " ".join(value_tag.get_text(separator=" ", strip=True).split())
            if label in ("Grade", "Address", "Local Authority", "Email", "District", "Telephone", "Fax", "Web"):
                data[label] = value
            elif label.lower().startswith("validity status of licence"):
                data["Validity status of licence"] = value

        map_link = block.select_one("a.open-map")
        lat, lon, site_map_url = parse_map_link(map_link.get("href") if map_link else None)
        data["Latitude"] = lat or ""
        data["Longitude"] = lon or ""
        data["Site Map URL"] = site_map_url or ""
        data["Google Maps URL"] = (
            f"https://www.google.com/maps/search/?api=1&query={lat},{lon}" if lat and lon else ""
        )

        rows.append(data)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--end", type=int, default=113)
    parser.add_argument("--out", default="restaurants.csv")
    parser.add_argument("--delay", type=float, default=1.0, help="seconds between requests")
    args = parser.parse_args()

    session = requests.Session()
    all_rows = []

    for page in range(args.start, args.end + 1):
        print(f"Fetching page {page}/{args.end}...")
        html = fetch_page(session, page)
        rows = parse_restaurants(html)
        print(f"  -> {len(rows)} restaurants")
        all_rows.extend(rows)
        time.sleep(args.delay)

    with open(args.out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(all_rows)

    print(f"\nDone. Wrote {len(all_rows)} restaurants to {args.out}")


if __name__ == "__main__":
    main()
