from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import re
import sqlite3
from typing import Generator, Sequence
from uuid import uuid4


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCHEMA_VERSION = 1
MAX_DATASET_SIZE_MB = int(os.environ.get("AGROCLIMATE_MAX_UPLOAD_MB", "25"))
MAX_DATASET_SIZE_BYTES = MAX_DATASET_SIZE_MB * 1024 * 1024


def _data_library_enabled() -> bool:
    configured = os.environ.get("AGROCLIMATE_ENABLE_DATA_LIBRARY", "true")
    return configured.lower() in {
        "1", "true", "yes", "on"
    }


DATA_LIBRARY_ENABLED = _data_library_enabled()
_STORED_FILENAME = re.compile(r"^[a-f0-9]{32}\.csv$")


@dataclass(frozen=True)
class DatasetRecord:
    id: str
    display_name: str
    original_filename: str
    size_bytes: int
    sha256: str
    row_count: int
    columns: tuple[str, ...]
    created_at: str


def _data_dir() -> Path:
    configured = os.environ.get("AGROCLIMATE_DATA_DIR")
    return Path(configured).expanduser() if configured else PROJECT_ROOT / "data"


def _database_path(db_path: str | Path | None = None) -> Path:
    if db_path is not None:
        return Path(db_path).expanduser()

    configured = os.environ.get("AGROCLIMATE_DB_PATH")
    return Path(configured).expanduser() if configured else _data_dir() / "agroclimate.sqlite3"


def _datasets_dir(storage_dir: str | Path | None = None) -> Path:
    if storage_dir is not None:
        return Path(storage_dir).expanduser()
    return _data_dir() / "datasets"


@contextmanager
def _connect(
    db_path: str | Path | None = None,
) -> Generator[sqlite3.Connection, None, None]:
    path = _database_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")
    try:
        yield connection
    finally:
        connection.close()


