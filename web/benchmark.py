"""The Benchmark tab: run several sorting algorithms on the same books and
compare their times."""
import math
import time

import altair as alt
import pandas as pd
import streamlit as st

from algorithms.sorting import run_sort
from web.components import show_chips, show_heading
from web.explore import on_phone
from web.sorting_rules import ALWAYS_SLOW, SLOW_CAP, available_algorithms, slow_reason

BOOK_COUNTS = (100, 500, 1000, 2000, 5000, 10000, 15000)
MESSAGE_PAUSE = 0.15     # seconds to send the progress message before the timer starts
BAR, FASTEST_BAR, FASTEST_ROW = "#CDBDF0", "#E58FB1", "#FFE6EF"
INK, GRID = "#4A3B52", "#EFE8F5"


def count_choices(total):
    """The sizes to choose from, ending with all the books."""
    return [count for count in BOOK_COUNTS if count < total] + [total]


def join_names(names):
    """['A', 'B', 'C'] -> 'A, B and C'"""
    return " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def limit_message(algorithm_names, books, column):
    """Why this comparison has to use fewer books, or None if it does not.
    One slow algorithm limits all of them, so that the comparison stays fair."""
    reasons = {}
    for name in algorithm_names:
        reason = slow_reason(name, books, [(column, False)])
        if reason:
            reasons[name] = reason
    if not reasons:
        return None
    always_slow = [name for name in reasons if name in ALWAYS_SLOW]
    sentences = [reason for name, reason in reasons.items() if name not in ALWAYS_SLOW]
    if len(always_slow) == 1:
        sentences.insert(0, reasons[always_slow[0]])
    elif always_slow:
        sentences.insert(0, f"{join_names(always_slow)} are O(n²): twice as many books "
                            "take about four times as long.")
    return (f"This comparison uses the first {SLOW_CAP:,} books, the same ones for every "
            f"algorithm. {' '.join(sentences)} To compare on {len(books):,} books, "
            f"deselect {join_names(list(reasons))}.")


def run_benchmark(algorithm_names, books, column):
    """Sort the same books with each algorithm. Returns (table, problems), with
    the fastest algorithm first in the table."""
    rows, problems = [], []
    progress = st.progress(0.0)
    for index, name in enumerate(algorithm_names):
        progress.progress(index / len(algorithm_names),
                          f"Running {name} ({index + 1} of {len(algorithm_names)})")
        time.sleep(MESSAGE_PAUSE)
        try:
            result = run_sort(name, books, column)
        except ValueError as error:          # e.g. too large a range for counting sort
            problems.append(f"{error}, so it was left out.")
            continue
        rows.append({"Algorithm": name, "Time (ms)": result.time_ms,
                     "Comparisons": result.comparisons, "Swaps": result.swaps,
                     "Big-O (worst)": result.complexity.replace("^2", "²"),
                     "Stable": "Yes" if result.stable else "No"})
    progress.empty()
    rows.sort(key=lambda row: row["Time (ms)"])
    return pd.DataFrame(rows), problems


# ---------- showing the results ----------
def time_text(milliseconds):
    if milliseconds >= 100:
        return f"{milliseconds:,.0f} ms"
    return f"{milliseconds:.1f} ms" if milliseconds >= 1 else f"{milliseconds:.2f} ms"


def time_chart(table, log_scale):
    """Horizontal bars, fastest at the top."""
    data = table.rename(columns={"Time (ms)": "time"})
    data["time"] = data["time"].clip(lower=0.001)      # a log scale cannot show zero
    data["fastest"] = data.index == 0
    data["label"] = data["time"].map(time_text)
    data.loc[0, "label"] += " (fastest)"
    data["swaps"] = data["Swaps"].map("{:,}".format)
    data["comparisons"] = data["Comparisons"].map("{:,}".format)

    # Bars start at 0, or on a log scale at a power of ten below the fastest.
    # The axis is longer than the longest bar, to leave room for its label.
    low, high = data["time"].min(), data["time"].max()
    if log_scale:
        start = 10.0 ** math.floor(math.log10(low / 2))     # so its bar is easy to see
        scale = alt.Scale(type="log", domain=[start, high * (high / start) ** 0.3],
                          nice=False)
        ticks = [10.0 ** power for power in range(round(math.log10(start)),
                                                  math.floor(math.log10(high)) + 1)]
        axis = alt.Axis(values=ticks, format="~g")
    else:
        start = 0.0
        scale = alt.Scale(domain=[0, high * 1.35], nice=False)
        axis = alt.Axis(tickCount=4, format=",~f")
    data["start"] = start

    base = alt.Chart(data).encode(
        y=alt.Y("Algorithm:N", sort=None, title=None,
                axis=alt.Axis(labelLimit=200, labelPadding=8)),
        tooltip=[alt.Tooltip("Algorithm:N"), alt.Tooltip("label:N", title="Time"),
                 alt.Tooltip("comparisons:N", title="Comparisons"),
                 alt.Tooltip("swaps:N", title="Swaps")])
    bars = base.mark_bar(size=18, cornerRadiusTopRight=4, cornerRadiusBottomRight=4).encode(
        x=alt.X("start:Q", scale=scale, axis=axis, title="Time in milliseconds"
                + (" (log scale)" if log_scale else "")),
        x2="time:Q",
        color=alt.condition("datum.fastest", alt.value(FASTEST_BAR), alt.value(BAR)))
    labels = base.mark_text(align="left", dx=6, color=INK, fontSize=12).encode(
        x=alt.X("time:Q", scale=scale), text="label:N")
    return (bars + labels).properties(
        height=30 * len(data) + 20, background="transparent").configure_axis(
        labelColor=INK, titleColor=INK, labelFontSize=12, titleFontSize=12,
        gridColor=GRID, domain=False, ticks=False).configure_axisY(
        grid=False).configure_view(strokeWidth=0)


