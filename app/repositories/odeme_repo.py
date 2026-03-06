from __future__ import annotations
import sqlite3
from typing import Iterable, Sequence


class OdemeRepository:
    def insert(self, conn: sqlite3.Connection, tarih: str, calisan_id: int | None, tur: str | None, aciklama: str | None, tutar: float) -> int:
        cur = conn.cursor()
        cur.execute(
            'INSERT INTO odemeler ("Tarih","Ödeme Yöntemi","Açıklama","Tutar", calisan_id) VALUES (?,?,?,?,?)',
            (tarih, tur, aciklama, tutar, calisan_id),
        )
        return int(cur.lastrowid)

    def exists_duplicate(self, conn: sqlite3.Connection, tarih: str, calisan_id: int | None, tur: str | None, tutar: float, aciklama: str | None = None, include_desc: bool = False) -> bool:
        cur = conn.cursor()
        if include_desc:
            cur.execute(
                'SELECT 1 FROM odemeler WHERE COALESCE(calisan_id,0)=COALESCE(?,0) AND date("Tarih")=date(?) AND COALESCE("Ödeme Yöntemi","")=COALESCE(?,"") AND COALESCE("Tutar",0)=COALESCE(?,0) AND COALESCE("Açıklama","")=COALESCE(?,"") LIMIT 1',
                (calisan_id, tarih, tur, tutar, aciklama or ""),
            )
        else:
            cur.execute(
                'SELECT 1 FROM odemeler WHERE COALESCE(calisan_id,0)=COALESCE(?,0) AND date("Tarih")=date(?) AND COALESCE("Ödeme Yöntemi","")=COALESCE(?,"") AND COALESCE("Tutar",0)=COALESCE(?,0) LIMIT 1',
                (calisan_id, tarih, tur, tutar),
            )
        return cur.fetchone() is not None

    def update(self, conn: sqlite3.Connection, rec_id: int, tarih: str, calisan_id: int | None, tur: str | None, aciklama: str | None, tutar: float) -> None:
        conn.execute(
            'UPDATE odemeler SET "Tarih"=?, calisan_id=?, "Ödeme Yöntemi"=?, "Açıklama"=?, "Tutar"=? WHERE id=?',
            (tarih, calisan_id, tur, aciklama, tutar, rec_id),
        )

    def delete_many(self, conn: sqlite3.Connection, ids: Iterable[int]) -> None:
        conn.executemany('DELETE FROM odemeler WHERE id = ?', [(i,) for i in ids])

    def list_filtered(self, conn: sqlite3.Connection, start: str | None, end: str | None, worker: str | None) -> Sequence[tuple]:
        q = 'SELECT o.id, o."Tarih", COALESCE(c.ad, "") AS "Çalışan Adı", o."Ödeme Yöntemi", o."Açıklama", o."Tutar" FROM odemeler o LEFT JOIN calisanlar c ON c.id = o.calisan_id WHERE 1=1'
        params: list = []
        if start:
            q += ' AND date("Tarih") >= date(?)'; params.append(start)
        if end:
            q += ' AND date("Tarih") <= date(?)'; params.append(end)
        if worker:
            q += ' AND c.ad = ?'; params.append(worker)
        q += ' ORDER BY o.id ASC'
        cur = conn.cursor()
        cur.execute(q, params)
        return cur.fetchall()

    def get_by_id(self, conn: sqlite3.Connection, rec_id: int) -> tuple | None:
        cur = conn.cursor()
        cur.execute('SELECT o."Tarih", COALESCE(c.ad, ""), o."Ödeme Yöntemi", o."Açıklama", o."Tutar" FROM odemeler o LEFT JOIN calisanlar c ON c.id = o.calisan_id WHERE o.id=?', (rec_id,))
        return cur.fetchone()

    def count_for_employee(self, conn: sqlite3.Connection, calisan_id: int) -> int:
        cur = conn.cursor()
        cur.execute('SELECT COUNT(1) FROM odemeler WHERE calisan_id=?', (calisan_id,))
        r = cur.fetchone()
        return int(r[0]) if r else 0
