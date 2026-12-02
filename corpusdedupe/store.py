"""SQLite index mapping shingle hashes to the paragraphs containing them."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS paragraphs (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL,
    para_index INTEGER NOT NULL,
    preview TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS postings (
    shingle TEXT NOT NULL,
    para_id INTEGER NOT NULL REFERENCES paragraphs(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_postings_shingle ON postings(shingle);
"""


class Index:
    """Thin wrapper around a sqlite connection holding the shingle index."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    @classmethod
    def open(cls, db_path: Path) -> "Index":
        db_path = Path(db_path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(str(db_path))
        connection.executescript(SCHEMA)
        return cls(connection)

    def close(self) -> None:
        self.connection.close()

    def add(self, path: str, para_index: int, preview: str, shingles: set[str]) -> int:
        cursor = self.connection.execute(
            "INSERT INTO paragraphs (path, para_index, preview) VALUES (?, ?, ?)",
            (path, para_index, preview),
        )
        para_id = int(cursor.lastrowid)
        self.connection.executemany(
            "INSERT INTO postings (shingle, para_id) VALUES (?, ?)",
            [(shingle, para_id) for shingle in sorted(shingles)],
        )
        return para_id

    def candidates(self, shingles: set[str]) -> list[int]:
        """Return paragraph ids that share at least one shingle."""
        if not shingles:
            return []
        placeholders = ", ".join("?" for _ in shingles)
        query = (
            "SELECT DISTINCT para_id FROM postings "
            f"WHERE shingle IN ({placeholders}) ORDER BY para_id"
        )
        rows = self.connection.execute(query, tuple(sorted(shingles)))
        return [int(row[0]) for row in rows]

    def shingles_for(self, para_id: int) -> set[str]:
        rows = self.connection.execute(
            "SELECT shingle FROM postings WHERE para_id = ?", (para_id,)
        )
        return {row[0] for row in rows}

    def lookup(self, para_id: int) -> tuple[str, int, str]:
        row = self.connection.execute(
            "SELECT path, para_index, preview FROM paragraphs WHERE id = ?",
            (para_id,),
        ).fetchone()
        if row is None:
            raise KeyError(f"paragraph {para_id} is not indexed")
        return str(row[0]), int(row[1]), str(row[2])

    def commit(self) -> None:
        self.connection.commit()

    def count(self) -> int:
        row = self.connection.execute("SELECT COUNT(*) FROM paragraphs").fetchone()
        return int(row[0])
