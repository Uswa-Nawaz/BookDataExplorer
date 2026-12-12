"""Loads the books shown on the website. Results are cached by Streamlit, so
the files are read once and shared by all visitors."""
import csv
from pathlib import Path

import streamlit as st

from algorithms.sorting import run_sort
from core.dataset import Dataset

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
BOOKS_PATH = DATA_DIR / "books.csv"
COVERS_PATH = DATA_DIR / "covers.csv"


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
