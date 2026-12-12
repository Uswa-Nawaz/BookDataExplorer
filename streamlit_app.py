"""Book Data Explorer on the web. Run:  streamlit run streamlit_app.py

The page only handles the display. Searching and sorting are done by the same
code as the desktop app (the algorithms folder).
"""
import random

import streamlit as st

from algorithms.composite import build_composite, run_composite_search
from algorithms.searching import (SEARCH_ALGORITHMS, can_search, make_condition,
                                  operators_for, run_search)
from algorithms.sorting import ALGORITHMS, HYBRID_THRESHOLD
from core.book import Book
from web.components import (apply_styles, show_book_cards, show_header,
                            show_result_chips, show_sort_player)
from web.data_sources import (Source, SourceError, build_upload, fetch_topic,
                              guess_column, load_covers, load_library, read_table,
                              sample_csv, sorted_by)
from web.sort_recorder import record_sort

LIBRARY, TOPIC, UPLOAD = "📚 My library", "🌍 Fetch by topic", "📎 Upload CSV"

CARDS_PER_PAGE = 12
ROW_WIDTHS = [1.1, 0.9, 1.7, 2, 3, 0.7]      # the columns of one condition row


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


# ---------- Explore: the condition rows ----------
def add_condition():
    st.session_state.next_row += 1
    st.session_state.rows.append(st.session_state.next_row)


def remove_condition(row):
    st.session_state.rows.remove(row)


def show_condition_row(row, is_first, columns):
    """Draw one condition. Returns (connector, negated, column, operator, text),
    the format build_composite expects."""
    labels = "visible" if is_first else "collapsed"
    cells = st.columns(ROW_WIDTHS, vertical_alignment="bottom")
    if is_first:
        connector = None
        cells[0].markdown("**Where**")
    else:
        connector = cells[0].selectbox("Connector", ["AND", "OR"],
                                       key=f"connector{row}",
                                       label_visibility="collapsed")
    negated = cells[1].checkbox("NOT", key=f"not{row}")
    column = cells[2].selectbox("Column", columns, key=f"column{row}",
                                format_func=str.capitalize, label_visibility=labels)
    operator = cells[3].selectbox("Filter", operators_for(column),
                                  key=f"operator{row}_{column}",
                                  label_visibility=labels)
    text = cells[4].text_input("Value", key=f"value{row}",
                               placeholder="Type a value, then press Enter",
                               label_visibility=labels)
    if not is_first:
        cells[5].button("✕", key=f"remove{row}", help="Remove this condition",
                        on_click=remove_condition, args=(row,))
    return connector, negated, column, operator, text


# ---------- Explore: searching ----------
def search(books, source_name, conditions, algorithm):
    """Run the search with our own algorithms. Raises ValueError with a
    readable message if a condition is not valid."""
    if algorithm is None:                          # several conditions, or NOT
        return run_composite_search(books, build_composite(conditions))
    _, _, column, operator, text = conditions[0]
    condition = make_condition(column, operator, text)
    if SEARCH_ALGORITHMS[algorithm].needs_sorted:
        books = sorted_by(source_name, column, books)
    return run_search(algorithm, books, condition)


def change_page(step):
    st.session_state.page += step


def show_pages(books, source):
    """Book cards, 12 at a time, with previous / next buttons."""
    last_page = max(0, (len(books) - 1) // CARDS_PER_PAGE)
    page = min(st.session_state.page, last_page)
    start = page * CARDS_PER_PAGE
    show_book_cards(books[start:start + CARDS_PER_PAGE], source.covers, source.columns)
    if last_page == 0:
        return

    left, middle, right = st.columns([1, 2, 1], vertical_alignment="center")
    left.button("← Previous", disabled=page == 0, width="stretch",
                on_click=change_page, args=(-1,))
    middle.markdown(f"Page {page + 1:,} of {last_page + 1:,}", text_alignment="center")
    right.button("Next →", disabled=page == last_page, width="stretch",
                 on_click=change_page, args=(1,))


def show_explore(source):
    books = source.books
    if st.session_state.get("source_name") != source.name:
        # Different books: start again with one empty condition
        st.session_state.source_name = source.name
        st.session_state.next_row += 1
        st.session_state.rows = [st.session_state.next_row]

    with st.container(border=True):
        rows = st.session_state.rows
        conditions = [show_condition_row(row, row == rows[0], source.columns)
                      for row in rows]

        left, right = st.columns([1, 2], vertical_alignment="bottom")
        left.button("＋ Add condition", on_click=add_condition)
        if len(conditions) == 1 and not conditions[0][1]:
            operator = conditions[0][3]
            algorithm = right.selectbox(
                "Algorithm", [name for name in SEARCH_ALGORITHMS
                              if can_search(name, operator)])
        else:
            algorithm = None
            right.caption("AND is applied before OR. NOT reverses a condition. "
                          "Every book is checked in turn.")

    # A new search starts again from the first page
    query = (source.name, conditions, algorithm)
    if st.session_state.get("query") != query:
        st.session_state.query = query
        st.session_state.page = 0

    if len(conditions) == 1 and not conditions[0][4].strip():
        st.caption("Showing all the books. Type a value above to search.")
        show_pages(books, source)
        return
    try:
        result = search(books, source.name, conditions, algorithm)
    except ValueError as error:
        st.warning(str(error), icon="🌼")
        return

    show_result_chips(result, len(books))
    if algorithm and SEARCH_ALGORITHMS[algorithm].needs_sorted:
        st.caption(f"Binary search needs sorted books, so they were first sorted by "
                   f"{conditions[0][2]} with Merge Sort (not counted in the time).")
    if result.matches:
        show_pages(result.matches, source)
    else:
        st.info("No books match. Try a different value.", icon="🫧")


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
    st.session_state.setdefault("rows", [0])       # one ID per condition row
    st.session_state.setdefault("next_row", 0)
    st.session_state.setdefault("page", 0)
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
