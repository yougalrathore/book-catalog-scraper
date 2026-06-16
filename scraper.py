import csv
import logging
import random
import time
from dataclasses import dataclass, fields
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from tqdm import tqdm

import config

# ── Setup ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

session = requests.Session()
session.headers.update(config.HEADERS)


# ── Data model ─────────────────────────────────────────────────────────────
@dataclass
class Book:
    title:    str
    price:    float | None
    rating:   int | None
    in_stock: bool
    url:      str


# ── HTTP ───────────────────────────────────────────────────────────────────
def fetch(url: str) -> BeautifulSoup | None:
    for attempt in range(config.RETRIES):
        try:
            r = session.get(url, timeout=10)
            if r.status_code == 200:
                return BeautifulSoup(r.text, "html.parser")
        except requests.RequestException:
            pass
        time.sleep(2 ** attempt)
    log.warning("Failed after %d retries: %s", config.RETRIES, url)
    return None


# ── Parsing ────────────────────────────────────────────────────────────────
def parse_price(raw: str) -> float | None:
    cleaned = raw.encode("ascii", errors="ignore").decode().replace("£", "").strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_book(card) -> Book:
    title_tag  = card.select_one("h3 a")
    price_tag  = card.select_one("p.price_color")
    rating_tag = card.select_one("p.star-rating")
    stock_tag  = card.select_one("p.availability")

    rating_word = next(
        (c for c in (rating_tag.get("class", []) if rating_tag else [])
         if c in config.RATING_MAP), None
    )

    return Book(
        title    = title_tag["title"] if title_tag else "",
        price    = parse_price(price_tag.get_text()) if price_tag else None,
        rating   = config.RATING_MAP.get(rating_word),
        in_stock = "in stock" in (stock_tag.get_text(strip=True).lower() if stock_tag else ""),
        url      = urljoin("http://books.toscrape.com/catalogue/", title_tag["href"])
                   if title_tag else "",
    )


def parse_page(soup) -> list[Book]:
    return [parse_book(card) for card in soup.select("article.product_pod")]


def next_page_url(soup, current: str) -> str | None:
    btn = soup.select_one("li.next a")
    if not btn:
        return None
    return urljoin(current.rsplit("/", 1)[0] + "/", btn["href"])


def total_pages(soup) -> int:
    tag = soup.select_one("li.current")
    if tag:
        try:
            return int(tag.get_text(strip=True).split()[-1])
        except (ValueError, IndexError):
            pass
    return 1


# ── Crawl ──────────────────────────────────────────────────────────────────
def crawl() -> list[Book]:
    url  = config.START_URL
    soup = fetch(url)
    if not soup:
        log.error("Could not reach start URL.")
        return []

    pages = total_pages(soup)
    log.info("Found %d pages — starting crawl…", pages)

    all_books: list[Book] = []

    with tqdm(total=pages, desc="Pages", unit="pg") as bar:
        while url and soup:
            all_books.extend(parse_page(soup))
            bar.update(1)
            bar.set_postfix(books=len(all_books))

            next_url = next_page_url(soup, url)
            if next_url:
                time.sleep(random.uniform(*config.DELAY))
                soup = fetch(next_url)
                url  = next_url
            else:
                break

    return all_books


# ── Export ─────────────────────────────────────────────────────────────────
def export_csv(books: list[Book]) -> Path:
    Path(config.OUTPUT_DIR).mkdir(exist_ok=True)
    path = Path(config.OUTPUT_DIR) / f"books_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[field.name for field in fields(Book)])
        writer.writeheader()
        for book in books:
            writer.writerow(book.__dict__)

    return path


# ── Summary ────────────────────────────────────────────────────────────────
def print_summary(books: list[Book], path: Path) -> None:
    prices  = [b.price  for b in books if b.price]
    ratings = [b.rating for b in books if b.rating]

    print(f"\n{'━' * 40}")
    print(f"  Total books   : {len(books):,}")
    print(f"  In stock      : {sum(b.in_stock for b in books):,}")
    print(f"  Price range   : £{min(prices):.2f} – £{max(prices):.2f}")
    print(f"  Avg price     : £{sum(prices)/len(prices):.2f}")
    print(f"  Avg rating    : {sum(ratings)/len(ratings):.2f} / 5")
    print(f"  Saved to      : {path}")
    print(f"{'━' * 40}\n")


# ── Entry point ────────────────────────────────────────────────────────────
if __name__ == "__main__":
    books = crawl()

    if books:
        path = export_csv(books)
        print_summary(books, path)