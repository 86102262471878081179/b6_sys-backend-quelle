# Externe Aufrufe — Audit und Gates

Stand: 2026-12-15. Service: `aragon-backend-api` (Render, Frankfurt), Start `uvicorn main:app`.

## Ergebnis in einem Satz

DeepSeek wird **nicht** extern aufgerufen. Alle echten externen Aufrufe sind fail-closed gegated; ohne explizites Opt-in verlaesst kein Prompt und keine Telemetrie den Service.

## Audit-Tabelle

| Stelle | Extern? | Vorher | Jetzt |
| --- | --- | --- | --- |
| `DeepSeekBooster` / `POST /api/v1/deepseek/boost` | Nein, lokale Simulation (Hash-Trace + LRU-Cache) | Kein Netzaufruf, aber Name suggeriert externen Provider | Unveraendert lokal; `/health` meldet `deepseek_external: false` |
| Gemini (`google-genai`, `gemini-2.0-flash`) in `POST /prompt/check` | Ja, Google | Prompt + RAG-Kontext roh, sobald `GEMINI_API_KEY` gesetzt war; `GEMINI_ENABLED` in Render wurde vom Code ignoriert | Nur mit `EXTERNAL_AI_ENABLED=true` **und** Anonymizer-Freigabe. Client wird sonst gar nicht initialisiert |
| Registry-Fetch (`httpx`, GitHub raw) beim Start + Reload | Ja, nur lesend | Beliebige `REGISTRY_URL`, Redirects moeglich, alter Repo-Name in der Default-URL | Nur `https://raw.githubusercontent.com` (Allowlist, keine Credentials in der URL), `follow_redirects=False`, abschaltbar per `REGISTRY_FETCH_ENABLED=false`, Default-URL auf aktuellen Repo-Namen korrigiert. Es werden keine Nutzerdaten gesendet (GET ohne Auth-Header) |
| Neo4j (`POST /api/v1/graph/query`) | Ja, Graph-DB | Default `bolt://localhost:7687` mit Default-Passwort, Treiber immer erzeugt | Nur mit `NEO4J_ENABLED=true` + `NEO4J_URI` + `NEO4J_PASS`; keine Default-Credentials mehr |
| WebSocket `/ws/telemetry` | Eingehend, sendet Telemetrie an Clients | Unauthentifiziert fuer jeden, keine Origin-Pruefung | Per Default aus (`TELEMETRY_ENABLED=false`, Close-Code 1008); wenn an, nur Origins aus der CORS-Allowlist. Payload enthaelt nur Zaehler/Zustand, keine Hashes/Seals |
| CORS (`main.py`) | Browser-Zugriff | `ALLOWED_ORIGINS` Default `*`, Methoden/Header `*` | Allowlist (Render-Service, GitHub-Pages, localhost/127.0.0.1), `*` wird ignoriert, Methoden `GET/POST/OPTIONS`, Header `Content-Type/Authorization/X-Seal`, `allow_credentials=False` |
| CORS (`b6_fortress`, Standalone, nicht deployt) | Browser-Zugriff | `allow_origins=["*"]` mit `allow_credentials=True`, Methoden/Header `*` | Nur lokale Origins, keine Credentials, eingeschraenkte Methoden/Header |
| `GET /health` | Oeffentlich | Enthielt `worm_last_hash` (Hash-Fragment; initial der Master-Seal-Hash) | Kein Hash mehr; dafuer Gate-Status (`external_ai_enabled`, `telemetry_enabled`, `neo4j_enabled`, `registry_fetch_enabled`, `cors_restricted`, `deepseek_external`) |
| `ingest-registry.py`, `be.connected.html`, `test_deepseek_cache.py` | Nein / nur localhost | Lokale Skripte/Testseite | Unveraendert |

## Anonymizer-Gate (`_anonymize_for_external`)

- **Blockiert komplett** (kein externer Aufruf), wenn der Text das erwartete Seal, den Master-Seal, Bearer-/API-Key-/Passwort-/Token-/Secret-/Seal-Zuweisungen oder bekannte Key-Formate (Google `AIza…`, `sk-…`, `ghp_…`, `github_pat_…`) enthaelt.
- **Redigiert** E-Mail, IBAN, Kartennummern, Telefonnummern, URLs, lange Hex-Hashes und lange Token zu Platzhaltern wie `[E-MAIL]`.
- **Grenze:** Namen und freie personenbezogene Inhalte lassen sich per Regex nicht zuverlaessig erkennen. Deshalb ist externe KI zusaetzlich per Default **aus**. Erst `EXTERNAL_AI_ENABLED=true` in Render aktiviert sie — dann nur mit redigiertem Text.

## Env-Flags (Render)

| Variable | Default | Wirkung |
| --- | --- | --- |
| `EXTERNAL_AI_ENABLED` | `false` | Gemini-Client + externer KI-Aufruf (nur anonymisiert) |
| `TELEMETRY_ENABLED` | `false` | WebSocket-Telemetrie |
| `NEO4J_ENABLED` | `false` | Neo4j-Treiber (plus `NEO4J_URI`/`NEO4J_PASS` noetig) |
| `REGISTRY_FETCH_ENABLED` | `true` | Registry-GET von GitHub raw (Allowlist) |
| `ALLOWED_ORIGINS` | Allowlist im Code | Komma-Liste zusaetzlicher Origins; `*` wird ignoriert, `http` nur fuer localhost |

Hinweis: In Render existieren `GEMINI_API_KEY.` (mit Punkt am Ende — wird vom Code nicht gelesen) und `GEMINI_ENABLED` (wird nicht gelesen). Fuer Gemini muessten `GEMINI_API_KEY` (ohne Punkt) **und** `EXTERNAL_AI_ENABLED=true` gesetzt werden.

## Restrisiken / offene Punkte

1. **Seal-Defaults im Code:** `EXPECTED_SEAL`/`MASTER_SEAL` haben Default-Werte in `main.py`, und das Repo ist oeffentlich. Die Werte stehen auch in der Git-Historie. Empfehlung: neue Seals erzeugen, als Render-Env-Vars setzen, Clients aktualisieren und erst dann die Defaults aus dem Code entfernen. Das wurde hier bewusst nicht rotiert, weil sonst alle Clients sofort ausgesperrt waeren.
2. **Oeffentliche Endpoints ohne Seal:** u. a. `/stats` (enthaelt noch `last_hash`-Fragment), `/ledger/inspect`, `/api/v1/wal/tail`, `/api/v1/kingghost/shadows`, `/api/v1/eselsbruecke/alle`. Sie senden nichts extern, geben aber interne Daten an jeden Aufrufer. Empfehlung: Seal-Pflicht oder entfernen.
3. **Start-Log:** Lifespan loggt ein Seal-Fragment (`_truncate(EXPECTED_SEAL, 10)`) in die Render-Logs. Empfehlung: entfernen.
4. `render.yaml` enthaelt keine Secret-Werte mehr (`sync: false`); die Historie enthaelt sie weiterhin (siehe Punkt 1).
