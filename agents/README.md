# /agents — P1 (brain)

Persona prompts and the single LLM wrapper `llm.py`.

- All LLM calls go through `llm.py` only (model + key from `LLM_MODEL`, `LLM_API_KEY`).
- Temperature 0, max 20 steps per persona.
- Personas: `blind` (a11y tree only), `low_vision` (blurred 200% screenshot only),
  `elderly_tamil` (normal screenshot, Tamil preference, gives up after 2 confusing steps).

Imports contracts from `shared/contracts.py`. Until integration, mock engine/infra parts.
Branch: `p1-agents`.
