import sqlite3
import tempfile
import unittest
from pathlib import Path

from services.database import (
    MAX_DATASET_SIZE_BYTES,
    SCHEMA_VERSION,
    delete_dataset,
    initialize_database,
    list_datasets,
    load_dataset_bytes,
    save_dataset,
)


class DatasetRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        root = Path(self.temporary_directory.name)
        self.db_path = root / "agroclimate.sqlite3"
        self.storage_dir = root / "datasets"

    def tearDown(self):
        self.temporary_directory.cleanup()

    def save_sample(self):
        return save_dataset(
            b"date,temperature\n2024-01-01,25\n",
            "January observations",
            "observations.csv",
            row_count=1,
            columns=("date", "temperature"),
            db_path=self.db_path,
            storage_dir=self.storage_dir,
        )

    def test_saves_metadata_and_dataset_outside_sqlite(self):
        record = self.save_sample()

        self.assertEqual(record.columns, ("date", "temperature"))
        self.assertEqual(record.size_bytes, len(load_dataset_bytes(
            record.id,
            db_path=self.db_path,
            storage_dir=self.storage_dir,
        )))
        self.assertEqual(
            load_dataset_bytes(
                record.id,
                db_path=self.db_path,
                storage_dir=self.storage_dir,
            ),
            b"date,temperature\n2024-01-01,25\n",
        )
        self.assertTrue((self.storage_dir / f"{record.id}.csv").is_file())
        self.assertEqual(list_datasets(self.db_path), [record])

        with sqlite3.connect(self.db_path) as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            columns = {
                row[1] for row in connection.execute("PRAGMA table_info(datasets)")
            }
        self.assertEqual(version, SCHEMA_VERSION)
        self.assertNotIn("content", columns)

    def test_same_content_is_not_saved_twice(self):
        first = self.save_sample()
        second = save_dataset(
            b"date,temperature\n2024-01-01,25\n",
            "Duplicate",
            "copy.csv",
            row_count=1,
            columns=("date", "temperature"),
            db_path=self.db_path,
            storage_dir=self.storage_dir,
        )

        self.assertEqual(first.id, second.id)
        self.assertEqual(len(list_datasets(self.db_path)), 1)
        self.assertEqual(len(list(self.storage_dir.glob("*.csv"))), 1)

    def test_delete_removes_metadata_columns_and_file(self):
        record = self.save_sample()

        self.assertTrue(delete_dataset(
            record.id,
            db_path=self.db_path,
            storage_dir=self.storage_dir,
        ))
        self.assertFalse((self.storage_dir / f"{record.id}.csv").exists())
        self.assertEqual(list_datasets(self.db_path), [])
        self.assertFalse(delete_dataset(
            record.id,
            db_path=self.db_path,
            storage_dir=self.storage_dir,
        ))

        with sqlite3.connect(self.db_path) as connection:
            column_count = connection.execute(
                "SELECT COUNT(*) FROM dataset_columns"
            ).fetchone()[0]
        self.assertEqual(column_count, 0)

    def test_refuses_a_database_from_a_newer_schema(self):
        with sqlite3.connect(self.db_path) as connection:
            connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 1}")

        with self.assertRaisesRegex(RuntimeError, "newer than supported"):
            initialize_database(self.db_path)

    def test_rejects_files_over_the_upload_limit(self):
        with self.assertRaisesRegex(ValueError, "MB limit"):
            save_dataset(
                bytes(MAX_DATASET_SIZE_BYTES + 1),
                "Large dataset",
                "large.csv",
                row_count=0,
                columns=(),
                db_path=self.db_path,
                storage_dir=self.storage_dir,
            )


if __name__ == "__main__":
    unittest.main()
