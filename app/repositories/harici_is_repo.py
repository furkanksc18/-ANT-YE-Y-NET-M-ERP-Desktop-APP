from __future__ import annotations
import sqlite3
from typing import Iterable, Sequence


class HariciIsRepository:
    def insert(
        self,
        conn: sqlite3.Connection,
        calisan_id: int | None,
        santiye_id: int | None,
        is_kalemi: str | None,
        aciklama: str | None,
        birim: str | None,
        metraj: float | None,
        birim_fiyati: float | None,
    ) -> int:
        cur = conn.cursor()
        cur.execute(
            'INSERT INTO harici_isler (calisan_id, santiye_id, "İş Kalemi", "Açıklama", "Birim", "Metraj", "Birim Fiyatı") VALUES (?,?,?,?,?,?,?)',
            (calisan_id, santiye_id, is_kalemi, aciklama, birim, metraj, birim_fiyati),
        )
        return int(cur.lastrowid)

    def exists_duplicate(
        self,
        conn: sqlite3.Connection,
        calisan_id: int | None,
        santiye_id: int | None,
        is_kalemi: str | None,
        aciklama: str | None = None,
        include_desc: bool = False,
    ) -> bool:
        cur = conn.cursor()
        if include_desc:
            cur.execute(
                'SELECT 1 FROM harici_isler WHERE COALESCE(calisan_id,0)=COALESCE(?,0) AND COALESCE(santiye_id,0)=COALESCE(?,0) AND COALESCE("İş Kalemi","")=COALESCE(?,"") AND COALESCE("Açıklama","")=COALESCE(?,"") LIMIT 1',
                (calisan_id, santiye_id, is_kalemi or "", aciklama or ""),
            )
        else:
            cur.execute(
                'SELECT 1 FROM harici_isler WHERE COALESCE(calisan_id,0)=COALESCE(?,0) AND COALESCE(santiye_id,0)=COALESCE(?,0) AND COALESCE("İş Kalemi","")=COALESCE(?,"") LIMIT 1',
                (calisan_id, santiye_id, is_kalemi or ""),
            )
        return cur.fetchone() is not None

    def update(
        self,
        conn: sqlite3.Connection,
        rec_id: int,
        calisan_id: int | None,
        santiye_id: int | None,
        is_kalemi: str | None,
        aciklama: str | None,
        birim: str | None,
        metraj: float | None,
        birim_fiyati: float | None,
    ) -> None:
        conn.execute(
            'UPDATE harici_isler SET calisan_id=?, santiye_id=?, "İş Kalemi"=?, "Açıklama"=?, "Birim"=?, "Metraj"=?, "Birim Fiyatı"=? WHERE id=?',
            (calisan_id, santiye_id, is_kalemi, aciklama, birim, metraj, birim_fiyati, rec_id),
        )

    def delete_many(self, conn: sqlite3.Connection, ids: Iterable[int]) -> None:
        conn.executemany('DELETE FROM harici_isler WHERE id = ?', [(i,) for i in ids])

    def list_filtered(self, conn: sqlite3.Connection, worker: str | None, site: str | None) -> Sequence[tuple]:
        q = (
            'SELECT h.id, COALESCE(c.ad, "") AS "Çalışan", COALESCE(s.ad, "") AS "Şantiye", '
            'COALESCE(h."İş Kalemi",""), COALESCE(h."Açıklama",""), COALESCE(h."Birim",""), COALESCE(h."Metraj",0), COALESCE(h."Birim Fiyatı",0) '
            'FROM harici_isler h '
            'LEFT JOIN calisanlar c ON c.id = h.calisan_id '
            'LEFT JOIN santiyeler s ON s.id = h.santiye_id '
            'WHERE 1=1'
        )
        params: list = []
        if worker:
            q += ' AND c.ad = ?'; params.append(worker)
        if site:
            q += ' AND s.ad = ?'; params.append(site)
        q += ' ORDER BY h.id ASC'
        cur = conn.cursor()
        cur.execute(q, params)
        return cur.fetchall()

    def get_by_id(self, conn: sqlite3.Connection, rec_id: int):
        cur = conn.cursor()
        cur.execute(
            'SELECT COALESCE(c.ad, ""), COALESCE(s.ad, ""), COALESCE(h."İş Kalemi",""), COALESCE(h."Açıklama",""), COALESCE(h."Birim",""), COALESCE(h."Metraj",0), COALESCE(h."Birim Fiyatı",0) '
            'FROM harici_isler h LEFT JOIN calisanlar c ON c.id = h.calisan_id LEFT JOIN santiyeler s ON s.id = h.santiye_id WHERE h.id=?',
            (rec_id,),
        )
        return cur.fetchone()
