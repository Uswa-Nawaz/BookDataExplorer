"""Book Data Explorer on the web. Run:  streamlit run streamlit_app.py

The page only handles the display. Searching and sorting are done by the same
code as the desktop app (the algorithms folder).
"""
import streamlit as st

from algorithms.composite import build_composite, run_composite_search
from algorithms.searching import (SEARCH_ALGORITHMS, can_search, make_condition,
                                  operators_for, run_search)
from core.book import Book
from web.components import (apply_styles, show_book_cards, show_header,
                            show_result_chips)
from web.data_sources import load_covers, load_library, sorted_by

CARDS_PER_PAGE = 12
ROW_WIDTHS = [1.1, 0.9, 1.7, 2, 3, 0.7]      # the columns of one condition row


# ---------- Explore: the condition rows ----------
def add_condition():
    st.session_state.next_row += 1
    st.session_state.rows.append(st.session_state.next_row)


def remove_condition(row):
    st.session_state.rows.remove(row)


def show_condition_row(row, is_first):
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
    column = cells[2].selectbox("Column", Book.column_names(), key=f"column{row}",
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


def show_pages(books, covers):
    """Book cards, 12 at a time, with previous / next buttons."""
    last_page = max(0, (len(books) - 1) // CARDS_PER_PAGE)
    page = min(st.session_state.page, last_page)
    start = page * CARDS_PER_PAGE
    show_book_cards(books[start:start + CARDS_PER_PAGE], covers)
    if last_page == 0:
        return

    left, middle, right = st.columns([1, 2, 1], vertical_alignment="center")
    left.button("← Previous", disabled=page == 0, width="stretch",
                on_click=change_page, args=(-1,))
    middle.markdown(f"Page {page + 1:,} of {last_page + 1:,}", text_alignment="center")
    right.button("Next →", disabled=page == last_page, width="stretch",
                 on_click=change_page, args=(1,))


def show_explore(books, source_name, covers):
    with st.container(border=True):
        rows = st.session_state.rows
        conditions = [show_condition_row(row, row == rows[0]) for row in rows]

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
    query = (source_name, conditions, algorithm)
    if st.session_state.get("query") != query:
        st.session_state.query = query
        st.session_state.page = 0

    if len(conditions) == 1 and not conditions[0][4].strip():
        st.caption("🌸 Showing all the books. Type a value above to search.")
        show_pages(books, covers)
        return
    try:
        result = search(books, source_name, conditions, algorithm)
    except ValueError as error:
        st.warning(str(error), icon="🌼")
        return

    show_result_chips(result, len(books))
    if algorithm and SEARCH_ALGORITHMS[algorithm].needs_sorted:
        st.caption(f"Binary search needs sorted books, so they were first sorted by "
                   f"{conditions[0][2]} with Merge Sort (not counted in the time).")
    if result.matches:
        show_pages(result.matches, covers)
    else:
        st.info("No books match. Try a different value.", icon="🫧")


# ---------- the page ----------
def main():
    st.set_page_config(page_title="Book Data Explorer", page_icon="📚", layout="wide")
    st.session_state.setdefault("rows", [0])       # one ID per condition row
    st.session_state.setdefault("next_row", 0)
    st.session_state.setdefault("page", 0)

    apply_styles()
    books = load_library()
    covers = load_covers()
    show_header(len(books))

    explore, = st.tabs(["🔎 Explore"])
    with explore:
        show_explore(books, "library", covers)


main()
