"""Loads the books shown on the website: our own library, a topic from Open
Library, or an uploaded CSV file. Results are cached by Streamlit, so the same
file or web page is not loaded twice."""
import csv
import hashlib
import io
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import requests
import streamlit as st

from algorithms.sorting import run_sort
from core.book import Book
from core.dataset import Dataset
from scraper.open_library_source import PAGE_SIZE, OpenLibrarySource

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
BOOKS_PATH = DATA_DIR / "books.csv"
COVERS_PATH = DATA_DIR / "covers.csv"

TOPIC_TIME_LIMIT = 60       # seconds before we stop waiting for Open Library
TOPIC_MAX_PAGES = 6         # result pages to look through for one topic
MAX_UPLOAD_ROWS = 15000
LARGEST_NUMBER = 10 ** 9    # anything bigger in an uploaded file is a typing mistake


@dataclass
class Source:
    """The books a visitor is exploring."""
    name: str            # unique; used as the cache key
    books: list
    covers: dict         # {(title, author): cover ID}
    columns: list        # the Book columns that hold real data
    note: str            # one line that describes the data, or ""


class SourceError(Exception):
    """Something went wrong; the text is written for the visitor."""


@st.cache_resource(show_spinner="Opening the library...")
def load_library():
    """The default data: every book in data/books.csv."""
    dataset = Dataset()
    dataset.load_csv(str(BOOKS_PATH))
    return dataset.get_all()


def load_covers():
    """{(title, author): cover ID}. Empty if the covers file does not exist."""
    if not COVERS_PATH.exists():
        return {}
    return _read_covers(COVERS_PATH.stat().st_mtime)


@st.cache_resource(show_spinner=False, max_entries=1)
def _read_covers(modified_time):
    """modified_time makes the cache reload when the file changes."""
    with open(COVERS_PATH, newline="", encoding="utf-8") as file:
        return {(row["title"], row["author"]): row["cover_id"]
                for row in csv.DictReader(file)}


@st.cache_resource(show_spinner="Sorting the shelves...", max_entries=32)
def sorted_by(source_name, column, _books):
    """The books sorted by one column with our own Merge Sort (binary search
    needs this). _books is not part of the cache key; source_name stands for it."""
    return run_sort("Merge Sort", _books, column).sorted_books


# ---------------------------------------------------------------------------
# Fetch by topic
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner=False, ttl="1d", max_entries=200)
def _topic_page(topic, page, _seconds):
    """One page of a topic as [(Open Library key, Book, cover ID)], using the
    desktop app's scraper. Gives up after _seconds. Failures are not cached."""
    source = OpenLibrarySource()
    pool = ThreadPoolExecutor(max_workers=1)
    try:
        docs = pool.submit(source._request, topic, page).result(timeout=_seconds)
    finally:
        pool.shutdown(wait=False)
    if not docs:
        # Open Library sometimes sends an empty reply when it is busy, so do
        # not remember it: the visitor can simply try again
        raise EmptyReply
    found = []
    for doc in docs:
        book = source._to_book(doc, topic)
        if book is not None:                       # None = incomplete data
            found.append((doc.get("key"), book, doc.get("cover_i")))
    return found


class EmptyReply(Exception):
    """Open Library answered, but with no books."""


def fetch_topic(topic, count, on_progress):
    """Download up to `count` books about a topic. Calls on_progress(books so
    far) after each page. Raises SourceError if nothing could be downloaded."""
    topic = " ".join(topic.replace('"', " ").replace("\\", " ").split())
    if not topic:
        raise SourceError("Type a topic first, for example: dragons.")

    books, covers, seen = [], {}, set()
    problem = None
    deadline = time.monotonic() + TOPIC_TIME_LIMIT
    for page in range(1, TOPIC_MAX_PAGES + 1):
        try:
            found = _topic_page(topic, page, max(1, deadline - time.monotonic()))
        except EmptyReply:
            problem = "empty"
            break
        except (TimeoutError, requests.Timeout):
            problem = "slow"
            break
        except (requests.RequestException, ValueError):
            problem = "down"
            break
        for key, book, cover_id in found:
            if key in seen or len(books) == count:
                continue
            seen.add(key)
            books.append(book)
            if cover_id:
                covers[(book.title, book.author)] = cover_id
        on_progress(len(books))
        if len(books) == count:
            break

    if not books:
        raise SourceError({
            "slow": "Open Library is very slow right now, so I stopped waiting. "
                    "Please try again in a minute.",
            "down": "Open Library can't be reached right now. Please try again "
                    "in a few minutes.",
            "empty": f"Open Library sent back no books about “{topic}”. Check the "
                     "spelling or try a broader topic. If it looks right, the "
                     "site may be busy, so try again in a minute.",
        }.get(problem, f"The books about “{topic}” have missing details, "
                       "so none can be shown. Try a broader topic."))

    note = f"{len(books):,} book{'' if len(books) == 1 else 's'} about “{topic}” from Open Library."
    if len(books) < count:
        note += (f" You asked for {count}, but "
                 + ("Open Library stopped answering partway."
                    if problem in ("slow", "down") else "no more complete ones came back."))
    return Source(f"topic:{uuid.uuid4()}", books, covers, Book.column_names(), note)


