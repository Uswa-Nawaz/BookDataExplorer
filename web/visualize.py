"""The Visualize tab: watch an algorithm sort a few random books step by step."""
import random

import streamlit as st

from algorithms.sorting import ALGORITHMS, HYBRID_THRESHOLD
from core.book import Book
from web.components import show_heading, show_sort_player
from web.sort_recorder import record_sort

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
                "editions column.")
        return

    with st.container(key="box_visualize"):
        show_heading("Watch a sort, step by step")
        cells = st.columns([2, 1.3, 2, 1.7], vertical_alignment="bottom")
        algorithm_name = cells[0].selectbox("Sorting algorithm", list(ALGORITHMS))
        column = cells[1].selectbox("Sort by", columns, format_func=str.capitalize)
        largest = min(MAX_BARS, len(source.books))
        if largest > MIN_BARS:
            count = cells[2].slider("Number of books", MIN_BARS, largest,
                                    min(15, largest))
        else:
            count = largest
        cells[3].button("New random books", on_click=new_random_books, width="stretch")

    st.session_state.setdefault("sample_seed", random.random())
    # The same seed gives the same books, so they only change with the button
    books = random.Random(st.session_state.sample_seed).sample(source.books, largest)[:count]
    try:
        steps = record_sort(algorithm_name, books, column)
    except ValueError as error:              # e.g. too large a range for counting sort
        st.warning(str(error))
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
