"""One-time script: finds Open Library cover IDs for the books in data/books.csv
and saves them to data/covers.csv.

Run from the project folder:  python tools/fetch_covers.py

It saves after every page, so nothing is lost if it stops halfway. Running it
again continues with the books that still have no cover.
"""
import csv
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))            # so the project's own modules are found

import requests

from core.dataset import Dataset
from scraper.open_library_source import SUBJECTS, OpenLibrarySource

BOOKS_PATH = ROOT / "data" / "books.csv"
COVERS_PATH = ROOT / "data" / "covers.csv"
MAX_PAGES = 8          # result pages to look through per genre
PAUSE = 1.0            # seconds between requests (be polite)
EMPTY_RETRIES = 3      # extra tries when a page comes back empty


def load_covers():
    """Return {(title, author): cover_id} from an earlier run, if any."""
    if not COVERS_PATH.exists():
        return {}
    with open(COVERS_PATH, newline="", encoding="utf-8") as file:
        return {(row["title"], row["author"]): row["cover_id"]
                for row in csv.DictReader(file)}


def save_covers(covers):
    """Write to a temporary file first, so a crash cannot damage the real one."""
    temporary = COVERS_PATH.with_suffix(".tmp")
    with open(temporary, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["title", "author", "cover_id"])
        for (title, author), cover_id in covers.items():
            writer.writerow([title, author, cover_id])
    os.replace(temporary, COVERS_PATH)


def request_page(source, subject, page):
    """Get one page. Open Library sometimes sends an empty page when it is
    busy, so an empty one is tried again before we believe it."""
    docs = source._request(subject, page)
    for _ in range(EMPTY_RETRIES):
        if docs:
            break
        time.sleep(5)
        docs = source._request(subject, page)
    return docs


def main():
    dataset = Dataset()
    dataset.load_csv(str(BOOKS_PATH))
    books = dataset.get_all()
    wanted = {(book.title, book.author) for book in books}
    covers = load_covers()
    source = OpenLibrarySource()

    for subject in SUBJECTS:
        missing = {(b.title, b.author) for b in books if b.genre == subject}
        missing -= covers.keys()
        for page in range(1, MAX_PAGES + 1):
            if not missing:
                break
            try:
                docs = request_page(source, subject, page)
            except (requests.RequestException, ValueError) as error:
                print(f"{subject} page {page}: failed ({error}), next genre")
                break
            if not docs:
                break
            for doc in docs:
                if not (doc.get("title") and doc.get("author_name")):
                    continue
                key = (doc["title"].strip(), doc["author_name"][0])
                missing.discard(key)                 # found, with or without a cover
                if key in wanted and doc.get("cover_i"):
                    covers[key] = doc["cover_i"]
            save_covers(covers)
            time.sleep(PAUSE)
        print(f"{subject}: {len(covers)} covers so far, "
              f"{len(missing)} books of this genre not found", flush=True)

    with_cover = sum((b.title, b.author) in covers for b in books)
    print(f"DONE: {with_cover} of {len(books)} books have a cover")


if __name__ == "__main__":
    main()
