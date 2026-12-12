"""The visual pieces of the website: header, headings, result tiles, the three
ways to show books, and the sorting animation. The styles are in styles.css."""
import json
from html import escape
from pathlib import Path

import streamlit as st

GITHUB_URL = "https://github.com/Uswa-Nawaz"
LINKEDIN_URL = "https://www.linkedin.com/in/uswa-nawaz-1920293b1"
STYLES_PATH = Path(__file__).with_name("styles.css")
PLAYER_PATH = Path(__file__).with_name("sort_player.html")
COVER_URL = "https://covers.openlibrary.org/b/id/{}-{}.jpg?default=false"
TABLE_ROWS_VISIBLE = 15      # a longer table scrolls inside its own frame

# Table column widths in pixels, chosen so that all columns fit on a laptop
TABLE_WIDTHS = {"title": 270, "author": 170, "genre": 110, "publisher": 190,
                "language": 85, "year": 65, "pages": 70, "editions": 80}


def apply_styles():
    st.html(f"<style>{STYLES_PATH.read_text(encoding='utf-8')}</style>")


def show_header(book_count):
    st.markdown(
        '<div class="app-header"><div>'
        '<h1 class="app-title">Book Data Explorer</h1>'
        f'<div class="app-tagline">Search and sort {book_count:,} books with '
        'algorithms written by hand</div></div>'
        '<div class="app-author"><span>Made by Uswa Nawaz</span>'
        f'<a href="{GITHUB_URL}">GitHub</a><a href="{LINKEDIN_URL}">LinkedIn</a>'
        '</div></div>', unsafe_allow_html=True)


def show_heading(text):
    """A section heading."""
    st.html(f'<h2 class="section">{escape(text)}</h2>')


def show_chips(chips):
    """A row of small tiles. chips = [(label, value), ...]"""
    st.html('<div class="chips">' + "".join(
        f'<div class="chip"><b>{escape(value)}</b><span>{escape(label)}</span></div>'
        for label, value in chips) + "</div>")


# ---------------------------------------------------------------------------
# Books. All text is escaped because titles come from outside.
# ---------------------------------------------------------------------------
def show_book_cards(books, covers, columns):
    st.html('<div class="cards">'
            + "".join(_card(book, covers, columns) for book in books) + "</div>")


def show_book_list(books, covers, columns):
    """Compact rows: small cover, title, author, year."""
    st.html('<div class="rows">'
            + "".join(_row(book, covers, columns) for book in books) + "</div>")


def show_book_table(books, columns, first_number):
    """A table of the given columns. first_number = the row number of the first book."""
    rows = [{"#": number, **{name.capitalize(): book.get(name) for name in columns}}
            for number, book in enumerate(books, start=first_number)]
    config = {name.capitalize(): st.column_config.Column(width=TABLE_WIDTHS[name])
              for name in columns}
    config["#"] = st.column_config.NumberColumn(width=60, format="localized")
    if "year" in columns:                       # 2009, not 2,009
        config["Year"] = st.column_config.NumberColumn(width=TABLE_WIDTHS["year"],
                                                       format="%d")
    st.dataframe(rows, hide_index=True, column_config=config,
                 height=35 * min(len(rows), TABLE_ROWS_VISIBLE) + 38)


def _cover(book, covers, size):
    """The cover picture. The title's first letter sits behind it, so it shows
    while the picture loads or if there is none. size = "S" or "M"."""
    cover_id = str(covers.get((book.title, book.author), ""))
    # A background picture, not an <img>: if it fails to load, nothing is drawn
    # over the letter (an <img> would show a broken-picture icon)
    image = (f'<span class="picture" style="background-image: '
             f'url({COVER_URL.format(cover_id, size)})"></span>'
             if cover_id.isdigit() else "")
    letter = next((c for c in book.title if c.isalnum()), "?").upper()
    return (f'<div class="cover tint{len(book.title) % 3}">'
            f'<span aria-hidden="true">{escape(letter)}</span>{image}</div>')


def _row(book, covers, columns):
    author = (f'<div class="row-author">{escape(book.author)}</div>'
              if "author" in columns else "")
    year = f'<div class="row-year">{book.year}</div>' if "year" in columns else ""
    return (f'<div class="row">{_cover(book, covers, "S")}<div class="row-text">'
            f'<div class="row-title" title="{escape(book.title)}">{escape(book.title)}</div>'
            f'{author}</div>{year}</div>')


def _card(book, covers, columns):
    author = (f'<div class="card-author">{escape(book.author)}</div>'
              if "author" in columns else "")
    genre = (f'<span class="genre">{escape(book.genre)}</span>'
             if "genre" in columns and book.genre else "")
    facts = []
    if "year" in columns:
        facts.append(str(book.year))
    if "pages" in columns:
        facts.append(f"{book.pages:,} pages")
    if "editions" in columns:
        facts.append(f"{book.editions:,} edition{'' if book.editions == 1 else 's'}")
    return (f'<div class="card">{_cover(book, covers, "M")}<div class="card-body">'
            f'<div class="card-title" title="{escape(book.title)}">{escape(book.title)}</div>'
            f'{author}{genre}<div class="card-facts">{" · ".join(facts)}</div>'
            '</div></div>')


# ---------------------------------------------------------------------------
# The sorting animation
# ---------------------------------------------------------------------------
def show_sort_player(books, column, steps):
    """The animated bars. steps = the list returned by record_sort."""
    # Bars are as tall as their rank: with real sizes, one huge value would
    # make all the other bars too small to see
    values = sorted({book.get(column) for book in books})
    data = {
        "books": [{"title": book.title, "value": book.get(column),
                   "height": round(8 + 78 * (values.index(book.get(column)) + 1)
                                   / len(values), 1)}
                  for book in books],
        "steps": [[step.kind, step.order, step.active, step.comparisons, step.swaps]
                  for step in steps],
    }
    # "<" is escaped so that a title from an uploaded file cannot end the script
    text = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    page = PLAYER_PATH.read_text(encoding="utf-8").replace("/*DATA*/null", text)
    st.iframe(page, height=525, alt="Sorting animation")
