"""Book Data Explorer on the web. Run:  streamlit run streamlit_app.py

The page only handles the display. Searching and sorting are done by the same
code as the desktop app (the algorithms folder).
"""
import streamlit as st

from core.book import Book
from web.benchmark import show_benchmark
from web.components import apply_styles, show_header, show_heading
from web.data_sources import (Source, SourceError, build_upload, fetch_topic,
                              guess_column, load_covers, load_library, read_table,
                              sample_csv)
from web.explore import show_explore
from web.visualize import show_visualize

LIBRARY, TOPIC, UPLOAD = "My library", "Fetch by topic", "Upload CSV"


# ---------- choosing the data ----------
def library_source():
    books = load_library()
    return Source("library", books, load_covers(), Book.column_names(), "")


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
            st.warning(str(error))
    elif st.session_state.get("topic") is None:
        st.caption("The books come live from openlibrary.org.")
    return st.session_state.get("topic")


def upload_source():
    """Read an uploaded file and let the visitor match its columns to ours.
    Returns None until there are books."""
    left, right = st.columns([3, 1.2], vertical_alignment="center")
    file = left.file_uploader("Your CSV file (up to 5 MB)", type="csv")
    right.download_button("Download sample CSV", sample_csv(), "sample_books.csv",
                          "text/csv", width="stretch", on_click="ignore")
    if file is None:
        st.caption("Only a title column is needed. The sample shows all the columns "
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
            st.info("Choose which column holds the book titles.")
            return None
        return build_upload(content, tuple(mapping))
    except SourceError as error:
        st.warning(str(error))
        return None


def choose_source():
    with st.container(key="box_source"):
        show_heading("Choose your books")
        choice = st.segmented_control("Choose your books", [LIBRARY, TOPIC, UPLOAD],
                                      default=LIBRARY, required=True, key="source_choice",
                                      label_visibility="collapsed")
        source = {LIBRARY: library_source, TOPIC: topic_source,
                  UPLOAD: upload_source}[choice]()
        if source is not None and source.note:
            st.caption(source.note)
    return source


# ---------- the page ----------
def main():
    st.set_page_config(page_title="Book Data Explorer", page_icon=":material/menu_book:", layout="wide")

    apply_styles()
    show_header(len(load_library()))
    source = choose_source()
    if source is None:
        return

    explore, visualize, benchmark = st.tabs(["Explore", "Visualize", "Benchmark"])
    with explore:
        show_explore(source)
    with visualize:
        show_visualize(source)
    with benchmark:
        show_benchmark(source)


main()
