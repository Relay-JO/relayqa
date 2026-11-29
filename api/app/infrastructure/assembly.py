"""The assembled table: a shared table that modules write in shares, read only once the composition root sealed it.

One decision lives here: a key is written by one source, and nothing reads the table before every share is in. A share
that repeats a key is refused naming the key, the table and both sources, and a read before the seal is refused naming
the table, so a server, a CLI or a test run that imports a reader too early stops at its start. A table computed from
assembled ones is `Derived`: it is built on its first read, which is after the seal, never when its file is imported.
"""
from collections.abc import Callable, Iterator, Mapping

INFRASTRUCTURE = "infrastructure"


class Assembled(Mapping):
    """A table made of infrastructure's own rows and each module's share; unsealed it takes shares, sealed it is read.

    After `seal` it reads like the dict it replaces, in the order the rows were added.
    """

    def __init__(self, name: str, own_rows: Mapping):
        """Hold infrastructure's own rows, unsealed; `name` is what a refusal calls the table."""
        self._name = name
        self._rows = dict(own_rows)
        self._source = dict.fromkeys(self._rows, INFRASTRUCTURE)
        self._sealed = False

    def add(self, source: str, rows: Mapping) -> None:
        """Add a module's rows, one at a time, under the module's name.

        Raises:
            RuntimeError: the table is sealed.
            KeyError: a key is already written, naming the key, the table and both sources.
        """
        if self._sealed:
            raise RuntimeError(f"{self._name} is sealed: it takes no share")
        for key, row in rows.items():
            if key in self._rows:
                raise KeyError(f"{self._name}: {key} is written by {self._source[key]} and {source}")
            self._rows[key] = row
            self._source[key] = source

    def seal(self) -> None:
        """Close the table to shares and open it to reads."""
        self._sealed = True

    def _read(self) -> dict:
        """Return the rows once the table is sealed.

        Raises:
            RuntimeError: the table is not sealed yet.
        """
        if not self._sealed:
            raise RuntimeError(f"{self._name} is read before the composition root sealed it: import "
                               "app.composition before the file that reads it")
        return self._rows

    def __getitem__(self, key: str):
        """Return a row, once sealed."""
        return self._read()[key]

    def __iter__(self) -> Iterator[str]:
        """Iterate the keys in the order they were added, once sealed."""
        return iter(self._read())

    def __len__(self) -> int:
        """Return how many rows the table holds, once sealed."""
        return len(self._read())


class Derived(Mapping):
    """A table computed from assembled tables, built on its first read.

    Its builder reads the assembled tables, so a read before their seal is refused by their own name.
    """

    def __init__(self, build: Callable[[], dict]):
        """Hold the builder; nothing is computed yet."""
        self._build = build
        self._rows: dict | None = None

    def _read(self) -> dict:
        """Return the rows, building them on the first call."""
        if self._rows is None:
            self._rows = self._build()
        return self._rows

    def __getitem__(self, key: str):
        """Return a row."""
        return self._read()[key]

    def __iter__(self) -> Iterator[str]:
        """Iterate the keys."""
        return iter(self._read())

    def __len__(self) -> int:
        """Return how many rows the table holds."""
        return len(self._read())