# ---------------------------------------------------------------------------
# Download CSV
# ---------------------------------------------------------------------------
def books_to_csv(books, columns):
    """The books as the contents of a CSV file."""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(columns)
    for book in books:
        writer.writerow([book.get(name) for name in columns])
    return output.getvalue().encode("utf-8-sig")     # so Excel shows accents correctly


# ---------------------------------------------------------------------------
# Upload CSV
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def sample_csv():
    """A small example file that shows visitors the format."""
    return books_to_csv(load_library()[:10], Book.column_names())


@st.cache_resource(show_spinner="Reading your file...", ttl="1h", max_entries=10)
def read_table(content):
    """Split an uploaded file into (headers, rows). Raises SourceError with a
    readable message if it is not a usable CSV file."""
    if b"\0" in content:
        raise SourceError("This doesn't look like a CSV file. If it came from Excel, "
                          "use File > Save As > CSV first.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1252", errors="replace")      # older Excel files
    if not text.strip():
        raise SourceError("This file is empty.")

    first_line = text.lstrip().splitlines()[0]
    delimiter = max(",;\t", key=first_line.count)               # Excel may use ; or tab
    try:
        rows = [row for row in csv.reader(io.StringIO(text, newline=""),
                                          delimiter=delimiter)
                if any(cell.strip() for cell in row)]
    except csv.Error as error:
        raise SourceError(f"This file could not be read as CSV ({error}).")
    if len(rows) < 2:
        raise SourceError("This file needs a header row and at least one book below it.")
    headers = [cell.strip() or f"(column {number})"
               for number, cell in enumerate(rows[0], start=1)]
    return headers, rows[1:]


def guess_column(name, headers):
    """Position of the header with the same name as a Book column, or None."""
    lowered = [header.lower() for header in headers]
    return lowered.index(name) if name in lowered else None


def _whole_number(text):
    """'352', '1,200' and '352.0' are fine; raises ValueError for anything else."""
    number = float(text.replace(",", ""))
    if not abs(number) <= LARGEST_NUMBER or number != int(number):
        raise ValueError(text)
    return str(int(number))


@st.cache_resource(show_spinner="Building your books...", ttl="1h", max_entries=10)
def build_upload(content, mapping):
    """Turn an uploaded file into a Source. mapping = ((Book column, position
    in the file), ...) for the columns the visitor matched."""
    _, rows = read_table(content)
    numeric = Book.numeric_column_names()
    books, skipped = [], 0
    for row in rows[:MAX_UPLOAD_ROWS]:
        # Columns that were not matched get an empty value and stay hidden
        data = {name: "0" if name in numeric else "" for name in Book.column_names()}
        try:
            for name, position in mapping:
                cell = row[position].strip()
                data[name] = _whole_number(cell) if name in numeric else cell
            if not data["title"]:
                raise ValueError("no title")
            books.append(Book.from_dict(data))
        except (ValueError, IndexError):
            skipped += 1

    if not books:
        raise SourceError("None of the rows could be used. Every book needs a title, and "
                          "year, pages and editions must be whole numbers. "
                          "Check the columns you matched, or leave one out.")
    note = f"{len(books):,} book{'' if len(books) == 1 else 's'} from your file."
    if skipped:
        note += (f" {skipped:,} row{'s were' if skipped > 1 else ' was'} skipped "
                 "(no title, or a number that isn't a whole number).")
    if len(rows) > MAX_UPLOAD_ROWS:
        note += f" Only the first {MAX_UPLOAD_ROWS:,} rows are used."
    name = hashlib.sha256(content + repr(mapping).encode()).hexdigest()
    return Source(f"upload:{name}", books, {}, [name for name, _ in mapping], note)
