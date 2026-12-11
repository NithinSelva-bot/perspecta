# /engine — P2 (browser)

Playwright browser engine. Exposes `run_persona()` used by the infra worker.

- Returns `Observation` / executes `Action` using `shared/contracts.py`.
- Records screenshots + replay video; files go to object storage (infra owns storage config).
- `blind`: accessibility tree only. `low_vision`: 200% zoom screenshot + Gaussian blur only.

Branch: `p2-engine`. Until integration, infra calls a fake `run_persona` mock.
