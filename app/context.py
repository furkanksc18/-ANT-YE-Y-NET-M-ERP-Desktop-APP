from __future__ import annotations

from dataclasses import dataclass

from app.connection_manager import ConnectionManager
from app.uow import UnitOfWork
from app.migrations import apply_pending_migrations
from app.services.calisan_service import CalisanService
from app.services.harici_service import HariciService
from app.services.harici_yevmiye_service import HariciYevmiyeService
from app.services.maintenance_service import MaintenanceService
from app.services.odeme_service import OdemeService
from app.services.santiye_service import SantiyeService
from app.services.yevmiye_service import YevmiyeService


@dataclass
class AppContext:
    conn_manager: ConnectionManager
    harici_service: HariciService
    harici_yevmiye_service: HariciYevmiyeService
    yevmiye_service: YevmiyeService
    odeme_service: OdemeService
    calisan_service: CalisanService
    santiye_service: SantiyeService
    maintenance_service: MaintenanceService

    def uow(self, readonly: bool = False) -> UnitOfWork:
        return UnitOfWork(self.conn_manager, readonly=readonly)

    def close(self) -> None:
        try:
            self.conn_manager.close_all()
        except Exception:
            pass


def create_app_context() -> AppContext:
    cm = ConnectionManager()

    info = cm.connect()
    try:
        apply_pending_migrations(info.conn)
    finally:
        cm.close_all()

    return AppContext(
        conn_manager=cm,
        harici_service=HariciService(),
        harici_yevmiye_service=HariciYevmiyeService(),
        yevmiye_service=YevmiyeService(),
        odeme_service=OdemeService(),
        calisan_service=CalisanService(),
        santiye_service=SantiyeService(),
        maintenance_service=MaintenanceService(),
    )