def initialize_database(db_path: str | Path | None = None) -> None:
    with _connect(db_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        version = connection.execute("PRAGMA user_version").fetchone()[0]

        if version > SCHEMA_VERSION:
            raise RuntimeError(
                f"Database schema version {version} is newer than supported "
                f"version {SCHEMA_VERSION}."
            )

        if version == 0:
            connection.execute(
                """
                CREATE TABLE datasets (
                    id TEXT PRIMARY KEY NOT NULL,
                    display_name TEXT NOT NULL
                        CHECK (length(trim(display_name)) > 0),
                    original_filename TEXT NOT NULL,
                    storage_filename TEXT NOT NULL UNIQUE,
                    content_sha256 TEXT NOT NULL UNIQUE,
                    size_bytes INTEGER NOT NULL CHECK (size_bytes > 0),
                    row_count INTEGER NOT NULL CHECK (row_count >= 0),
                    created_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE dataset_columns (
                    dataset_id TEXT NOT NULL
                        REFERENCES datasets(id) ON DELETE CASCADE,
                    position INTEGER NOT NULL CHECK (position >= 0),
                    column_name TEXT NOT NULL,
                    PRIMARY KEY (dataset_id, position)
                )
                """
            )
            connection.execute(
                "CREATE INDEX datasets_created_at_idx ON datasets(created_at)"
            )
            connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

        connection.commit()


def _record_from_row(
    connection: sqlite3.Connection,
    row: sqlite3.Row,
) -> DatasetRecord:
    columns = connection.execute(
        """
        SELECT column_name
        FROM dataset_columns
        WHERE dataset_id = ?
        ORDER BY position
        """,
        (row["id"],),
    ).fetchall()
    return DatasetRecord(
        id=row["id"],
        display_name=row["display_name"],
        original_filename=row["original_filename"],
        size_bytes=row["size_bytes"],
        sha256=row["content_sha256"],
        row_count=row["row_count"],
        columns=tuple(column["column_name"] for column in columns),
        created_at=row["created_at"],
    )


def save_dataset(
    content: bytes,
    display_name: str,
    original_filename: str,
    *,
    row_count: int,
    columns: Sequence[str],
    db_path: str | Path | None = None,
    storage_dir: str | Path | None = None,
) -> DatasetRecord:
    if not isinstance(content, bytes):
        raise TypeError("Dataset content must be bytes.")
    if not content:
        raise ValueError("Dataset content cannot be empty.")
    if len(content) > MAX_DATASET_SIZE_BYTES:
        raise ValueError(
            f"Dataset exceeds the {MAX_DATASET_SIZE_MB} MB limit."
        )
    if not display_name.strip():
        raise ValueError("Dataset name cannot be empty.")
    if row_count < 0:
        raise ValueError("Dataset row count cannot be negative.")
    if any(not isinstance(column, str) for column in columns):
        raise TypeError("Dataset column names must be strings.")

    initialize_database(db_path)
    directory = _datasets_dir(storage_dir)
    directory.mkdir(parents=True, exist_ok=True)
    content_hash = hashlib.sha256(content).hexdigest()
    original_name = Path(original_filename).name

    with _connect(db_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute(
            "SELECT * FROM datasets WHERE content_sha256 = ?",
            (content_hash,),
        ).fetchone()
        if existing is not None:
            record = _record_from_row(connection, existing)
            connection.commit()
            return record

        dataset_id = uuid4().hex
        storage_filename = f"{dataset_id}.csv"
        temporary_path = directory / f".{dataset_id}.tmp"
        final_path = directory / storage_filename

        try:
            with temporary_path.open("xb") as dataset_file:
                dataset_file.write(content)
                dataset_file.flush()
                os.fsync(dataset_file.fileno())
            os.replace(temporary_path, final_path)

            connection.execute(
                """
                INSERT INTO datasets (
                    id, display_name, original_filename, storage_filename,
                    content_sha256, size_bytes, row_count, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dataset_id,
                    display_name.strip(),
                    original_name,
                    storage_filename,
                    content_hash,
                    len(content),
                    row_count,
                    datetime.now(timezone.utc).isoformat(timespec="seconds"),
                ),
            )
            connection.executemany(
                """
                INSERT INTO dataset_columns (dataset_id, position, column_name)
                VALUES (?, ?, ?)
                """,
                (
                    (dataset_id, position, column_name)
                    for position, column_name in enumerate(columns)
                ),
            )
            row = connection.execute(
                "SELECT * FROM datasets WHERE id = ?",
                (dataset_id,),
            ).fetchone()
            if row is None:
                raise RuntimeError("Dataset metadata was not saved.")
            record = _record_from_row(connection, row)
            connection.commit()
            return record
        except Exception:
            connection.rollback()
            final_path.unlink(missing_ok=True)
            raise
        finally:
            temporary_path.unlink(missing_ok=True)


def list_datasets(
    db_path: str | Path | None = None,
) -> list[DatasetRecord]:
    initialize_database(db_path)
    with _connect(db_path) as connection:
        rows = connection.execute(
            "SELECT * FROM datasets ORDER BY created_at DESC, id"
        ).fetchall()
        return [_record_from_row(connection, row) for row in rows]


def get_dataset(
    dataset_id: str,
    db_path: str | Path | None = None,
) -> DatasetRecord | None:
    initialize_database(db_path)
    with _connect(db_path) as connection:
        row = connection.execute(
            "SELECT * FROM datasets WHERE id = ?",
            (dataset_id,),
        ).fetchone()
        return _record_from_row(connection, row) if row is not None else None


def load_dataset_bytes(
    dataset_id: str,
    *,
    db_path: str | Path | None = None,
    storage_dir: str | Path | None = None,
) -> bytes:
    record = get_dataset(dataset_id, db_path)
    if record is None:
        raise KeyError(f"Dataset {dataset_id!r} does not exist.")
    if not _STORED_FILENAME.fullmatch(f"{record.id}.csv"):
        raise ValueError("Stored dataset identifier is invalid.")

    path = _datasets_dir(storage_dir) / f"{record.id}.csv"
    return path.read_bytes()


def delete_dataset(
    dataset_id: str,
    *,
    db_path: str | Path | None = None,
    storage_dir: str | Path | None = None,
) -> bool:
    initialize_database(db_path)
    directory = _datasets_dir(storage_dir)

    with _connect(db_path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            "SELECT id FROM datasets WHERE id = ?",
            (dataset_id,),
        ).fetchone()
        if row is None:
            connection.rollback()
            return False
        connection.execute("DELETE FROM datasets WHERE id = ?", (dataset_id,))
        connection.commit()

    if _STORED_FILENAME.fullmatch(f"{dataset_id}.csv"):
        (directory / f"{dataset_id}.csv").unlink(missing_ok=True)
    return True
