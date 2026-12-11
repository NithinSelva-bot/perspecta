# /web — P4 (dashboard + demo site)

Next.js + Tailwind dashboard and demo site.

- Submits `POST /api/audits`, polls `GET /api/audits/{id}` every 2 s.
- Shows score, axe violations, per-persona steps/screenshots, failures with fix code, replay video.

Branch: `p4-web`. Until infra is ready, mock the API responses from `shared/contracts.py`.
