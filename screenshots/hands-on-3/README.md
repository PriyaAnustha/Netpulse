# Capstone Hands-on 3 Evidence

Captured from the SQLAlchemy-backed NetPulse app on 2026-11-30. Swagger screenshots show actual API responses from the local application.

## Swagger Screenshots

- `01-swagger-endpoints.png`: Swagger endpoint list.
- `02-persisted-devices.png`: Both registered devices returned from SQLite.
- `03-device-summary.png`: Two devices, both online, with sorted device types.
- `04-offline-transition.png`: `RTR-101` updated to offline.
- `05-one-offline-alert.png`: Exactly one alert after the transition.
- `06-repeated-offline.png`: A repeated offline update.
- `07-one-alert-after-repeat.png`: Alert count remains one.
- `08-simulated-probe.png`: Successful simulated probe.
- `09-device-after-probe.png` and `10-alerts-after-probe.png`: Probe did not alter saved status or alert count.
- `11-persisted-after-restart.png`: Both devices remain after restarting Uvicorn.
- `12-summary-after-restart.png` and `13-alerts-after-restart.png`: Summary and alert also persist after restart.

## Terminal Screenshots

- `14-pytest-terminal.png`: Passing full test suite.
- `15-crud-demo-terminal.png`: Temporary-database Create, Read, Update, and Delete demonstration.
- `16-hands-on-3-commit.png`: Hands-on 3 commit ID.

`terminal-output.txt` records the pytest result, CRUD demo output, normal database row counts, ignored database confirmation, and commit ID `4d7e24c`. `netpulse.db` is intentionally excluded from submission and Git.