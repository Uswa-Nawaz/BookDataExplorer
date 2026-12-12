"""The Explore tab: the Search panel, the Sort panel and the books they find.

Searching and sorting are done by the project's own code (the algorithms
folder). This file only asks for the settings and shows the result.
"""
import uuid
from dataclasses import dataclass

import streamlit as st

from algorithms.composite import build_composite, run_composite_search
from algorithms.metrics import SortResult
from algorithms.searching import (SEARCH_ALGORITHMS, can_search, make_condition,
                                  operators_for, run_search)
from algorithms.sorting import describe_levels
from web.components import (show_book_cards, show_book_list, show_book_table,
                            show_chips, show_heading)
from web.data_sources import books_to_csv, sorted_by
from web.sorting_rules import (SLOW_CAP, available_algorithms, slow_reason,
                               sort_books)

SEARCH, SORT = "Search", "Sort"
CARDS, LIST, TABLE = "Cards", "List", "Table"
DEFAULT_VIEWS = {SEARCH: CARDS, SORT: TABLE}      # on phones it is always LIST
PAGE_SIZES = [12, 25, 50, 100]
CONDITION_WIDTHS = [1.1, 0.9, 1.7, 2, 3, 0.7]     # the columns of one condition row
LEVEL_WIDTHS = [1, 2, 2, 1, 2.5]                  # the columns of one sort level


@dataclass
class SortedBooks:
    """The last sort a visitor ran."""
    id: str
    result: SortResult
    description: str     # what was sorted and how
    warning: str         # why not all the books were sorted, or ""


def new_row():
    """A new ID for a condition row or a sort level."""
    st.session_state.next_row = st.session_state.get("next_row", 0) + 1
    return st.session_state.next_row


def add_row(rows_name):
    st.session_state[rows_name].append(new_row())


def remove_row(rows_name, row):
    st.session_state[rows_name].remove(row)


def clear_search():
    st.session_state.condition_rows = [new_row()]
    st.session_state.matches = None


def reset_sort():
    st.session_state.sort_rows = [new_row()]
    st.session_state.sorted = None


def show_explore(source):
    if st.session_state.get("source_name") != source.name:
        st.session_state.source_name = source.name      # different books: start again
        clear_search()
        reset_sort()

    panel = st.segmented_control("Search or sort", [SEARCH, SORT], default=SEARCH,
                                 required=True, key="panel",
                                 label_visibility="collapsed")
    if panel == SEARCH:
        show_search(source)
    else:
        show_sort(source)


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------
def show_condition_row(row, is_first, columns):
    """Draw one condition. Returns (connector, negated, column, operator, text),
    the format build_composite expects."""
    labels = "visible" if is_first else "collapsed"
    with st.container(key=f"line_condition_{'first' if is_first else 'next'}{row}"):
        cells = st.columns(CONDITION_WIDTHS, vertical_alignment="bottom")
    if is_first:
        connector = None
        cells[0].markdown("**Where**")
    else:
        connector = cells[0].selectbox("Connector", ["AND", "OR"], key=f"connector{row}",
                                       label_visibility="collapsed", persist_state="page")
    negated = cells[1].checkbox("NOT", key=f"not{row}", persist_state="page")
    column = cells[2].selectbox("Column", columns, key=f"column{row}",
                                format_func=str.capitalize, label_visibility=labels,
                                persist_state="page")
    operator = cells[3].selectbox("Filter", operators_for(column),
                                  key=f"operator{row}_{column}",
                                  label_visibility=labels, persist_state="page")
    text = cells[4].text_input("Value", key=f"value{row}",
                               placeholder="Type a value, then press Enter",
                               label_visibility=labels, persist_state="page")
    if not is_first:
        cells[5].button("", icon=":material/close:", key=f"remove{row}",
                        help="Remove this condition",
                        on_click=remove_row, args=("condition_rows", row))
    return connector, negated, column, operator, text


def run_conditions(source, conditions, algorithm):
    """Run the search with our own algorithms. Raises ValueError with a
    readable message if a condition is not valid."""
    if algorithm is None:                          # several conditions, or NOT
        return run_composite_search(source.books, build_composite(conditions))
    _, _, column, operator, text = conditions[0]
    condition = make_condition(column, operator, text)
    books = source.books
    if SEARCH_ALGORITHMS[algorithm].needs_sorted:
        books = sorted_by(source.name, column, books)
    return run_search(algorithm, books, condition)


