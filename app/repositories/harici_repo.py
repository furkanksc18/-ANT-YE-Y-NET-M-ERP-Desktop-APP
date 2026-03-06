from __future__ import annotations
import sqlite3


class HariciRepository:
    def _table(self) -> str:
        return "harici_yevmiyeler"

    def insert(self, conn: sqlite3.Connection, calisan_id: int | None, yevmiye_sayisi: int) -> int:
        table = self._table()
        cur = conn.cursor()
        cur.execute(
            f'INSERT INTO {table} (calisan_id, yevmiye_sayisi) VALUES (?, ?)',
            (calisan_id, yevmiye_sayisi),
        )
        return int(cur.lastrowid)

    def count_for_employee(self, conn: sqlite3.Connection, calisan_id: int) -> int:
        table = self._table()
        cur = conn.cursor()
        cur.execute(f'SELECT COUNT(1) FROM {table} WHERE calisan_id=?', (calisan_id,))
        return int(cur.fetchone()[0])

    def update(self, conn: sqlite3.Connection, rec_id: int, calisan_id: int | None, yevmiye_sayisi: int) -> None:
        table = self._table()
        conn.execute(f'UPDATE {table} SET calisan_id=?, yevmiye_sayisi=? WHERE id=?', (calisan_id, yevmiye_sayisi, rec_id))

    def delete_many(self, conn: sqlite3.Connection, ids):
        table = self._table()
        conn.executemany(f'DELETE FROM {table} WHERE id = ?', [(i,) for i in ids])

    def list_filtered(self, conn: sqlite3.Connection, worker: str | None):
        table = self._table()
        q = f'SELECT h.id, COALESCE(c.ad, "") AS "Çalışan", h.yevmiye_sayisi FROM {table} h LEFT JOIN calisanlar c ON c.id = h.calisan_id WHERE 1=1'
        params = []
        if worker:
            q += ' AND c.ad = ?'; params.append(worker)
        q += ' ORDER BY h.id ASC'
        cur = conn.cursor()
        cur.execute(q, params)
        return cur.fetchall()

    def get_by_id(self, conn: sqlite3.Connection, rec_id: int):
        table = self._table()
        cur = conn.cursor()
        cur.execute(f'SELECT COALESCE(c.ad, ""), h.yevmiye_sayisi FROM {table} h LEFT JOIN calisanlar c ON c.id = h.calisan_id WHERE h.id=?', (rec_id,))
        return cur.fetchone()
