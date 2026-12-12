"""Records one sort step by step, so the Visualize tab can replay it.

The algorithms in algorithms/sorting.py run unchanged. They get the same kind
of input as usual, but each part also reports what happens to it:
  RecordedKey   - a sort key that reports every comparison
  RecordedList  - a list that remembers which positions were written
  Recorder      - a Metrics object that saves a step when a counter goes up
"""
from dataclasses import dataclass

from algorithms.metrics import Metrics
from algorithms.sorting import ALGORITHMS


@dataclass
class Step:
    kind: str            # "start", "compare", "move" or "done"
    order: list          # the book number shown at each position
    active: list         # the book numbers compared, or the positions written
    comparisons: int
    swaps: int


class RecordedKey(int):
    """A whole number that tells the recorder when it is compared."""

    def __new__(cls, value, number, recorder):
        key = super().__new__(cls, value)
        key.number = number            # which book this key belongs to
        key.recorder = recorder
        return key

    def __lt__(self, other):
        self.recorder.compared(self, other)
        return int(self) < int(other)

    def __gt__(self, other):
        self.recorder.compared(self, other)
        return int(self) > int(other)

    def __le__(self, other):
        self.recorder.compared(self, other)
        return int(self) <= int(other)

    def __ge__(self, other):
        self.recorder.compared(self, other)
        return int(self) >= int(other)


class RecordedList(list):
    recorder = None

    def __setitem__(self, index, value):
        super().__setitem__(index, value)
        if isinstance(index, slice):               # the whole list was replaced
            self.recorder.written.update(range(len(self)))
            self.recorder.save_move()
        else:
            self.recorder.written.add(index)


class Recorder(Metrics):
    def __init__(self):
        self.entries = RecordedList()
        self.entries.recorder = self
        self.steps = []
        self.written = set()           # positions written since the last step
        super().__init__()

    @property
    def swaps(self):
        return self._swaps

    @swaps.setter
    def swaps(self, value):
        # The algorithms count a swap right after doing it, so the list is
        # complete at this moment (never halfway through a swap)
        self._swaps = value
        self.save_move()

    def compared(self, first, second):
        self.save_uncounted_move()
        self._save("compare", [first.number, second.number])

    def save_uncounted_move(self):
        """Show a write that was not counted as a swap, e.g. insertion sort
        dropping the book it holds into the gap."""
        last = self.steps[-1]
        if self.written and self._order() != last.order:
            # The next comparison may already be counted, so use the old counts
            self.steps.append(Step("move", self._order(), sorted(self.written),
                                   last.comparisons, last.swaps))
        self.written.clear()

    def save_move(self):
        if self.written:
            self._save("move", sorted(self.written))
            self.written.clear()

    def _order(self):
        return [key.number for key, _ in self.entries]

    def _save(self, kind, active):
        self.steps.append(Step(kind, self._order(), active,
                               self.comparisons, self.swaps))


def record_sort(algorithm_name, books, column):
    """Sort `books` by a numeric column. Returns the list of Steps."""
    recorder = Recorder()
    recorder.entries.extend((RecordedKey(book.get(column), number, recorder), book)
                            for number, book in enumerate(books))
    recorder._save("start", [])
    ALGORITHMS[algorithm_name].function(recorder.entries, recorder)
    recorder.save_uncounted_move()
    recorder._save("done", [])
    return recorder.steps