def show_search(source):
    with st.container(key="box_search"):
        rows = st.session_state.condition_rows
        conditions = [show_condition_row(row, row == rows[0], source.columns)
                      for row in rows]

        right, actions = st.columns([3, 2.4], vertical_alignment="bottom")
        with actions.container(key="line_search"):
            left, middle = st.columns([1.4, 1])
        left.button("Add condition", on_click=add_row, args=("condition_rows",),
                    width="stretch")
        middle.button("Clear", key="clear_search", on_click=clear_search, width="stretch")
        if len(conditions) == 1 and not conditions[0][1]:
            operator = conditions[0][3]
            algorithm = right.selectbox(
                "Algorithm", [name for name in SEARCH_ALGORITHMS
                              if can_search(name, operator)],
                key=f"search_algorithm_{operator}", persist_state="page")
        else:
            algorithm = None
            right.caption("AND is applied before OR. NOT reverses a condition. "
                          "Every book is checked in turn.")

    st.session_state.matches = None
    if len(conditions) == 1 and not conditions[0][4].strip():
        show_list_heading(f"All {len(source.books):,} books", source.books, source,
                          "books.csv")
        show_books(source.books, source, SEARCH, source.name)
        return
    try:
        result = run_conditions(source, conditions, algorithm)
    except ValueError as error:
        st.warning(str(error))
        return

    st.session_state.matches = result.matches          # the Sort panel can use these
    show_list_heading("Search results", result.matches, source, "search_results.csv")
    show_chips([
        ("matches", f"{len(result.matches):,} of {len(source.books):,}"),
        ("comparisons", f"{result.comparisons:,}"),
        ("time", f"{result.time_ms:,.3f} ms"),
        ("algorithm", result.algorithm),
        ("complexity", result.complexity),
    ])
    if algorithm and SEARCH_ALGORITHMS[algorithm].needs_sorted:
        st.caption(f"Binary search needs sorted books, so they were first sorted by "
                   f"{conditions[0][2]} with Merge Sort (not counted in the time).")
    if result.matches:
        show_books(result.matches, source, SEARCH, (source.name, conditions, algorithm))
    else:
        st.info("No books match. Try a different value.")


# ---------------------------------------------------------------------------
# Sort
# ---------------------------------------------------------------------------
def show_level_row(row, position, columns):
    """Draw one sort level. Returns (column, descending)."""
    labels = "visible" if position == 0 else "collapsed"
    with st.container(key=f"line_level_{'first' if position == 0 else 'next'}{row}"):
        cells = st.columns(LEVEL_WIDTHS, vertical_alignment="bottom")
    cells[0].markdown("**Sort by**" if position == 0 else "**Then by**")
    column = cells[1].selectbox("Column", columns, index=min(position, len(columns) - 1),
                                key=f"sort_column{row}", format_func=str.capitalize,
                                label_visibility=labels, persist_state="page")
    order = cells[2].selectbox("Order", ["Ascending", "Descending"],
                               key=f"sort_order{row}", label_visibility=labels,
                               persist_state="page")
    if position > 0:
        cells[3].button("", icon=":material/close:", key=f"remove_level{row}",
                        help="Remove this level",
                        on_click=remove_row, args=("sort_rows", row))
    return column, order == "Descending"


def run_sort_request(algorithm_name, books, levels, books_name):
    """Sort the books, or the first 2,000 if this sort would be too slow."""
    reason = slow_reason(algorithm_name, books, levels)
    warning = ""
    if reason:
        warning = (f"Only the first {SLOW_CAP:,} of {len(books):,} books were sorted. "
                   f"{reason}")
        books = books[:SLOW_CAP]
    result = sort_books(algorithm_name, books, levels)
    return SortedBooks(str(uuid.uuid4()), result,
                       f"{len(books):,} {books_name}, sorted by {describe_levels(levels)}.",
                       warning)


