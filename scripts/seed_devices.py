from pathlib import Path
import sys
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import or_, select

from app.db.database import SessionLocal
from app.db.models import DeviceRow
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository


SEED_DEVICES = [
    ("Cisco-Core-Router-01", "router", "192.168.60.11", "online"),
    ("Branch-Router-02", "router", "192.168.60.12", "offline"),
    ("Office-Router-03", "router", "192.168.60.13", "online"),
    ("Edge-Router-04", "router", "192.168.60.14", "online"),
    ("Lab-Router-05", "router", "192.168.60.15", "offline"),
    ("Cisco-Edge-Switch-01", "switch", "10.20.60.21", "online"),
    ("Floor-Switch-02", "switch", "10.20.60.22", "online"),
    ("Branch-Switch-03", "switch", "10.20.60.23", "offline"),
    ("Lab-Switch-04", "switch", "10.20.60.24", "online"),
    ("Access-Switch-05", "switch", "10.20.60.25", "online"),
    ("App-Server-01", "server", "172.16.60.31", "online"),
    ("Database-Server-02", "server", "172.16.60.32", "online"),
    ("Backup-Server-03", "server", "172.16.60.33", "offline"),
    ("File-Server-04", "server", "172.16.60.34", "online"),
    ("Monitoring-Server-05", "server", "172.16.60.35", "online"),
]


def main() -> None:
    session = SessionLocal()
    repository = SQLAlchemyDeviceRepository(session)
    inserted = 0
    skipped = 0

    try:
        for name, device_type, ip_address, target_status in SEED_DEVICES:
            existing = session.execute(
                select(DeviceRow).where(
                    or_(DeviceRow.name == name, DeviceRow.ip_address == ip_address)
                )
            ).scalars().first()

            if existing is not None:
                if existing.status != target_status:
                    existing.status = target_status
                skipped += 1
                continue

            registered = repository.add_device(
                DeviceCreate(
                    device_id=str(uuid4()),
                    name=name,
                    device_type=device_type,
                    ip_address=ip_address,
                    status="online",
                )
            )
            session.flush()
            if target_status == "offline":
                repository.update_status(registered.device_id, "offline")
            inserted += 1

        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

    print(f"Seed complete: inserted={inserted}, skipped={skipped}")


if __name__ == "__main__":
    main()