def show_table(table):
    """On phones the names stay in place while the other columns scroll."""
    styled = table.style.apply(
        lambda row: [f"background-color: {FASTEST_ROW}" if row.name == 0 else ""] * len(row),
        axis=1)
    st.dataframe(styled, hide_index=True, width="stretch", height="content", column_config={
        "Algorithm": st.column_config.TextColumn(pinned=on_phone()),
        "Time (ms)": st.column_config.NumberColumn(format="%.2f"),
        "Comparisons": st.column_config.NumberColumn(format="localized"),
        "Swaps": st.column_config.NumberColumn(format="localized")})


def show_results(benchmark):
    table, count = benchmark["table"], benchmark["count"]
    for problem in benchmark["problems"]:
        st.warning(problem)
    if table.empty:
        return
    fastest = table.iloc[0]
    with st.container(key="line_chart"):
        left, right = st.columns([4, 1], vertical_alignment="center")
        with left:
            show_heading(f"{count:,} books sorted by {benchmark['column']}")
        log_scale = right.container(horizontal_alignment="right").toggle(
            "Log scale", key="log_scale",
            help="Each grid line is 10 times the one before, so small times are "
                 "easier to compare.")
    show_chips([("Fastest", fastest["Algorithm"]), ("Its time", time_text(fastest["Time (ms)"])),
                ("Algorithms", str(len(table)))])
    with st.container(key="box_chart"):
        st.altair_chart(time_chart(table, log_scale), width="stretch",
                        alt=f"Bar chart of sorting times. {fastest['Algorithm']} is the fastest.")
    show_table(table)
    st.caption("Times change a little on every run and depend on the computer. "
               "Comparisons and swaps are always the same for the same books.")


def show_benchmark(source):
    if len(source.books) < 2:
        st.info("A comparison needs at least 2 books.")
        return
    if st.session_state.get("benchmark_source") != source.name:
        st.session_state.benchmark_source = source.name     # different books: start again
        st.session_state.benchmark = None

    with st.container(key="box_benchmark"):
        show_heading("Compare the algorithms")
        left, middle, right = st.columns([2, 2, 1.4], vertical_alignment="bottom")
        column = left.selectbox("Sort by", source.columns, format_func=str.capitalize,
                                key="benchmark_column",
                                index=source.columns.index("year")
                                if "year" in source.columns else 0)
        choices = count_choices(len(source.books))
        total = len(source.books)
        count = middle.selectbox(
            "Number of books", choices, key=f"benchmark_count_{total}",
            index=choices.index(min(SLOW_CAP, total)),
            format_func=lambda n: f"All {n:,}" if n == total else f"{n:,}")
        names = available_algorithms([(column, False)])
        chosen = st.pills("Algorithms", names, selection_mode="multi", default=names,
                          key=f"benchmark_algorithms_{len(names)}", persist_state="page")
        chosen = [name for name in names if name in chosen]       # always the same order
        if len(chosen) < 2:
            st.caption("Choose at least two algorithms.")
        run = right.button("Run", type="primary", width="stretch", key="run_benchmark",
                           disabled=len(chosen) < 2)

    books = source.books[:count]
    message = limit_message(chosen, books, column)
    if message:
        st.warning(message)
        books = books[:SLOW_CAP]
    if run:
        st.session_state.benchmark = None
        table, problems = run_benchmark(chosen, books, column)
        st.session_state.benchmark = {"table": table, "problems": problems,
                                      "column": column, "count": len(books)}
    if st.session_state.benchmark:
        show_results(st.session_state.benchmark)