def show_sort(source):
    matches = st.session_state.matches
    with st.container(key="box_sort"):
        rows = st.session_state.sort_rows
        levels = [show_level_row(row, position, source.columns)
                  for position, row in enumerate(rows)]

        with st.container(key="line_sort_options"):
            left, right = st.columns(2)
        algorithm_name = left.selectbox("Algorithm", available_algorithms(levels),
                                        key="sort_algorithm", persist_state="page")
        scopes = {f"All {len(source.books):,} books": source.books}
        if matches:
            scopes[f"{len(matches):,} search results"] = matches
        scope = right.selectbox("Books to sort", list(scopes),
                                help="Search first to sort only the books you found.")

        with st.container(key="line_sort_buttons"):
            sort_cell, add_cell, reset_cell = st.columns(3)
        sort_clicked = sort_cell.button("Sort", key="run_sort", type="primary",
                                        width="stretch")
        add_cell.button("Add level", on_click=add_row, args=("sort_rows",),
                        disabled=len(rows) >= len(source.columns), width="stretch")
        reset_cell.button("Reset order", on_click=reset_sort, width="stretch")

    if sort_clicked:
        columns = [column for column, _ in levels]
        if len(set(columns)) < len(columns):
            st.warning("Each column can be used only once.")
        else:
            try:
                with st.spinner(f"Running {algorithm_name}..."):
                    st.session_state.sorted = run_sort_request(
                        algorithm_name, scopes[scope], levels,
                        "books" if scope.startswith("All") else "search results")
            except ValueError as error:      # e.g. too large a range for counting sort
                st.warning(str(error))

    latest = st.session_state.sorted
    if latest is None:
        show_list_heading("Original order", source.books, source, "books.csv")
        show_books(source.books, source, SORT, source.name)
        return

    result = latest.result
    show_list_heading("Sorted books", result.sorted_books, source, "sorted_books.csv")
    if latest.warning:
        st.warning(latest.warning)
    show_chips([
        ("time", f"{result.time_ms:,.2f} ms"),
        ("comparisons", f"{result.comparisons:,}"),
        ("swaps", f"{result.swaps:,}"),
        ("stability", "Stable" if result.stable else "Not stable"),
        ("algorithm", result.algorithm),
        ("worst case", result.complexity.replace("^2", "²")),
    ])
    st.caption(latest.description)
    show_books(result.sorted_books, source, SORT, latest.id)


# ---------------------------------------------------------------------------
# The books: heading, download button, view switch, pages
# ---------------------------------------------------------------------------
def on_phone():
    """Phones name themselves in the browser details they send."""
    return "Mobi" in st.context.headers.get("User-Agent", "")


def remember(setting, widget_key):
    """Keep a choice for both panels, for as long as the page is open."""
    st.session_state[setting] = st.session_state[widget_key]


def go_to(first_key, first):
    st.session_state[first_key] = first


def show_list_heading(text, books, source, file_name):
    """The heading of a list of books, with its download button."""
    with st.container(key="line_heading"):
        left, right = st.columns([4, 1], vertical_alignment="center")
    with left:
        show_heading(text)
    if books:
        right.download_button("Download CSV", lambda: books_to_csv(books, source.columns),
                              file_name, "text/csv", key="download", on_click="ignore",
                              width="stretch", help=f"All {len(books):,} books in this list")


def show_books(books, source, panel, list_id):
    """Show the books one page at a time. list_id identifies this list of
    books: a different list starts again from its first page."""
    # We remember the first book on the page, not the page number, so changing
    # the page size keeps the visitor in the same place
    first_key = f"first_{panel}"
    if st.session_state.get(f"list_{panel}") != list_id:
        st.session_state[f"list_{panel}"] = list_id
        st.session_state[first_key] = 0

    view, size = show_view_controls(panel)
    page = st.session_state[first_key] // size
    last_page = (len(books) - 1) // size
    shown = books[page * size:(page + 1) * size]

    if view == TABLE:
        show_book_table(shown, source.columns, page * size + 1)
        st.caption("Clicking a column heading only reorders this page. To sort all the "
                   "books with a real algorithm, use Sort.")
    elif view == LIST:
        show_book_list(shown, source.covers, source.columns)
    else:
        show_book_cards(shown, source.covers, source.columns)

    if last_page > 0:
        with st.container(key="line_pages"):
            left, middle, right = st.columns([1, 1.4, 1], vertical_alignment="center")
        left.button("Previous", key=f"previous_{panel}", disabled=page == 0,
                    width="stretch", on_click=go_to, args=(first_key, (page - 1) * size))
        middle.markdown(f"Page {page + 1:,} of {last_page + 1:,}", text_alignment="center")
        right.button("Next", key=f"next_{panel}", disabled=page == last_page,
                     width="stretch", on_click=go_to, args=(first_key, (page + 1) * size))


def show_view_controls(panel):
    """The view switch and the page size. Returns (view, page size)."""
    view_key, size_key = f"view_{panel}", f"size_{panel}"
    default_view = LIST if on_phone() else DEFAULT_VIEWS[panel]
    st.session_state[view_key] = st.session_state.get("view", default_view)
    st.session_state[size_key] = st.session_state.get("page_size", PAGE_SIZES[0])

    with st.container(key="line_view"):
        left, right = st.columns([4, 1], vertical_alignment="center")
    view = left.segmented_control("View", [CARDS, LIST, TABLE], key=view_key,
                                  required=True, on_change=remember,
                                  args=("view", view_key), label_visibility="collapsed")
    size = right.selectbox("Books per page", PAGE_SIZES, key=size_key,
                           format_func=lambda number: f"{number} per page",
                           on_change=remember, args=("page_size", size_key),
                           label_visibility="collapsed")
    return view, size
