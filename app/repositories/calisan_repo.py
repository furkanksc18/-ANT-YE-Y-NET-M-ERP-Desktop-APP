from __future__ import annotations
import sqlite3


class CalisanRepository:
    def ensure_exists(self, conn: sqlite3.Connection, ad: str) -> int | None:
        cur = conn.cursor()
        cur.execute('INSERT OR IGNORE INTO calisanlar(ad) VALUES (?)', (ad,))
        cur.execute('SELECT id FROM calisanlar WHERE ad=?', (ad,))
        row = cur.fetchone()
        return row[0] if row else None

    def get_id_by_ad(self, conn: sqlite3.Connection, ad: str) -> int | None:
        cur = conn.cursor()
        cur.execute('SELECT id FROM calisanlar WHERE ad=?', (ad,))
        row = cur.fetchone()
        return row[0] if row else None

    def count(self, conn: sqlite3.Connection) -> int:
        cur = conn.cursor()
        cur.execute('SELECT COUNT(1) FROM calisanlar')
        return int(cur.fetchone()[0])

    def list_all(self, conn: sqlite3.Connection):
        cur = conn.cursor()
        cur.execute('SELECT id, ad, unvan, COALESCE(yevmiye_fiyati, 0) FROM calisanlar ORDER BY id ASC')
        return cur.fetchall()

    def list_names(self, conn: sqlite3.Connection):
        cur = conn.cursor()
        cur.execute('SELECT ad FROM calisanlar ORDER BY ad COLLATE NOCASE')
        return [r[0] for r in cur.fetchall()]

    def get_by_id(self, conn: sqlite3.Connection, cid: int):
        cur = conn.cursor()
        cur.execute('SELECT ad, unvan, yevmiye_fiyati FROM calisanlar WHERE id=?', (cid,))
        return cur.fetchone()

    def insert(self, conn: sqlite3.Connection, ad: str, unvan: str, fiyat: float | None) -> int:
        cur = conn.cursor()
        cur.execute('INSERT OR IGNORE INTO calisanlar(ad, unvan, yevmiye_fiyati) VALUES (?,?,?)', (ad, unvan, fiyat))
        return int(cur.lastrowid or self.get_id_by_ad(conn, ad) or 0)

    def update(self, conn: sqlite3.Connection, cid: int, ad: str, unvan: str, fiyat: float | None) -> None:
        conn.execute('UPDATE calisanlar SET ad=?, unvan=?, yevmiye_fiyati=? WHERE id=?', (ad, unvan, fiyat, cid))

    def delete(self, conn: sqlite3.Connection, cid: int) -> None:
        conn.execute('DELETE FROM calisanlar WHERE id=?', (cid,))
