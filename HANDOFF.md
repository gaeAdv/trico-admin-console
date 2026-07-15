# HANDOFF — trico-admin-console: implementazione dashboard di monitoraggio

> Stato (2026-07-13): **Fasi A e B completate**.
> - **Fase A** (questo repo): backend FastAPI (`environments.py`, auth indipendente, `routes_users/settings/stats/scoreengine.py`, `admin_ai.py`+`llm/` portati, `subscription.py`/`photo_storage.py` adattati per-ambiente) e frontend Vite+React (Login, Environment Switcher, Users, Stats, Settings, ScoreEngine Metrics) scaffoldati, sintassi Python verificata (`py_compile`) e build frontend verificata (`vite build` ok).
> - **Fase B** (ScoreEngine, additiva): `TricoProtocol/usage_db.py` nuovo (connessione a `USAGE_MONGO_URL`, tollerante ad assenza config), middleware `usage_logging_middleware` in `main.py` (registrato dopo `require_api_key`, cattura anche 401/429, scrive su `usage_logs` async/fire-and-forget, legge `X-Brand-Id` header con default `"unknown"`), `requirements.txt` aggiornato con `motor`/`pymongo`, `.env.example` aggiornato con `USAGE_MONGO_URL`. Lato AITricoProtocol: `backend/trico_client.py` invia ora `X-Brand-Id` (env `BRAND_ID`, default `"medavita"`) su ogni chiamata a ScoreEngine; `backend/.env` aggiornato. Sintassi verificata (`py_compile`/`ast.parse`).
> - **Test locale end-to-end eseguito con successo (2026-07-13)**: MongoDB via Docker (`docker run mongo:7`, porta locale 27117), venv Python 3.11 (⚠️ il sistema ha anche un python3.9 di default — usare esplicitamente `/opt/homebrew/bin/python3.11` per il venv, altrimenti falliscono la sintassi `str | None` in `routes_scoreengine.py`/`llm/*.py`), backend su porta 8200 (8100 era occupata da un altro processo Docker su questa macchina), frontend Vite su porta 3100. Verificato via curl: login, `GET/PATCH /settings`, `GET /users` + `set-plan`/`add-analyses`/`delete` (cascata su `analyses` inclusa, foto R2 gestite in degrado controllato quando R2 non configurato — warning loggato, nessun errore), `GET /stats`, `POST /health-check` (con `LLM_PROVIDER=mock`), `GET /scoreengine/usage` e `/scoreengine/usage/summary` (seed manuale in `usage_logs`), validazione `X-Environment` sconosciuto → 400, nessun token → 403. Frontend verificato per build/serve/CORS ma **non cliccato in un vero browser** (nessun tool di automazione browser disponibile in quella sessione) — verifica visiva UI ancora da fare dall'utente.
> - **Aggiornamento (2026-07-13, sera)**: l'ambiente "test" del backend locale è stato ripuntato dal Mongo Docker isolato al **vero MongoDB di test di AITricoProtocol** (`mongo_url` = valore di `MONGO_URL` in `AITricoProtocol/backend/.env`, cluster Atlas `cluster0.mloxtyz.mongodb.net`, `db_name="apptrico"`). `usage_mongo_url` e `DASHBOARD_MONGO_URL` restano sul Mongo Docker locale (nessun dato reale lì). Login e `GET /users` verificati con successo dall'utente nel browser reale contro questo Mongo di test — UI confermata funzionante.
> - **Non ancora testato contro infrastruttura Railway della dashboard** (nessun progetto/servizio Railway proprio creato per `trico-admin-console`, nessun `USAGE_MONGO_URL`/R2 reali configurati, nessun deploy eseguito — il backend/frontend girano solo in locale sulla macchina dell'utente).
> - **Aggiornamento (2026-07-13, sera — funzionalità Insert/Edit utenti)**: aggiunte `GET /api/users/{id}` (doc completo), `POST /api/users` (create), `PATCH /api/users/{id}` (edit) in `routes_users.py`, che coprono **tutti** i campi del documento `users` (schema verificato esaustivamente contro `AITricoProtocol/backend/server.py`+`subscription.py`: account, abbonamento/date, contatori, placeholder Stripe/PayPal, branding). Nuovo componente frontend `UserForm.jsx` (modale condiviso create/edit, sezione "avanzate" collassabile per pagamenti/branding), integrato in `Users.jsx` con pulsante "+ Nuovo utente" e "Modifica" per riga.
>   - **Bug trovato e corretto durante il test locale**: `create_user` ritornava `doc` dopo `insert_one(doc)` — Motor muta `doc` in-place aggiungendo `_id` (ObjectId), che rompeva la serializzazione JSON (500) *dopo* aver comunque scritto l'utente su Mongo (falso negativo pericoloso: il client vedeva un errore ma l'utente esisteva già). Fix: escludere sempre `_id` dal dict di ritorno.
>   - Validato via curl: create con campi estesi (branding, billing), duplicate email → 409, get full doc, edit parziale (rename + stripe_subscription_id + brand_logo_base64), plan non valido → 400, delete di pulizia. Build frontend verificata (`vite build` ok) ma **UI del nuovo form non ancora cliccata a mano dall'utente**.
> - **Correzione (2026-07-13, notte)**: l'utente ha ribaltato la conferma precedente su "Analisi AI — Stato business" — è una funzionalità della **dashboard utente** di AITricoProtocol, non dell'amministrazione piattaforma. Rimossa completamente da questa dashboard: `routes_stats.py` non ha più `POST /health-check` (restano solo `GET /stats`), eliminati `admin_ai.py`/`llm_client.py`/`llm/` (non più referenziati da nulla nel progetto), tolti `anthropic`/`openai` da `requirements.txt` e `LLM_PROVIDER`/`*_API_KEY` da `.env.example`. Frontend: rimossa la sezione report da `Stats.jsx` (resta solo la griglia KPI). **Lato AITricoProtocol nessuna modifica per ora** (l'utente ha scelto di lasciare `POST /api/admin/health-check` esattamente com'è in `server.py`, valutando in futuro se spostarlo fuori dal namespace `/admin`). Sintassi backend e build frontend riverificate dopo la rimozione.
> - **Aggiornamento (2026-07-14): ENVIRONMENTS_CONFIG anche da file esterno**. `environments.py` ora supporta `ENVIRONMENTS_CONFIG_FILE` (path a un JSON esterno, es. `backend/environments.json` — mai da committare, in `.gitignore`) con precedenza su `ENVIRONMENTS_CONFIG` (JSON inline, retrocompatibile). Aggiunto `backend/environments.example.json` come riferimento di schema e `.gitignore` al repo (esclude `.env`, `environments.json`, `.venv`, `node_modules`, ecc.). Verificato in locale: backend avviato con `ENVIRONMENTS_CONFIG_FILE=./environments.json` legge correttamente l'ambiente "test" e mostra i 2 utenti reali via `GET /users`.
> - Prossimo passo: verifica manuale del form Insert/Edit nel browser, poi deploy Railway reale della dashboard (Fase C completa: nuovo progetto Railway separato, provisioning `DASHBOARD_MONGO_URL` proprio e `USAGE_MONGO_URL` per ScoreEngine, config ambienti con prod+test — file o env var), poi Fase D (cutover: rimozione `/admin/*` da AITricoProtocol) solo dopo validazione completa.
> - **Fase D completata (2026-07-15)**: dopo conferma esplicita dell'utente che la validazione Railway (Fase C) ha avuto esito positivo, rimosso da `AITricoProtocol` tutto ciò che è migrato qui. `backend/server.py`: eliminati `GET/PATCH /api/admin/settings`, `GET /api/admin/db-dump.zip` (deprecato, mai portato), `GET /api/admin/stats`, `GET /api/admin/users`, `POST /api/admin/set-plan`, `POST /api/admin/add-analyses`, `DELETE /api/admin/users/{id}` e i relativi model Pydantic (`AdminSetPlanBody`/`AdminAddAnalysesBody`/`AdminSettingsPatch`) e `_invalidate_settings_cache` (rimasto orfano). **Mantenuti** (usati da `POST /api/admin/health-check`, che resta funzionalità utente non migrata): `require_admin`, `ADMIN_EMAILS`, `_compute_admin_stats()`, l'import di `admin_ai`. `get_system_settings()`/`ensure_system_settings()` intatti (consumo runtime). Frontend: rimossi `frontend/src/pages/Admin.jsx`, l'import/route `/admin` in `App.js`, la voce di menu "Admin" (e l'icona `ShieldCheck` ora inutilizzata) in `components/Layout.jsx`. Spostato/rimosso `backend/tests/test_admin_settings_toggle.py` (già presente come `trico-admin-console/backend/tests/test_settings_toggle.py`). Verifica: `py_compile`/`ast.parse` ok, `yarn build` frontend ok (bundle -9KB), suite pytest lanciata con venv 3.11 — nessun errore riconducibile alla rimozione (i 4 errori residui sono pre-esistenti, legati a path/env hardcoded `/app/...` per l'ambiente container, non a codice admin). Nessuna modifica a `ADMIN_EMAILS`/`.env` (resta in uso da `require_admin` e dai flag `is_admin` al login).

## Obiettivo

Scorporare (descoping) la funzionalità di amministrazione oggi dentro `AITricoProtocol` in questo nuovo progetto standalone, che deve coprire:
1. Gestione della piattaforma cliente AITricoProtocol (utenti, piani, stats di business, feature flags) — oggi in `backend/server.py` + `frontend/src/pages/Admin.jsx`.
2. Monitoraggio dell'utilizzo delle API del microservizio esterno **ScoreEngine/TricoProtocol** (porta 8100) — funzionalità che **non esiste ancora** e va costruita da zero, inclusa l'introduzione del concetto di **brand** (oggi ScoreEngine ha un solo chiamante implicito, Medavita, senza distinzione).

Nota importante: **AITricoProtocol diventerà multi-brand in futuro** (utenti specifici per brand) — è un piano **separato e successivo**, esplicitamente fuori scope qui. In questo lavoro ci si limita a non introdurre assunzioni che lo ostacolino (es. l'header brand per ScoreEngine è generico, non hardcoded "medavita").

> **⚠️ CORRETTO due volte (2026-07-13)**: una prima verifica sul codice (require_admin, metriche SaaS platform-wide) aveva concluso che fosse una funzionalità admin da migrare — l'utente ha poi corretto: è invece una funzionalità della **dashboard utente** di AITricoProtocol. **Decisione finale**: rimossa da `trico-admin-console` (routes_stats.py contiene solo più `GET /stats`; `admin_ai.py`/`llm/` rimossi dal progetto perché non più usati da nulla). **Nessuna modifica lato AITricoProtocol per ora** — `POST /api/admin/health-check` resta tale e quale in `server.py`, l'eventuale spostamento fuori dal namespace `/admin` è rimandato a quando ci sarà più chiarezza su chi debba accedervi e con quali permessi.

## Repo coinvolti

- `/Users/andrianig/Develop/AITricoProtocol` — piattaforma cliente (React + FastAPI + MongoDB), da alleggerire.
- `/Users/andrianig/Develop/ScoreEngine` — microservizio vision TricoProtocol (FastAPI, porta 8100), da strumentare con logging.
- `/Users/andrianig/Develop/trico-admin-console` (questo repo, **nuovo**, ancora vuoto) — dashboard da costruire.

## Piano completo

Il piano di implementazione dettagliato (context, architettura, struttura cartelle, ordine di esecuzione, verifica end-to-end) è salvato qui:

- **File piano**: `/Users/andrianig/.claude/plans/vorrei-descoping-della-funzionalit-jolly-cook.md` (copia integrale anche sotto, per sicurezza in caso il file altrove venga spostato/rimosso).

### Decisioni architetturali vincolanti (già confermate con l'utente, NON ridiscutere)

1. Il backend della dashboard accede **direttamente allo stesso MongoDB** di AITricoProtocol per i dati di piattaforma — niente proxy HTTP verso `server.py`, niente duplicazione dati.
2. Le route `/api/admin/*` vengono **rimosse per davvero** da `AITricoProtocol/backend/server.py` (vero descoping, cutover finale dopo validazione, non semplice copia mantenendo l'originale).
3. ScoreEngine riceve un middleware di logging che scrive in un **MongoDB dedicato** (`TricoScoreEngine_<env>`, separato dal Mongo di AITricoProtocol) — non un buffer in-memory, non il Mongo condiviso di AITricoProtocol.
4. Autenticazione dashboard: stessa logica JWT (bcrypt + JWT HS256, pattern di `AITricoProtocol/backend/auth.py`), ma **login e store credenziali (`dashboard_admins`) indipendenti**, non condivisi con la collection `users` di AITricoProtocol. Niente whitelist email tipo `ADMIN_EMAILS` — ogni utente in `dashboard_admins` è admin per definizione. La collection vive nello stesso MongoDB `TricoScoreEngine_<env>` di ScoreEngine (non un cluster/DB a sé — non giustificato per un'unica collection).
5. `GET /admin/db-dump.zip` (dato sensibile: password hash + foto base64) va **deprecato ed eliminato**, non portato nel nuovo progetto.
6. Il nuovo progetto vive in un **repo Git separato e un progetto Railway separato** (isolamento completo, non lo stesso progetto Railway di AITricoProtocol) — verificare in fase di deploy se serve rete pubblica/TLS per raggiungere i MongoDB coinvolti, dato che il private networking Railway potrebbe non attraversare progetti diversi.
7. **Multi-brand ScoreEngine**: introdurre un header `X-Brand-Id` (es. `"medavita"`) inviato dal chiamante (oggi solo `AITricoProtocol/backend/trico_client.py`, configurabile via env `BRAND_ID`). Il middleware di logging in ScoreEngine lo persiste in ogni log di utilizzo; se assente, default `"unknown"` (mai bloccante/errore). La UI "ScoreEngine Metrics" deve filtrare/aggregare per `brand_id` fin da subito.
8. **Selezione ambiente PROD/TEST**: la dashboard è **una singola istanza deployata** con uno **switch a runtime in UI** (dropdown) che cambia l'ambiente attivo per la sessione corrente — non due deploy separati. Mapping ambiente→risorse (MongoDB piattaforma, MongoDB usage ScoreEngine) **configurabile** tramite env var `ENVIRONMENTS_CONFIG` (JSON), non hardcoded. Nessuna restrizione di permessi: tutti gli admin `dashboard_admins` vedono/switchano liberamente tra PROD e TEST.

## Contesto tecnico raccolto durante l'esplorazione (per non ri-fare grep)

### AITricoProtocol — endpoint admin da migrare (in `backend/server.py`)

| Endpoint | Righe circa | Collection Mongo |
|---|---|---|
| `require_admin` (dependency, whitelist email `ADMIN_EMAILS`) | 2563 | — |
| `GET/PATCH /api/admin/settings` | 2585-2679 | `system_settings` (doc `_id: "global"`) |
| `GET /api/admin/db-dump.zip` (da NON portare, eliminare) | 2592-2658 | tutte |
| `GET /api/admin/stats` / `_compute_admin_stats()` | 2682-2872 | `users`, `analyses`, `sales` |
| `POST /api/admin/health-check` — **NON migrato**, resta in AITricoProtocol (funzionalità utente, non admin) | 2893-2936 | `admin_health_reports` (cache 24h), usa `backend/admin_ai.py: analyze_business_health()` |
| `GET /api/admin/users` | 2938-2977 | `users` (esclude `password_hash`) |
| `POST /api/admin/set-plan` | 2979-2997 | `users` |
| `POST /api/admin/add-analyses` | 2999-3016 | `users` |
| `DELETE /api/admin/users/{user_id}` | 3018-3040+ | `users`, `analyses`, `sales`, `clients`, `coach_reports`, `observations_cache`, `password_reset_tokens` + foto R2 |

**Da NON rimuovere da server.py** (usate anche dal flusso utente finale, non solo dall'admin):
- `get_system_settings()` / `ensure_system_settings()` (righe ~2520-2550) — lette a riga 1271-1272 per il toggle cache osservazioni AI. Il documento `system_settings/global` resta condiviso: la UI di gestione si sposta, il consumo runtime resta in server.py.
- **Verificare con grep mirato prima di toccare**: `coaching_ai.py`/`coach_reports` — potrebbero essere usati anche da endpoint non-admin, non vanno rimossi per errore insieme ad `admin_ai.py`.

Costanti/helper da **duplicare** (non importare cross-repo) nel nuovo progetto, usati da `_compute_admin_stats` e dal flusso set-plan/add-analyses — da localizzare esattamente in `server.py` durante l'implementazione: `PLANS`, `build_activation_update`, `initial_subscription_fields`, `_cost_for_tokens`, `_ai_cost_model`, `AI_AVG_*_TOKENS`.

`backend/admin_ai.py`: importato **solo** da `server.py` (riga ~2868) — sicuro da spostare interamente ed eliminare dall'originale dopo il cutover.

`ADMIN_EMAILS` (env var, `backend/.env`): da rimuovere solo dopo conferma via grep che non sia usata altrove oltre `require_admin`.

### AITricoProtocol — frontend

- `frontend/src/pages/Admin.jsx` (999 righe) — unica pagina admin, nessun altro file `Admin*.jsx` o hook `useAdmin` nel repo.
- Routing in `frontend/src/App.js`: import `Admin` a riga 13, route `/admin` a riga 63, protetta solo da `<Protected>` (verifica autenticazione, NON ruolo — il check `is_admin` con redirect è dentro `Admin.jsx` stesso).
- Client API condiviso: `frontend/src/lib/api.js` (axios, baseURL `${REACT_APP_BACKEND_URL}/api`, interceptor Bearer token + logout automatico su 401).
- Context auth: `frontend/src/lib/auth.jsx` (localStorage `trico_user`, espone `user.is_admin`).
- Test da spostare: `backend/tests/test_admin_settings_toggle.py` (legge MongoDB direttamente per assert, pattern riusabile per il nuovo progetto).

### ScoreEngine/TricoProtocol — stato attuale

- Entry point: `/Users/andrianig/Develop/ScoreEngine/TricoProtocol/main.py`, porta da `TricoProtocol/config.py: PORT` (8100).
- Rate limiting: `slowapi.Limiter` (righe 16-17, 174, 177-178), limiti via env `RATE_LIMIT_DEFAULT` (30/min), `RATE_LIMIT_TRICO_SCORES` (10/min), `RATE_LIMIT_CONSULTATION` (5/min).
- Auth a due chiavi: `API_KEY_PUBLIC` (route pubbliche tipo `/trico_engine`, `/api/v1/product_match`, chiamate da AITricoProtocol) e `API_KEY_INTERNAL` (route sperimentali), middleware `require_api_key` righe 186-220.
- **Nessun DB oggi** (`requirements.txt` non include motor/pymongo/sqlalchemy) — solo `logging.getLogger("tricoprotocol")` testuale. Da qui la necessità di aggiungere `USAGE_MONGO_URL` e le librerie Mongo.
- Backend AITricoProtocol chiama ScoreEngine tramite `AITricoProtocol/backend/trico_client.py` + `trico_pipeline.py` (log solo testuale, `trico_pipeline.py:234-237`).
- In produzione (Railway), AITricoProtocol punta a `TRICOPROTOCOL_API_URL=scoreengine.railway.internal`; in locale `http://localhost:8100`.
- `docker-compose.yml` nel repo ScoreEngine: servizio `tricoprotocol`, porta `8100:8100`.

### Modello dati utenti AITricoProtocol (per riferimento query dirette)

Nessuno schema formale (MongoDB/Motor, documenti liberi validati solo in I/O via Pydantic). Documento `users` (creato in `server.py:354-363` + `initial_subscription_fields()` in `backend/subscription.py:144-161`):
```
{
  id, email, name, salon_name, password_hash, created_at,
  plan, subscription_status, billing_cycle,
  analyses_used_total, analyses_used_current_period,
  period_start, period_end, subscription_start, subscription_end, plan_activated_at,
  paypal_subscription_id, stripe_subscription_id, stripe_price_id, cancelled_at
}
```
Nessun campo "role": l'unico ruolo è l'appartenenza a `ADMIN_EMAILS` (env var), verificata da `require_admin`. Indici Mongo su `users`: `email` (unique), `id` (unique), creati in `ensure_indexes()` (`server.py:3102`, righe 3124-3125).

## Piano di implementazione (dettaglio completo)

### Struttura da creare

```
trico-admin-console/
├── backend/
│   ├── server.py                 # FastAPI, api = APIRouter(prefix="/api")
│   ├── auth.py                   # JWT proprio (pattern da AITricoProtocol/backend/auth.py), DASHBOARD_JWT_SECRET dedicato
│   ├── admin_store.py             # CRUD credenziali dashboard_admins
│   ├── environments.py             # NUOVO — carica ENVIRONMENTS_CONFIG (JSON), registry client Motor per ambiente (prod/test)
│   ├── db_platform.py             # ex connessione singola MONGO_URL — ora risolta per-ambiente tramite environments.py
│   ├── db_scoreengine.py          # ex connessione singola USAGE_MONGO_URL — ora risolta per-ambiente tramite environments.py
│   ├── routes_auth.py             # POST /api/auth/login
│   ├── routes_users.py            # GET /api/users, POST set-plan, POST add-analyses, DELETE /api/users/{id}
│   ├── routes_settings.py         # GET/PATCH /api/settings (system_settings/global)
│   ├── routes_stats.py            # GET /api/stats — ⚠️ NON include più POST /api/health-check, vedi nota in cima al file
│   ├── routes_scoreengine.py      # GET /api/scoreengine/usage (query nuovo Mongo dedicato, filtri per brand_id)
│   ├── admin_ai.py                 # ⚠️ DA RIVALUTARE — se health-check resta in AITricoProtocol, admin_ai.py probabilmente NON va spostato qui
│   ├── scripts/create_admin.py     # provisioning primo admin (no endpoint pubblico di registrazione)
│   ├── requirements.txt             # include boto3 (o equivalente S3-compatible) per client R2 per-ambiente
│   └── tests/test_settings_toggle.py   # ex test_admin_settings_toggle.py, adattato
└── frontend/
    ├── src/App.js                  # routing: /login, /users, /stats, /settings, /scoreengine-metrics
    ├── src/pages/{Login,Users,Stats,Settings,ScoreEngineMetrics}.jsx
    └── src/lib/{api.js,auth.jsx}    # client/context indipendenti da AITricoProtocol
```

### Autenticazione dashboard
- Nuova collection `dashboard_admins` (`id, email, password_hash, name, created_at, is_active, last_login_at`), ospitata in `TricoScoreEngine_<env>` (`DASHBOARD_MONGO_URL`) — lo stesso MongoDB usato da ScoreEngine per `usage_logs`, non un DB dedicato: un'unica collection non giustifica l'effort di propagare/replicare un cluster a parte.
- Pattern bcrypt+JWT da `AITricoProtocol/backend/auth.py` (righe 1-46), ma `DASHBOARD_JWT_SECRET` distinto (token non intercambiabili tra progetti).
- Dependency `get_current_admin` (non serve whitelist aggiuntiva).
- Primo admin: script one-off `backend/scripts/create_admin.py`, nessun endpoint pubblico di registrazione.

### Selezione ambiente PROD/TEST (nuova sezione)

**Configurazione**: nuovo modulo `backend/environments.py`, carica una mappa ambiente→risorse da env var `ENVIRONMENTS_CONFIG` (JSON), es.:
```json
{
  "prod": {
    "mongo_url": "mongodb+srv://.../prod_db",
    "usage_mongo_url": "mongodb+srv://.../TricoScoreEngine_prod",
    "r2_account_id": "...", "r2_access_key_id": "...", "r2_secret_access_key": "...", "r2_bucket": "hair-protocol-photos-prod"
  },
  "test": {
    "mongo_url": "mongodb+srv://.../test_db",
    "usage_mongo_url": "mongodb+srv://.../TricoScoreEngine_test",
    "r2_account_id": "...", "r2_access_key_id": "...", "r2_secret_access_key": "...", "r2_bucket": "hair-protocol-photos-test"
  }
}
```
I campi `r2_*` ricalcano i nomi (non i valori — sono segreti, non copiarli in file di progetto) delle env var già presenti in `AITricoProtocol/backend/.env`: `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET` (più `R2_ENABLED`, `R2_FALLBACK_TO_MONGO` come reference). Servono perché `DELETE /api/users/{id}` elimina in cascata anche le foto R2 collegate alle analisi dell'utente — il nuovo progetto deve cancellare dal bucket R2 corretto in base all'ambiente selezionato, non da un bucket fisso.

`DASHBOARD_MONGO_URL` (store `dashboard_admins`) e `DASHBOARD_JWT_SECRET` restano **unici, non per-ambiente** — l'autenticazione della dashboard non dipende da quale ambiente dati si sta visualizzando. `DASHBOARD_MONGO_URL` punta oggi a `TricoScoreEngine_test` (unico ambiente ScoreEngine configurato finora); quando esisterà anche `TricoScoreEngine_prod`, va deciso esplicitamente su quale dei due far vivere `dashboard_admins` (verosimilmente prod, come sorgente di verità stabile per il login).

**Backend**: all'avvio, `environments.py` istanzia un client Motor per ciascun ambiente (sia `mongo_url` che `usage_mongo_url`) **e un client S3/boto3 verso R2** (da `r2_account_id`/`r2_access_key_id`/`r2_secret_access_key`/`r2_bucket` dello stesso blocco) in un registry `{"prod": {mongo, usage_mongo, r2_client, r2_bucket}, "test": {...}}`. Ogni richiesta alle route dati (`routes_users.py`, `routes_settings.py`, `routes_stats.py`, `routes_scoreengine.py`) legge l'ambiente da header `X-Environment: prod|test` (default `prod`), usato per selezionare le risorse giuste dal registry. Valore non riconosciuto → 400.

**Cascata delete utente**: `routes_users.py: DELETE /api/users/{id}` deve riscrivere la logica equivalente al modulo `photo_storage` di AITricoProtocol (oggi in `server.py`, invocato dalla cascata a riga ~3018-3040) puntando al client R2 e al bucket **dell'ambiente selezionato**, non a un bucket fisso — altrimenti si rischia di cancellare (o tentare di cancellare) foto nel bucket sbagliato.

**Frontend**: nuovo componente "Environment Switcher" (dropdown sempre visibile in topbar), stato persistito in `localStorage` (`trico_dashboard_env`, default `"prod"`). L'axios client (`src/lib/api.js`) allega l'header `X-Environment` a ogni richiesta via interceptor. Banner/badge visivo quando l'ambiente attivo è diverso da PROD, per evitare azioni distruttive (es. delete utente) sull'ambiente sbagliato per errore.

**Permessi**: nessuna restrizione — tutti gli admin `dashboard_admins` vedono/switchano liberamente tra PROD e TEST (nessun campo `allowed_environments`).

**Impatto ScoreEngine**: se ScoreEngine viene deployato in due istanze (prod/test), ciascuna scrive nel proprio `usage_mongo_url` dedicato secondo `ENVIRONMENTS_CONFIG`; nessuna modifica al middleware di logging descritto sotto — la separazione avviene solo a livello di quale MongoDB la dashboard interroga.

### Modifiche a ScoreEngine/TricoProtocol/main.py

1. Nuovo MongoDB dedicato `TricoScoreEngine_<env>` — aggiungere `motor`/`pymongo` a `requirements.txt`, nuovo modulo `TricoProtocol/usage_db.py`, env var `USAGE_MONGO_URL`.
2. Header multi-brand `X-Brand-Id`: da inviare da `AITricoProtocol/backend/trico_client.py` (nuovo env `BRAND_ID=medavita`). Se assente lato ScoreEngine → `brand_id: "unknown"`, mai bloccante.
3. Middleware `@app.middleware("http")` registrato dopo `require_api_key` (righe 186-220), esclude `/health`, scrive **async/fire-and-forget** (`asyncio.create_task`):
   ```
   { id, timestamp, endpoint, method, status_code, latency_ms, caller_key_type (public/internal),
     brand_id, client_ip, rate_limited, id_analysis, utente, request, response }
   ```
   nella collection `usage_logs`. Riusa `_client_ip()` esistente (riga 165).
   `id_analysis`/`utente` (email) arrivano da header opzionali `X-Analysis-Id`/`X-User-Email`,
   inviati da `AITricoProtocol/backend/trico_client.py` con lo stesso pattern di `X-Brand-Id`
   (`None` se il chiamante non li invia). `request`/`response` sono valorizzati **solo per
   `POST /trico_engine`** via `request.state` impostato dall'endpoint stesso (non intercettati
   in middleware): `request` contiene solo i campi form testuali del survey (mai i byte delle 3
   immagini caricate), `response` è l'intero output di `/trico_engine` (già ridotto, niente
   immagini/base64, quindi sicuro da loggare per intero).
4. Nessun endpoint `/metrics` intermedio necessario — la dashboard interroga direttamente `TricoScoreEngine_<env>.usage_logs`. Valutare in implementazione se comunque preferibile un endpoint `GET /metrics` protetto da `API_KEY_INTERNAL` per non esporre le credenziali Mongo dedicate al servizio dashboard.
5. Vista dashboard "ScoreEngine Metrics": filtro/aggregazione per `brand_id` fin da subito.

### Modifiche su AITricoProtocol (cutover finale, solo dopo validazione Fase C)

**Backend** (`backend/server.py`):
- Rimuovere: `require_admin` (2563), `AdminSetPlanBody`/`AdminAddAnalysesBody`/`AdminSettingsPatch` (2568-2583, grep di non-uso prima), route `/admin/*` (2585-3040 circa) **ESCLUSO `POST /admin/health-check`** (⚠️ vedi nota in cima — probabilmente resta in AITricoProtocol, da confermare).
- NON rimuovere `get_system_settings()`/`ensure_system_settings()`.
- Grep mirato su `coaching_ai`/`coach_reports` prima di toccare import vicini ad `admin_ai`.
- `backend/admin_ai.py`: **NON eliminare/spostare** finché non si conferma il perimetro esatto di `health-check` — se resta funzionalità utente di AITricoProtocol, `admin_ai.py` resta al suo posto (eventualmente da rinominare/spostare fuori dal namespace "admin" dentro lo stesso repo, non da migrare al nuovo progetto).
- Rimuovere `ADMIN_EMAILS` da `.env` solo dopo conferma non-uso altrove.

**Frontend**:
- Rimuovere `frontend/src/pages/Admin.jsx`.
- Rimuovere import (riga 13) e route `/admin` (riga 63) da `frontend/src/App.js`.
- Grep `"/admin"` in `frontend/src/` per link/menu residui.

**Test**: spostare `backend/tests/test_admin_settings_toggle.py` → `trico-admin-console/backend/tests/test_settings_toggle.py`, riscritto contro i nuovi endpoint.

### Deploy (Railway)

Nuovo progetto Railway separato:
- Servizio backend `trico-admin-console` — env: `ENVIRONMENTS_CONFIG` (JSON con mapping prod/test → `mongo_url`/`usage_mongo_url`, vedi sezione "Selezione ambiente" sopra), `DASHBOARD_MONGO_URL` (proprio, unico non per-ambiente), `DASHBOARD_JWT_SECRET` (unico non per-ambiente).
- Servizio frontend `trico-admin-console-web` — env: `REACT_APP_BACKEND_URL`.
- ScoreEngine: se esistono istanze separate PROD/TEST, ciascuna ha il proprio `USAGE_MONGO_URL` (valore che deve combaciare con quello indicato nel rispettivo blocco di `ENVIRONMENTS_CONFIG` sulla dashboard).
- Da verificare: se il private networking Railway consente di raggiungere entrambi i MongoDB (prod e test) e le eventuali due istanze ScoreEngine da un progetto Railway separato, o se serve connection string pubbliche autenticate.

### Ordine di esecuzione

1. **Fase A**: creare `trico-admin-console`, implementare auth + tutte le route dati-piattaforma contro Mongo di AITricoProtocol (zero modifiche ai repo esistenti). Deploy su nuovo progetto Railway.
2. **Fase B**: aggiungere middleware + nuovo Mongo dedicato + header brand a ScoreEngine (additivo, nessuna modifica alla logica esistente). Verificare rate-limiting e API-key flow intatti.
3. **Fase C**: validare end-to-end la nuova dashboard (login, users, stats, settings, metriche ScoreEngine per brand) mantenendo `Admin.jsx` ancora attivo come fallback.
4. **Fase D — Cutover**: rimuovere `/admin/*` da `server.py`, `admin_ai.py`, `Admin.jsx`, route in `App.js`; spostare il test; deploy AITricoProtocol aggiornato.
5. **Fase E**: pulizia (`ADMIN_EMAILS` da env se confermato inutilizzato), aggiornamento documentazione.

### Verifica end-to-end

- **Dashboard backend**: login corretto/errato → JWT/401; `GET /api/users` senza `password_hash`; `set-plan`/`add-analyses`/`delete` verificati su Mongo (incluse le 6 collection della cascata delete) **e verifica che le foto R2 dell'utente eliminato spariscano dal bucket dell'ambiente corretto** (prod vs test, senza toccare l'altro bucket); `GET/PATCH /api/settings` con verifica effetto cross-repo sul comportamento cache di AITricoProtocol; confronto numerico `GET /api/stats` vs il vecchio `/admin/stats` prima della rimozione.
- **ScoreEngine**: chiamare endpoint reali (`/trico_engine`, `/api/v1/product_match`, `/api/trico_scores`) e verificare entry in `usage_logs` con status/latenza coerenti e `brand_id: "medavita"`; verificare `brand_id: "unknown"` se header assente (nessun errore); verificare log anche per 401/429.
- **Dashboard frontend**: login, vista Users con azioni riflesse subito, vista ScoreEngine Metrics con dati reali filtrabili per brand.
- **Environment switcher**: cambiare ambiente da UI e verificare che tutte le viste (Users, Stats, Settings, ScoreEngine Metrics) mostrino dati del Mongo corretto (prod vs test); verificare badge/banner visivo per ambiente non-prod; verificare che un header `X-Environment` con valore non configurato in `ENVIRONMENTS_CONFIG` ritorni 400.
- **Post-cutover AITricoProtocol**: `/admin` ritorna 404/redirect; `pytest backend/tests/` verde; smoke test flusso cliente principale (login, nuova analisi, dashboard cliente).

### Punti da verificare in corso d'opera (non bloccanti per l'avvio)
- Grep su `coaching_ai`/`coach_reports` in `server.py` prima di rimuovere import vicini ad `admin_ai`.
- Localizzare esattamente `PLANS`, `build_activation_update`, `initial_subscription_fields`, `_cost_for_tokens`, `_ai_cost_model` in `server.py` per duplicarli correttamente.
- Confermare in fase di deploy la raggiungibilità cross-project Railway dei MongoDB coinvolti.

## Come riavviare l'ambiente di test locale

Per rieseguire i test locali della sessione 2026-07-13 (Mongo Docker + venv 3.11):

```bash
# 1. MongoDB locale (container "trico-test-mongo", porta 27117)
docker run -d --name trico-test-mongo -p 27117:27017 mongo:7

# 2. Backend (venv Python 3.11 già creato in backend/.venv)
cd backend
export DASHBOARD_JWT_SECRET="local-test-secret-not-for-prod"
export DASHBOARD_MONGO_URL="mongodb://localhost:27117/TricoScoreEngine_test"
export LLM_PROVIDER="mock"
export ENVIRONMENTS_CONFIG='{"test":{"mongo_url":"mongodb://localhost:27117/aitrico_test","usage_mongo_url":"mongodb://localhost:27117/TricoScoreEngine_test","r2_account_id":"","r2_access_key_id":"","r2_secret_access_key":"","r2_bucket":""}}'
.venv/bin/uvicorn server:app --host 0.0.0.0 --port 8200

# Variante usata più avanti nella sessione: "mongo_url" ripuntato al vero
# MongoDB di test di AITricoProtocol (valore reale in AITricoProtocol/backend/.env,
# chiave MONGO_URL) invece del Mongo Docker isolato — usare quella connection
# string reale (NON committarla in chiaro qui) per rivedere i dati reali di test.

# 3. Provisioning admin di test (una tantum)
.venv/bin/python -m scripts.create_admin admin@example.com "Test Admin"
# credenziali usate nella sessione: admin@example.com / TestAdmin123

# 4. Frontend
cd ../frontend
echo "VITE_BACKEND_URL=http://localhost:8200" > .env
npx vite --port 3100
```

Nota: la porta 8100 di default (usata anche da ScoreEngine) risultava occupata da un altro processo Docker su questa macchina — da qui la scelta di 8200 per il backend dashboard nei test locali. In produzione le porte sono irrilevanti (Railway assegna le proprie).

## Prossimi passi per riprendere

1. ~~Uscire da plan mode / ottenere approvazione esplicita del piano.~~ ✅ fatto
2. ~~Fase A: bootstrap del progetto, auth indipendente, provisioning primo admin.~~ ✅ fatto
3. ~~Fase B: middleware ScoreEngine + header brand + Mongo dedicato.~~ ✅ fatto
4. ~~Test locale end-to-end (Mongo Docker).~~ ✅ fatto, vedi sezione sopra
5. **Prossimo**: verifica manuale dell'interfaccia in un vero browser (http://localhost:3100 se l'ambiente locale è ancora attivo).
6. Poi: deploy reale su Railway (nuovo progetto separato, un MongoDB dedicato `TricoScoreEngine_<env>` condiviso da `dashboard_admins` e `usage_logs` — niente cluster separato per la sola collection admin — più `ENVIRONMENTS_CONFIG` con le connection string vere di prod/test), con conferma esplicita dell'utente prima di ogni azione che tocca infrastruttura condivisa/produzione.
7. Solo dopo validazione Fase C completa su Railway: Fase D (cutover, rimozione `/admin/*` da AITricoProtocol) ed E (pulizia).
