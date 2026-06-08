# HyperSpace Demo v5.8 Full

Versione 5.8 completa con validation graph, quarantena/promozione delle memorie speculative, scoring dei sogni, trust policy rigida e README aggiornato per il tracciamento evolutivo.

## Evoluzione architetturale

| Versione | Stato | Novità principali |
|---|---|---|
| v5.0 | Baseline | Open WebUI OpenAI-compatible, Policy Engine, runtime locale, memory in-memory |
| v5.1 | Persistenza locale | SQLite memory, metriche nodo locali, dispatch verso worker container |
| v5.2 | Task protocol | Worker HTTP API, `WorkerTask`, delega effettiva nodo → worker |
| v5.3 | Runtime orchestration | Worker registry, heartbeat, task state store, planner JSON strict |
| v5.4 | Async execution plane | Queue asincrona, executor background, retry, cleanup TTL, SSE status |
| v5.5 | Durable runtime | Queue persistente SQLite, cancellation, timeout, event log persistente, tool contract JSON |
| v5.6 | Distributed control-plane | Node registry persistente, lease task, worker registry persistente, claim ownership, reconcile loop |
| v5.7 | Dream-ready memory | Memory tiers, node state machine, dream scheduler, speculative memories |
| v5.8 | Validation graph | Memory quarantine, validation edges, promotion rules, dream scoring |

## Cosa include la v5.8 full

- `MemoryGraphStore` con archi `supports`, `contradicts`, `derived_from`, `promotes_to`
- `QuarantineStore` integrato nello storage memoria
- `DreamValidator` con decisione `promote | quarantine | reject`
- `DreamAnalyzer` / report del nodo
- endpoint runtime per memory graph, quarantine, promozione manuale e dream report
- worker contract JSON adatto a SLM locali via Ollama
- documentazione aggiornata in `README.md` e `ARCHITECTURE.md`

## Avvio

```bash
docker compose up --build
```

## Endpoint utili

- `GET /healthz`
- `GET /v1/models`
- `POST /v1/chat/completions`
- `GET /runtime/nodes`
- `GET /runtime/nodes/local`
- `POST /runtime/nodes/local/state`
- `GET /runtime/workers`
- `GET /runtime/tasks`
- `GET /runtime/tasks/{task_id}`
- `GET /runtime/tasks/{task_id}/history`
- `POST /runtime/tasks/{task_id}/cancel`
- `GET /runtime/memory/{session_id}`
- `GET /runtime/memory/graph/{session_id}`
- `GET /runtime/memory/quarantine/{session_id}`
- `POST /runtime/memory/promote/{memory_id}`
- `GET /runtime/dreams/latest`
- `GET /runtime/dreams/report`
