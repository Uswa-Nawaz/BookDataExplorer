"""Sorting for the website: runs the project's own algorithms, and limits the
slow ones so that one visitor cannot keep the free server busy for minutes."""
from collections import Counter

from algorithms.sorting import ALGORITHMS, make_key, run_multi_sort, run_sort
from core.book import Book

SLOW_CAP = 2000          # the most books a slow sort may get
CROWD_LIMIT = 5000       # this many equal (or neighbouring) values is a slow case
ALWAYS_SLOW = ("Bubble Sort", "Selection Sort", "Insertion Sort")


def available_algorithms(levels):
    """The algorithms that can sort by these levels = [(column, descending), ...].
    Counting, radix and bucket sort need exactly one numeric column."""
    one_number = len(levels) == 1 and levels[0][0] in Book.numeric_column_names()
    return [name for name, algorithm in ALGORITHMS.items()
            if one_number or not algorithm.numeric_only]


def slow_reason(algorithm_name, books, levels):
    """Why this sort would be slow on these books, as one sentence.
    None if it is fast enough to sort all of them."""
    if len(books) <= SLOW_CAP:
        return None
    if algorithm_name in ALWAYS_SLOW:
        return (f"{algorithm_name} is O(n²): twice as many books take about "
                "four times as long.")

    columns = [column for column, _ in levels]
    if algorithm_name == "Quick Sort":
        keys = Counter(tuple(make_key(book.get(column)) for column in columns)
                       for book in books)
        crowd = max(keys.values())
        if crowd > CROWD_LIMIT:
            return (f"{crowd:,} books share the same {' and '.join(columns)}, "
                    "which is Quick Sort's worst case.")
    if algorithm_name == "Bucket Sort":
        crowd = _largest_bucket([book.get(columns[0]) for book in books])
        if crowd > CROWD_LIMIT:
            return (f"{crowd:,} books have such similar {columns[0]} values that they "
                    "land in one bucket, which is Bucket Sort's worst case.")
    return None


def _largest_bucket(values):
    """How many values fall in the fullest bucket (same formula as bucket_sort)."""
    low, span = min(values), max(values) - min(values) + 1
    bucket_count = max(1, int(len(values) ** 0.5))
    return max(Counter((value - low) * bucket_count // span
                       for value in values).values())


def sort_books(algorithm_name, books, levels):
    """Sort by one or more levels, the same way as the desktop app.
    Returns a SortResult."""
    if len(levels) > 1:
        return run_multi_sort(algorithm_name, books, levels)
    column, descending = levels[0]
    result = run_sort(algorithm_name, books, column)
    if descending:
        # The ascending result reversed. This also flips equal books, so the
        # result is not stable, whichever algorithm was used.
        result.sorted_books.reverse()
        result.stable = False
    return result
