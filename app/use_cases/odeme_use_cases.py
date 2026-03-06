from __future__ import annotations

from app.context import AppContext


def add_odeme(
    ctx: AppContext,
    tarih_in: str,
    calisan_ad: str,
    tur: str | None,
    aciklama: str | None,
    tutar_in: str,
    *,
    force: bool = False,
) -> int:
    with ctx.uow() as conn:
        return ctx.odeme_service.ekle(conn, tarih_in, calisan_ad, tur, aciklama, tutar_in, force=force)


def update_odeme(
    ctx: AppContext,
    rec_id: int,
    tarih_in: str,
    calisan_ad: str | None,
    tur: str | None,
    aciklama: str | None,
    tutar_in: str,
) -> None:
    with ctx.uow() as conn:
        ctx.odeme_service.guncelle(conn, rec_id, tarih_in, calisan_ad, tur, aciklama, tutar_in)


def delete_odeme(ctx: AppContext, ids: list[int]) -> None:
    with ctx.uow() as conn:
        ctx.odeme_service.sil_many(conn, ids)


def bulk_add_odeme(
    ctx: AppContext,
    items: list[tuple[str, str, str | None, str | None, str]],
) -> int:
    with ctx.uow() as conn:
        return ctx.odeme_service.bulk_ekle(conn, items)
