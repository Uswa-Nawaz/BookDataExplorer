"""The visual pieces of the website: styles, header, result chips, book cards."""
import json
from html import escape
from pathlib import Path

import streamlit as st

GITHUB_URL = "https://github.com/Uswa-Nawaz"
LINKEDIN_URL = "https://www.linkedin.com/in/uswa-nawaz-1920293b1"
PLAYER_PATH = Path(__file__).with_name("sort_player.html")
COVER_URL = "https://covers.openlibrary.org/b/id/{}-M.jpg?default=false"

CSS = """
<style>
.block-container { max-width: 1180px; padding-top: 4.75rem; }
.stButton button, .stDownloadButton button, .stFormSubmitButton button { background: #FFD9E6; border-color: #F7C3D6; font-weight: 700; }
.stButton button:hover:enabled, .stDownloadButton button:hover:enabled,
.stFormSubmitButton button:hover:enabled { background: #FFC7DA; color: #4A3B52; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * {
  color: #6F5D78 !important; opacity: 1; }

.app-header { display: flex; flex-wrap: wrap; gap: 1rem; align-items: center;
  justify-content: space-between; margin-bottom: 1rem; padding: 1.4rem 1.8rem; border-radius: 28px;
  background: linear-gradient(110deg, #FFDCE8 0%, #E9DDFB 55%, #D5F3E6 100%); }
.app-header .app-title { font-size: 2rem; font-weight: 800; line-height: 1.2; }
.app-header .app-tagline { margin-top: .25rem; }
.app-header .app-author { font-weight: 700; text-align: right; }
.app-header a { display: inline-block; margin: .4rem 0 0 .4rem; padding: .2rem .9rem;
  border-radius: 99px; background: #FFFFFFCC; color: #4A3B52 !important;
  text-decoration: none; font-weight: 700; }
.app-header a:hover { background: #FFFFFF; }

.chips { display: flex; flex-wrap: wrap; gap: .6rem; }
.chip { padding: .45rem 1rem; border-radius: 18px; background: #F1E9FC; }
.chip:nth-child(3n+2) { background: #FFE6EF; }
.chip:nth-child(3n) { background: #DFF6EC; }
.chip b { display: block; font-size: 1.05rem; }
.chip span { font-size: .8rem; }

.cards { display: grid; gap: 1.1rem;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); }
.card { display: flex; flex-direction: column; overflow: hidden; border-radius: 22px;
  background: #FFFFFF; border: 1px solid #F1E4F5;
  box-shadow: 0 4px 14px #B79BD022; }
.cover { position: relative; height: 230px; display: grid; place-items: center;
  font-size: 3.4rem; }
.cover img { position: absolute; inset: 0; width: 100%; height: 100%;
  object-fit: contain; padding: 12px; box-sizing: border-box; }
.tint0 { background: #FFE6EF; } .tint1 { background: #EEE5FC; } .tint2 { background: #DDF5EA; }
.card-body { padding: .9rem 1rem 1.1rem; }
.card-title { font-weight: 800; line-height: 1.3; display: -webkit-box;
  -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.card-author { margin: .2rem 0 .6rem; overflow: hidden; text-overflow: ellipsis;
  white-space: nowrap; }
.genre { display: inline-block; padding: .1rem .7rem; border-radius: 99px;
  background: #F1E9FC; font-size: .8rem; font-weight: 700; }
.card-facts { margin-top: .55rem; font-size: .82rem; }
</style>
"""


def apply_styles():
    st.html(CSS)


def show_header(book_count):
    st.markdown(
        '<div class="app-header"><div>'
        '<div class="app-title">📚 Book Data Explorer</div>'
        f'<div class="app-tagline">Search and sort {book_count:,} books with '
        'algorithms written by hand</div></div>'
        '<div class="app-author">Made by Uswa Nawaz 🌷<br>'
        f'<a href="{GITHUB_URL}">GitHub</a><a href="{LINKEDIN_URL}">LinkedIn</a>'
        '</div></div>', unsafe_allow_html=True)


def show_chips(chips):
    """A row of small tiles. chips = [(label, value), ...]"""
    st.html('<div class="chips">' + "".join(
        f'<div class="chip"><b>{escape(value)}</b><span>{escape(label)}</span></div>'
        for label, value in chips) + "</div>")


def show_book_table(books, columns, first_number):
    """A table of the given columns. first_number = the row number of the first book."""
    rows = [{"#": number, **{name.capitalize(): book.get(name) for name in columns}}
            for number, book in enumerate(books, start=first_number)]
    config = {"#": st.column_config.NumberColumn(width=60, format="localized"),
              "Title": st.column_config.TextColumn(width="large"),
              "Year": st.column_config.NumberColumn(format="%d")}
    st.dataframe(rows, hide_index=True, height="content", column_config=config)


def show_book_cards(books, covers, columns):
    """A grid of book cards that shows only the given columns. All text is
    escaped because titles come from outside."""
    st.html('<div class="cards">'
            + "".join(_card(book, covers, columns) for book in books) + "</div>")


def _card(book, covers, columns):
    cover_id = str(covers.get((book.title, book.author), ""))
    # The emoji sits behind the picture, so it shows if there is no cover
    image = (f'<img src="{COVER_URL.format(cover_id)}" alt="" loading="lazy">'
             if cover_id.isdigit() else "")
    tint = len(book.title) % 3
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
    return (f'<div class="card"><div class="cover tint{tint}">📖{image}</div>'
            '<div class="card-body">'
            f'<div class="card-title" title="{escape(book.title)}">{escape(book.title)}</div>'
            f'{author}{genre}<div class="card-facts">{" · ".join(facts)}</div>'
            '</div></div>')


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
