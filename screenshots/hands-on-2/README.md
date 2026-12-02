# Capstone 2 Evidence

Captured from the local NetPulse Swagger UI on 2026-11-30. The API was restarted between the walkthrough and reset check.

## Screenshots

- `01-swagger-endpoints.png`: Swagger endpoint list, including summary and probe.
- `02-devices-list.png`: Two registered devices.
- `03-summary.png`: Summary shows two online devices and sorted types.
- `04-offline-transition.png`: Router transitions to offline.
- `05-single-alert.png`: One offline-transition alert.
- `06-probe-result.png`: Simulated probe result for the registered router.
- `07-repeat-offline-update.png`: Repeated offline update succeeds without another transition.
- `08-alerts-after-probe.png`: Alert list still contains exactly one alert.
- `09-device-after-probe.png`: Router remains offline after probing.
- `10-health.png`: Health endpoint returns `{"status":"ok"}`.
- `11-duplicate-409.png`: Duplicate device registration returns 409.
- `12-missing-device-404.png`: Unknown device returns 404.
- `13-invalid-status-422.png`: Invalid status remains a 422 validation error.
- `14-reset-after-restart.png`: Summary is empty after restarting the in-memory app.

## Command Evidence

`terminal-output.txt` contains the passing pytest output, sequential/concurrent demo output, and Hands-on 2 commit ID.

The README documents that device and alert state is in memory and resets when the application restarts.