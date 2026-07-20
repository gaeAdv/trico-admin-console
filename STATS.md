# Statistiche piattaforma — GET /stats

Riferimento per le formule di calcolo esposte da `backend/routes_stats.py`
(`_compute_admin_stats`), consumate da `frontend/src/pages/Stats.jsx`.
Da tenere aggiornato ad ogni revisione delle statistiche.

| Statistica | Formula |
|---|---|
| `total_users` | count(`users`) |
| `basic_users` | count(`users` con `plan="basic"` e `subscription_status` in [active, cancelled]) |
| `pro_users` | count(`users` con `plan="pro"` e `subscription_status` in [active, cancelled]) |
| `paid_users` | `basic_users + pro_users` |
| `total_analyses` | count(`analyses`) |
| `total_products_sold` | count(`sales`) |
| `mrr_eur` | `basic_users × prezzo_basic + pro_users × prezzo_pro` |
| `conversion_rate` | `paid_users / total_users × 100` |
| `churn_rate` | `count(users con subscription_status="cancelled") / paid_users × 100` |
| `arpu_eur` | `mrr_eur / paid_users` |
| `avg_analyses_per_user` | `total_analyses / total_users` |
| `inactive_users` | `total_users − count(utenti distinti con almeno 1 analisi negli ultimi 7 giorni)` |
| `mrr_growth_eur` | somma `prezzo_piano` per ogni utente basic/pro attivato negli ultimi 30 giorni (in base a `plan_activated_at`, o `subscription_start` se il primo è vuoto) |
| `followups_done` | count(`analyses` con `tipo_analisi="followup"`) |
| `followups_pending` | count di coppie (client_id, user_id) la cui ultima analisi è più vecchia di 30 giorni ed **non** è un followup |
| `avg_basic_usage` | media di (n. analisi per utente) sugli utenti con `plan="basic"` |
| `avg_pro_usage` | media di (n. analisi per utente) sugli utenti con `plan="pro"` |
| `ai_total_cost_eur`* | somma di `cost_usd` su **tutti** i documenti di `usage_logs` (ScoreEngine, `env.usage_db`) |
| `ai_monthly_cost_eur`* | somma di `cost_usd` su `usage_logs` con `timestamp ≥ oggi − 30 giorni` |
| `estimated_profit_eur` | `mrr_eur − ai_monthly_cost_eur` |

\* nonostante il suffisso `_eur` nel nome del campo, il valore è in **USD**
(così come persistito in `usage_logs.cost_usd` dallo ScoreEngine, calcolato
da `llm_pricing.compute_cost_usd`). Solo il frontend (`Stats.jsx`) lo
etichetta correttamente come USD — il nome del campo backend non è stato
rinominato per non rompere eventuali consumer esterni.

## Nota storica

Fino al 2026-07-20 `ai_total_cost_eur`/`ai_monthly_cost_eur` erano una
**stima** basata su token medi per analisi/followup (costanti
`AI_COST_PER_1K_INPUT_EUR`, `AI_AVG_INPUT_TOKENS`, ecc., rimosse). Ora sono
la somma dei costi reali persistiti per singola chiamata AI dallo ScoreEngine
in `usage_logs.cost_usd` — niente più stima, dato effettivo.
