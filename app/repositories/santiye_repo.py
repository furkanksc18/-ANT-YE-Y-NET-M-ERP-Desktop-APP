from __future__ import annotations
import sqlite3


class SantiyeRepository:
    def ensure_exists(self, conn: sqlite3.Connection, ad: str) -> int | None:
        cur = conn.cursor()
        cur.execute('INSERT OR IGNORE INTO santiyeler(ad) VALUES (?)', (ad,))
        cur.execute('SELECT id FROM santiyeler WHERE ad=?', (ad,))
        row = cur.fetchone()
        return row[0] if row else None

    def list_names(self, conn: sqlite3.Connection):
        cur = conn.cursor()
        cur.execute('SELECT ad FROM santiyeler ORDER BY ad COLLATE NOCASE')
        return [r[0] for r in cur.fetchall()]
