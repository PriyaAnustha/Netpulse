from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.database import Base
from app.db.models import DeviceRow
from app.models import DeviceCreate
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository


def main() -> None:
    with TemporaryDirectory(prefix="netpulse-crud-") as temporary_directory:
        database_path = Path(temporary_directory) / "crud-demo.db"
        engine = create_engine(
            f"sqlite:///{database_path}",
            connect_args={"check_same_thread": False},
        )
        Base.metadata.create_all(bind=engine)

        with Session(engine) as session:
            repository = SQLAlchemyDeviceRepository(session)
            created = repository.add_device(
                DeviceCreate(
                    device_id="DEMO-101",
                    name="CRUD Demo Router",
                    device_type="router",
                    ip_address="192.168.20.1",
                    status="online",
                )
            )
            session.commit()
            print(f"CREATE: registered {created.device_id}")

            device = repository.get_device("DEMO-101")
            print(f"READ: found {device.device_id} with status {device.status}")

            updated = repository.update_status("DEMO-101", "offline")
            session.commit()
            print(f"UPDATE: changed {updated.device_id} to {updated.status}")

            row = session.scalar(
                select(DeviceRow).where(DeviceRow.device_id == "DEMO-101")
            )
            if row is not None:
                session.delete(row)
            session.commit()
            print("DELETE: removed DEMO-101 from the temporary database")

        engine.dispose()


if __name__ == "__main__":
    main()