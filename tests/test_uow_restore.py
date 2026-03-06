import os
import shutil
import sqlite3
import tempfile
import unittest

from app.connection_manager import ConnectionManager
from app.uow import UnitOfWork


class TestUowAndRestore(unittest.TestCase):
    def test_readonly_blocks_writes(self):
        with tempfile.TemporaryDirectory() as td:
            db_path = os.path.join(td, "test.db")
            cm = ConnectionManager(db_path=db_path)

            with UnitOfWork(cm, readonly=True) as conn:
                with self.assertRaises(sqlite3.Error):
                    conn.execute("CREATE TABLE __uow_ro_write_test(x INTEGER)")

    def test_restore_replaces_db_and_increments_generation(self):
        with tempfile.TemporaryDirectory() as td:
            db_path = os.path.join(td, "test.db")
            backup_path = os.path.join(td, "backup.db")
            cm = ConnectionManager(db_path=db_path)

            with UnitOfWork(cm) as conn:
                conn.execute("INSERT OR IGNORE INTO calisanlar(ad, unvan, yevmiye_fiyati) VALUES (?, ?, ?)", ("Ali", "Usta", 100.0))

            shutil.copy2(db_path, backup_path)
            gen_before = cm.generation

            with UnitOfWork(cm) as conn:
                conn.execute("INSERT OR IGNORE INTO calisanlar(ad, unvan, yevmiye_fiyati) VALUES (?, ?, ?)", ("Veli", "Usta", 120.0))

            with UnitOfWork(cm, readonly=True) as conn:
                count_after_insert = conn.execute("SELECT COUNT(*) FROM calisanlar").fetchone()[0]
            self.assertGreaterEqual(count_after_insert, 2)

            cm.restore_from_backup(backup_path)
            self.assertGreater(cm.generation, gen_before)

            with UnitOfWork(cm, readonly=True) as conn:
                names = {r[0] for r in conn.execute("SELECT ad FROM calisanlar").fetchall()}

            self.assertIn("Ali", names)
            self.assertNotIn("Veli", names)


if __name__ == "__main__":
    unittest.main()
