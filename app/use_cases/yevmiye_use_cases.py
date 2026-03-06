from __future__ import annotations

from app.context import AppContext


def add_yevmiye(
    ctx: AppContext,
    tarih_in: str,
    calisan_ad: str,
    santiye_ad: str | None,
    yevmiye_in: str,
    aciklama: str | None,
    *,
    force: bool = False,
) -> int:
    with ctx.uow() as conn:
        return ctx.yevmiye_service.ekle(conn, tarih_in, calisan_ad, santiye_ad, yevmiye_in, aciklama, force=force)


def bulk_add_yevmiye(ctx: AppContext, items: list[tuple[str, str, str | None, str, str | None]]) -> int:
    with ctx.uow() as conn:
        return ctx.yevmiye_service.bulk_ekle(conn, items)


def update_yevmiye(
    ctx: AppContext,
    rec_id: int,
    tarih_in: str,
    calisan_ad: str | None,
    santiye_ad: str | None,
    yevmiye_in: str,
    aciklama: str | None,
) -> None:
    with ctx.uow() as conn:
        ctx.yevmiye_service.guncelle(conn, rec_id, tarih_in, calisan_ad, santiye_ad, yevmiye_in, aciklama)


def delete_yevmiye(ctx: AppContext, ids: list[int]) -> None:
    with ctx.uow() as conn:
        ctx.yevmiye_service.sil_many(conn, ids)
