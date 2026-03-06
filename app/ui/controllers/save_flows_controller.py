from __future__ import annotations

from app.services.exceptions import DuplicateRecordError
from app.context import AppContext
from app.ui.views.yevmiye_save_view import YevmiyeSaveView
from app.ui.views.odeme_save_view import OdemeSaveView
from app.ui.views.harici_yevmiye_save_view import HariciYevmiyeSaveView
from app.ui.views.harici_is_save_view import HariciIsSaveView
from app.use_cases import odeme_use_cases
from app.use_cases import yevmiye_use_cases

def yevmiye_kaydet_v2(context: AppContext, view: YevmiyeSaveView, clear: bool = False) -> None:
    tarih = (view.get_tarih() or "").strip()
    santiye = (view.get_santiye() or "").strip()
    acik = (view.get_aciklama() or "").strip()
    workers = view.get_workers() or []
    if not workers:
        view.show_warning("Uyarı", "Çalışan seçiniz.")
        return

    def _insert_for_worker(calisan_ad: str, force: bool = False):
        return yevmiye_use_cases.add_yevmiye(context, tarih, calisan_ad, santiye, "", acik, force=force)

    n_ok = 0
    for calisan_ad in workers:
        try:
            _insert_for_worker(calisan_ad, force=False)
            n_ok += 1
        except DuplicateRecordError:
            if view.ask_yes_no("Uyarı", f"Benzer kayıt mevcut: {calisan_ad}. Zorla eklensin mi?"):
                try:
                    _insert_for_worker(calisan_ad, force=True)
                    n_ok += 1
                except Exception as ex:
                    view.show_error("Hata", str(ex))
            else:
                continue
        except ValueError as ex:
            view.show_warning("Uyarı", str(ex))
            return
        except Exception as ex:
            view.show_error("Hata", str(ex))
            return

    try:
        view.refresh_lookups()
    except Exception:
        pass
    try:
        view.refresh_kayitlar()
    except Exception:
        pass
    if clear:
        try:
            view.clear_form()
        except Exception:
            pass
    view.toast(f"{n_ok} kayıt eklendi")

def odeme_kaydet_v2(context: AppContext, view: OdemeSaveView, clear: bool = False) -> None:
    tarih = (view.get_tarih() or "").strip()
    calisan = (view.get_calisan() or "").strip()
    tur = (view.get_tur() or "").strip()
    acik = (view.get_aciklama() or "").strip()
    tutar_txt = (view.get_tutar_txt() or "").strip()
    try:
        odeme_use_cases.add_odeme(context, tarih, calisan, tur, acik, tutar_txt, force=False)
    except DuplicateRecordError:
        if view.ask_yes_no("Uyarı", "Benzer bir ödeme mevcut. Zorla eklensin mi?"):
            try:
                odeme_use_cases.add_odeme(context, tarih, calisan, tur, acik, tutar_txt, force=True)
            except Exception as ex:
                view.show_error("Hata", str(ex))
                return
        else:
            return
    except ValueError as ex:
        view.show_warning("Uyarı", str(ex))
        return
    except Exception as ex:
        view.show_error("Hata", str(ex))
        return

    try:
        view.refresh_lookups()
    except Exception:
        pass
    try:
        view.refresh_kayitlar()
    except Exception:
        pass
    if clear:
        try:
            view.clear_form()
        except Exception:
            pass
    view.toast("Ödeme kaydedildi")
def harici_yevmiye_kaydet_v2(context: AppContext, view: HariciYevmiyeSaveView, clear: bool = False) -> None:
    calisan = (view.get_calisan() or "").strip()
    say_txt = (view.get_sayi_txt() or "").strip()
    try:
        with context.uow() as conn:
            context.harici_yevmiye_service.ekle(conn, calisan, int(say_txt or "0"))
    except ValueError as ex:
        view.show_warning("Uyarı", str(ex))
        return
    except Exception as ex:
        view.show_error("Hata", str(ex))
        return
    try:
        view.refresh_kayitlar()
    except Exception:
        pass
    if clear:
        try:
            view.clear_form()
        except Exception:
            pass
    view.toast("Harici yevmiye kaydedildi")
def harici_kaydet_v2(context: AppContext, view: HariciIsSaveView, clear: bool = False) -> None:
    calisan = (view.get_calisan() or "").strip()
    santiye = (view.get_santiye() or "").strip()
    is_k = (view.get_is_kalemi() or "").strip()
    acik = (view.get_aciklama() or "").strip()
    birim = (view.get_birim() or "").strip()
    metraj_txt = (view.get_metraj_txt() or "").strip()
    bfiyat_txt = (view.get_birim_fiyati_txt() or "").strip()
    try:
        with context.uow() as conn:
            context.harici_service.ekle(conn, calisan, santiye, is_k, acik, birim, metraj_txt, bfiyat_txt, force=False)
    except DuplicateRecordError:
        if view.ask_yes_no("Uyarı", "Benzer bir harici iş kaydı mevcut. Zorla eklensin mi?"):
            try:
                with context.uow() as conn:
                    context.harici_service.ekle(conn, calisan, santiye, is_k, acik, birim, metraj_txt, bfiyat_txt, force=True)
            except Exception as ex:
                view.show_error("Hata", str(ex))
                return
        else:
            return
    except ValueError as ex:
        view.show_warning("Uyarı", str(ex))
        return
    except Exception as ex:
        view.show_error("Hata", str(ex))
        return

    try:
        view.refresh_kayitlar()
    except Exception:
        pass
    if clear:
        try:
            view.clear_form()
        except Exception:
            pass
    view.toast("Harici iş kaydedildi")
