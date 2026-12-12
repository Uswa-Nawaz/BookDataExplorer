# Book Data Explorer

Search, sort and compare algorithms on 15,000 real books, using sorting and searching algorithms written by hand in Python.

**Live demo: https://book-data-explorer.streamlit.app**

![The Explore tab showing books as cards](docs/screenshots/explore-cards.png)

This began as a Data Structures and Algorithms project: a PyQt5 desktop app. The website uses the same algorithm code. The books come from [Open Library](https://openlibrary.org).

## Features

- **Explore:** search with one or more conditions (AND, OR, NOT) using linear or binary search. View the books as cards, a list or a table, and download the results as CSV.
- **Sort:** sort by one or more columns with a choice of algorithms, and see the time, comparisons, swaps and stability.
- **Visualize:** watch any of the 11 sorting algorithms work step by step, with play, step and speed controls.
- **Benchmark:** run several algorithms on the same books and compare them in a chart and a table.
- **Fetch by topic:** download 100 to 300 books on any topic, live from Open Library.
- **Upload CSV:** use your own list of books. Only a title column is needed.

| Sort | Visualize |
|---|---|
| ![Books sorted by title with Merge Sort](docs/screenshots/sort-table.png) | ![Bubble Sort halfway through, shown as bars](docs/screenshots/visualize.png) |

The site also works on phones ([screenshot](docs/screenshots/phone.png)).

## Algorithms

| Algorithm | Worst case | Stable | Columns |
|---|---|---|---|
| Bubble Sort | O(n²) | Yes | All |
| Selection Sort | O(n²) | No | All |
| Insertion Sort | O(n²) | Yes | All |
| Merge Sort | O(n log n) | Yes | All |
| Quick Sort | O(n²) | No | All |
| Hybrid Merge Sort | O(n log n) | Yes | All |
| Shell Sort | O(n²) | No | All |
| Heap Sort | O(n log n) | No | All |
| Counting Sort | O(n + k) | Yes | Numbers only |
| Radix Sort | O(d(n + k)) | Yes | Numbers only |
| Bucket Sort | O(n²) | Yes | Numbers only |

Searching uses linear search, O(n), and binary search, O(log n), which needs the books sorted first.

## Interesting results

![Benchmark chart of 11 algorithms sorting 2,000 books by year](docs/screenshots/benchmark.png)

Times are from one Windows PC and change a little on every run. The comparison counts are always the same for the same books.

**Counting Sort is the fastest by year.** It sorted all 15,000 books in about 10 ms, while Merge Sort took about 136 ms. Years fall in a small range, so it can count them instead of comparing books with each other.

**Quick Sort is very slow by language.** 9,875 of the 15,000 books share the same language, which is the worst case for this version of Quick Sort:

| 15,000 books | Quick Sort | Merge Sort |
|---|---|---|
| By title | 108 ms, 245,570 comparisons | 106 ms, 189,236 comparisons |
| By language | 7,555 ms, 49,901,456 comparisons | 62 ms, 185,079 comparisons |

**O(n²) grows quickly.** Bubble Sort took about 0.6 seconds on 2,000 books and about 31 seconds on 15,000. To keep the free server responsive, the website limits slow cases to the first 2,000 books and explains why. In a benchmark, every algorithm then gets the same 2,000 books, so the comparison stays fair.

## Tech stack

- **Python** for all the sorting and searching algorithms
- **Streamlit** and **Altair** for the website and charts
- **HTML, CSS and JavaScript** for the styling and the sorting animation
- **PyQt5** for the desktop app
- **Requests** and the **Open Library API** for the book data
- **pytest** for running the tests

## Run it yourself

```
git clone https://github.com/Uswa-Nawaz/BookDataExplorer.git
cd BookDataExplorer
```

**Website** (Python 3.12 recommended):

```
pip install -r requirements.txt
streamlit run streamlit_app.py
```

**Desktop app:**

```
pip install -r requirements-desktop.txt
python main.py
```

**Tests** (one of them needs an internet connection):

```
pip install pytest requests
python -m pytest
```

## Project structure

```
streamlit_app.py    Website entry point
main.py             Desktop app entry point
algorithms/         Sorting, searching and combined filters
core/               The Book class and the dataset
scraper/            Downloads books from Open Library
web/                Website tabs, styles and sorting animation
ui/                 Desktop app windows
data/               15,000 books and their cover IDs
tests/              Test scripts
tools/              One-time script that finds book covers
docs/screenshots/   Images for this page
```

## What I learned

- Big-O describes growth, but the data matters too. The same Quick Sort is fast by title and very slow by language.
- Counting comparisons and swaps is more reliable than timing alone, because times change on every run.
- Stability matters when sorting by more than one column.
- Keeping the algorithms separate from the interface let me build a website without rewriting them.
- A public website needs limits and clear messages, so one slow request doesn't hold up everyone else.

## Credits

Made by **Uswa Nawaz**: [GitHub](https://github.com/Uswa-Nawaz) · [LinkedIn](https://www.linkedin.com/in/uswa-nawaz-1920293b1)

Book data and covers come from [Open Library](https://openlibrary.org). The code is under the [MIT License](LICENSE).
