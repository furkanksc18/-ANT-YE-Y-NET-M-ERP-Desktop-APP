from __future__ import annotations
import sqlite3
from typing import Iterable, Sequence


class YevmiyeRepository:
    def _table(self) -> str:
        return "yevmiyeler"

    def insert(self, conn: sqlite3.Connection, tarih: str, calisan_id: int | None, santiye_id: int | None, aciklama: str | None) -> int:
        table = self._table()
        cur = conn.cursor()
        cur.execute(
            f'INSERT INTO {table} ("Tarih", calisan_id, santiye_id, "Açıklama") VALUES (?, ?, ?, ?)',
            (tarih, calisan_id, santiye_id, aciklama),
        )
        return int(cur.lastrowid)

    def exists_duplicate(self, conn: sqlite3.Connection, tarih: str, calisan_id: int | None, santiye_id: int | None, aciklama: str | None = None, include_desc: bool = False) -> bool:
        table = self._table()
        cur = conn.cursor()
        if include_desc:
            cur.execute(
                f'SELECT 1 FROM {table} WHERE date("Tarih")=date(?) AND COALESCE(calisan_id,0)=COALESCE(?,0) AND COALESCE(santiye_id,0)=COALESCE(?,0) AND COALESCE("Açıklama","")=COALESCE(?,"") LIMIT 1',
                (tarih, calisan_id, santiye_id, aciklama or ""),
            )
        else:
            cur.execute(
                f'SELECT 1 FROM {table} WHERE date("Tarih")=date(?) AND COALESCE(calisan_id,0)=COALESCE(?,0) AND COALESCE(santiye_id,0)=COALESCE(?,0) LIMIT 1',
                (tarih, calisan_id, santiye_id),
            )
        return cur.fetchone() is not None

    def update(self, conn: sqlite3.Connection, rec_id: int, tarih: str, calisan_id: int | None, santiye_id: int | None, aciklama: str | None) -> None:
        table = self._table()
        conn.execute(
            f'UPDATE {table} SET "Tarih"=?, calisan_id=?, santiye_id=?, "Açıklama"=? WHERE id=?',
            (tarih, calisan_id, santiye_id, aciklama, rec_id),
        )

    def delete_many(self, conn: sqlite3.Connection, ids: Iterable[int]) -> None:
        table = self._table()
        conn.executemany(f'DELETE FROM {table} WHERE id = ?', [(i,) for i in ids])

    def list_filtered(self, conn: sqlite3.Connection, start: str | None, end: str | None, worker: str | None, site: str | None) -> Sequence[tuple]:
        table = self._table()
        q = f'SELECT y.id, y."Tarih", COALESCE(c.ad, "") AS "Çalışan", COALESCE(s.ad, "") AS "Şantiye", COALESCE(c.yevmiye_fiyati, 0) AS "Yevmiye", y."Açıklama" FROM {table} y LEFT JOIN calisanlar c ON c.id = y.calisan_id LEFT JOIN santiyeler s ON s.id = y.santiye_id WHERE 1=1'
        params: list = []
        if start:
            q += ' AND date("Tarih") >= date(?)'; params.append(start)
        if end:
            q += ' AND date("Tarih") <= date(?)'; params.append(end)
        if worker:
            q += ' AND c.ad = ?'; params.append(worker)
        if site:
            q += ' AND s.ad = ?'; params.append(site)
        q += ' ORDER BY y.id ASC'
        cur = conn.cursor()
        cur.execute(q, params)
        return cur.fetchall()

    def get_by_id(self, conn: sqlite3.Connection, rec_id: int) -> tuple | None:
        table = self._table()
        cur = conn.cursor()
        cur.execute(f'SELECT y."Tarih", COALESCE(c.ad, ""), COALESCE(s.ad, ""), COALESCE(c.yevmiye_fiyati, 0) AS "Yevmiye", y."Açıklama" FROM {table} y LEFT JOIN calisanlar c ON c.id = y.calisan_id LEFT JOIN santiyeler s ON s.id = y.santiye_id WHERE y.id=?', (rec_id,))
        return cur.fetchone()

    def count_for_employee(self, conn: sqlite3.Connection, calisan_id: int) -> int:
        table = self._table()
        cur = conn.cursor()
        cur.execute(f'SELECT COUNT(1) FROM {table} WHERE calisan_id=?', (calisan_id,))
        r = cur.fetchone()
        return int(r[0]) if r else 0
