"""Demonstrate CRUD using an isolated temporary SQLite database."""

from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.models import DeviceRow


def main() -> None:
    """Create, read, update, and delete a sample device."""
    with TemporaryDirectory() as directory:
        database_path = Path(directory) / "crud-demo.db"
        engine = create_engine(f"sqlite:///{database_path}")
        try:
            DeviceRow.__table__.create(engine)
            with Session(engine) as session:
                device = DeviceRow(
                    device_id="DEMO-1",
                    name="Demo router",
                    device_type="router",
                    ip_address="192.0.2.1",
                    status="online",
                )
                session.add(device)
                session.commit()
                print("Create: added DEMO-1 with status online.")

                device = session.scalar(
                    select(DeviceRow).where(DeviceRow.device_id == "DEMO-1")
                )
                if device is None:
                    raise RuntimeError("The created device could not be read.")
                print(f"Read: found {device.device_id} with status {device.status}.")

                device.status = "offline"
                session.commit()
                print(f"Update: changed {device.device_id} to {device.status}.")

                session.delete(device)
                session.commit()
                remaining = session.scalar(
                    select(DeviceRow).where(DeviceRow.device_id == "DEMO-1")
                )
                if remaining is not None:
                    raise RuntimeError("The sample device was not deleted.")
                print("Delete: removed DEMO-1 from the temporary database.")
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
