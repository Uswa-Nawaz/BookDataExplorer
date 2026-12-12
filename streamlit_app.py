"""Book Data Explorer on the web. Run:  streamlit run streamlit_app.py

The page only handles the display. Searching and sorting are done by the same
code as the desktop app (the algorithms folder).
"""
import random

import streamlit as st

from algorithms.sorting import ALGORITHMS, HYBRID_THRESHOLD
from core.book import Book
from web.components import apply_styles, show_header, show_sort_player
from web.data_sources import (Source, SourceError, build_upload, fetch_topic,
                              guess_column, load_covers, load_library, read_table,
                              sample_csv)
from web.explore import show_explore
from web.sort_recorder import record_sort

LIBRARY, TOPIC, UPLOAD = "📚 My library", "🌍 Fetch by topic", "📎 Upload CSV"


# ---------- choosing the data ----------
def library_source():
    books = load_library()
    return Source("library", books, load_covers(), Book.column_names(),
                  f"{len(books):,} books collected from Open Library.")


def topic_source():
    """Ask for a topic and download it. Returns None until there are books."""
    with st.form("topic_form", border=False):
        left, middle, right = st.columns([3, 2, 1.2], vertical_alignment="bottom")
        topic = left.text_input("Topic", max_chars=60,
                                placeholder="For example: dragons, baking, space")
        count = middle.slider("How many books?", 100, 300, 100, step=50)
        submitted = right.form_submit_button("Fetch books", width="stretch")
    if submitted:
        try:
            with st.spinner(f"Asking Open Library for {count} books. This can "
                            "take up to a minute...", show_time=True):
                progress = st.progress(0.0, "Waiting for the first books...")
                st.session_state.topic = fetch_topic(
                    topic, count, lambda done: progress.progress(
                        done / count, f"Got {done} of {count} books"))
                progress.empty()
        except SourceError as error:
            progress.empty()
            st.session_state.topic = None
            st.warning(str(error), icon="🌧️")
    elif st.session_state.get("topic") is None:
        st.caption("🌍 The books come live from openlibrary.org.")
    return st.session_state.get("topic")


def upload_source():
    """Read an uploaded file and let the visitor match its columns to ours.
    Returns None until there are books."""
    left, right = st.columns([3, 1.2], vertical_alignment="center")
    file = left.file_uploader("Your CSV file (up to 5 MB)", type="csv")
    right.download_button("Download sample CSV", sample_csv(), "sample_books.csv",
                          "text/csv", width="stretch", on_click="ignore")
    if file is None:
        st.caption("📎 Only a title column is needed. The sample shows all the columns "
                   "you can use.")
        return None
    content = file.getvalue()
    try:
        headers, _ = read_table(content)
        mapping = []
        with st.expander("Match your columns", expanded=True):
            cells = st.columns(4)
            for index, name in enumerate(Book.column_names()):
                guess = guess_column(name, headers)
                position = cells[index % 4].selectbox(
                    name.capitalize() + (" (required)" if name == "title" else ""),
                    [None, *range(len(headers))], index=0 if guess is None else guess + 1,
                    format_func=lambda i: "Not used" if i is None else headers[i],
                    key=f"match_{name}_{file.file_id}")
                if position is not None:
                    mapping.append((name, position))
        if "title" not in dict(mapping):
            st.info("Choose which column holds the book titles.", icon="🌷")
            return None
        return build_upload(content, tuple(mapping))
    except SourceError as error:
        st.warning(str(error), icon="🌧️")
        return None


def choose_source():
    with st.container(border=True):
        choice = st.radio("Books to explore", [LIBRARY, TOPIC, UPLOAD], horizontal=True)
        source = {LIBRARY: library_source, TOPIC: topic_source,
                  UPLOAD: upload_source}[choice]()
        if source is not None:
            st.caption(f"🌸 {source.note}")
    return source


# ---------- Visualize ----------
MIN_BARS, MAX_BARS = 8, 30

VISUAL_NOTES = {
    "Counting Sort": "Counting Sort builds the sorted order in a separate list, so the "
                     "bars jump into place all at once at the end.",
    "Radix Sort": "Radix Sort builds each pass in a separate list, so the bars jump once "
                  "per digit (ones, tens, hundreds...).",
    "Bucket Sort": "Bucket Sort sorts small groups of books outside this list, so the bars "
                   "light up first and move when the groups are joined.",
}


def new_random_books():
    st.session_state.sample_seed = random.random()


def visual_note(algorithm_name, count, steps):
    """One helpful sentence about what the animation shows, or None."""
    if algorithm_name in VISUAL_NOTES:
        return VISUAL_NOTES[algorithm_name]
    if algorithm_name == "Hybrid Merge Sort" and count <= HYBRID_THRESHOLD:
        return (f"With {HYBRID_THRESHOLD} books or fewer, Hybrid Merge Sort is just "
                "Insertion Sort. Choose more books to see it merge.")
    if any(len(set(step.order)) < count for step in steps):
        return "A bar can appear twice for a moment while a book is being moved."
    return None


def show_visualize(source):
    columns = [name for name in Book.numeric_column_names() if name in source.columns]
    if not columns or len(source.books) < MIN_BARS:
        st.info(f"The animation needs at least {MIN_BARS} books with a year, pages or "
                "editions column.", icon="🌷")
        return

    with st.container(border=True):
        cells = st.columns([2, 1.3, 2, 1.7], vertical_alignment="bottom")
        algorithm_name = cells[0].selectbox("Sorting algorithm", list(ALGORITHMS))
        column = cells[1].selectbox("Sort by", columns, format_func=str.capitalize)
        largest = min(MAX_BARS, len(source.books))
        if largest > MIN_BARS:
            count = cells[2].slider("Number of books", MIN_BARS, largest,
                                    min(15, largest))
        else:
            count = largest
        cells[3].button("🎲 New random books", on_click=new_random_books, width="stretch")

    # The same seed gives the same books, so they only change with the button
    books = random.Random(st.session_state.sample_seed).sample(source.books, largest)[:count]
    try:
        steps = record_sort(algorithm_name, books, column)
    except ValueError as error:              # e.g. too large a range for counting sort
        st.warning(str(error), icon="🌼")
        return
    show_sort_player(books, column, steps)

    algorithm = ALGORITHMS[algorithm_name]
    stability = ("**Stable**: equal books keep their order" if algorithm.stable
                 else "**Not stable**: equal books may change order")
    st.markdown(f"**{algorithm.name}** · worst case "
                f"**{algorithm.complexity.replace('^2', '²')}** · {stability}")
    note = visual_note(algorithm_name, count, steps)
    st.caption("Taller bars have larger values. Heights show the order, not the exact "
               "size." + (f" {note}" if note else ""))


# ---------- the page ----------
def main():
    st.set_page_config(page_title="Book Data Explorer", page_icon="📚", layout="wide")
    st.session_state.setdefault("sample_seed", random.random())

    apply_styles()
    show_header(len(load_library()))
    source = choose_source()
    if source is None:
        return

    explore, visualize = st.tabs(["🔎 Explore", "🎀 Visualize"])
    with explore:
        show_explore(source)
    with visualize:
        show_visualize(source)


main()
