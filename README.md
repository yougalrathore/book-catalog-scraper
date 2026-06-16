# Book Catalog Scraper

Scrapes 1,000 books from [books.toscrape.com](http://books.toscrape.com) — title, price, rating, stock status.

## Run
```bash
pip install -r requirements.txt
python scraper.py
```

## Output — `output/books_YYYYMMDD.csv`
| title | price | rating | in_stock | url |
|---|---|---|---|---|
| A Light in the Attic | 51.77 | 3 | True | http://... |
| Tipping the Velvet | 53.74 | 1 | True | http://... |
| ... 1000 rows | | | | |

## Stack
`Python` · `requests` · `BeautifulSoup4` · `tqdm` 