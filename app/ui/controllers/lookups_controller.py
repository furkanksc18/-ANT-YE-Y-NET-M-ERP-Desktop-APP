from app.context import AppContext
from app.ui.views.lookups_view import LookupsView


def load_lookups(owner) -> None:
    def _targets(attr: str):
        targets = []
        try:
            if hasattr(owner, attr):
                targets.append(getattr(owner, attr))
        except Exception:
            pass
        for tab_attr in ("yevmiye_tab", "odemeler_tab", "harici_tab", "harici_yevmiye_tab", "kayitlar_tab"):
            try:
                tab = getattr(owner, tab_attr, None)
                if tab is not None and hasattr(tab, attr):
                    targets.append(getattr(tab, attr))
            except Exception:
                pass
        return targets

    def _set_calisanlar(items: list[str]) -> None:
        for attr in (
            "cmb_calisan_yev",
            "cmb_calisan_ode",
            "cmb_calisan_har",
            "cmb_calisan_haryev",
            "cmb_f_kayit_calisan",
        ):
            for cmb in _targets(attr):
                try:
                    cmb["values"] = items
                except Exception:
                    pass

    def _set_santiyeler(items: list[str]) -> None:
        for attr in (
            "cmb_santiye_yev",
            "cmb_santiye_har",
            "cmb_f_kayit_santiye",
        ):
            for cmb in _targets(attr):
                try:
                    cmb["values"] = items
                except Exception:
                    pass

    view = LookupsView(set_calisanlar=_set_calisanlar, set_santiyeler=_set_santiyeler)
    load_lookups_v2(owner.context, view)


def load_lookups_v2(context: AppContext, view: LookupsView) -> None:
    with context.uow(readonly=True) as conn:
        calisanlar = context.calisan_service.list_names(conn)
        santiyeler = context.santiye_service.list_names(conn)
    view.set_calisanlar(calisanlar)
    view.set_santiyeler(santiyeler)
