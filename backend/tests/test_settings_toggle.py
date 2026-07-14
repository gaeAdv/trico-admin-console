"""Ex backend/tests/test_admin_settings_toggle.py di AITricoProtocol,
adattato ai nuovi endpoint /api/settings del backend dashboard.

Nota: il vecchio T2 ("non-admin → 403") non ha equivalente qui — nel nuovo
modello ogni utente in dashboard_admins È admin per definizione (nessuna
whitelist), quindi il test copre invece "nessun token / token invalido → 401".
Il vecchio T4 (gate nel background task `_run_ai_pipeline_background`)
NON va migrato: testa logica che resta in AITricoProtocol/backend/server.py,
non la gestione del toggle — resta nella test suite di AITricoProtocol.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

API = os.environ.get("DASHBOARD_API_URL", "http://localhost:8000").rstrip("/") + "/api"
TEST_ADMIN_EMAIL = os.environ["TEST_DASHBOARD_ADMIN_EMAIL"]
TEST_ADMIN_PASSWORD = os.environ["TEST_DASHBOARD_ADMIN_PASSWORD"]
ENV_HEADER = {"X-Environment": os.environ.get("TEST_ENVIRONMENT", "test")}


def _login():
    r = requests.post(f"{API}/auth/login", json={"email": TEST_ADMIN_EMAIL, "password": TEST_ADMIN_PASSWORD})
    r.raise_for_status()
    return r.json()["token"]


def test_get_settings_as_admin():
    tok = _login()
    r = requests.get(f"{API}/settings", headers={"Authorization": f"Bearer {tok}", **ENV_HEADER})
    assert r.status_code == 200, f"got {r.status_code}: {r.text}"
    body = r.json()
    print(f"  settings: {body}")
    assert "observations_cache_enabled" in body


def test_no_token_unauthorized():
    r_get = requests.get(f"{API}/settings", headers=ENV_HEADER)
    r_patch = requests.patch(f"{API}/settings", json={"observations_cache_enabled": False}, headers=ENV_HEADER)
    print(f"  no-token  GET={r_get.status_code}  PATCH={r_patch.status_code}")
    assert r_get.status_code in (401, 403)
    assert r_patch.status_code in (401, 403)


def test_patch_toggle_off_and_back():
    tok = _login()
    h = {"Authorization": f"Bearer {tok}", **ENV_HEADER}
    r = requests.patch(f"{API}/settings", json={"observations_cache_enabled": False}, headers=h)
    assert r.status_code == 200
    body = r.json()
    print(f"  after PATCH False: {body}")
    assert body["observations_cache_enabled"] is False
    r = requests.get(f"{API}/settings", headers=h)
    assert r.json()["observations_cache_enabled"] is False
    r = requests.patch(f"{API}/settings", json={"observations_cache_enabled": True}, headers=h)
    assert r.status_code == 200
    assert r.json()["observations_cache_enabled"] is True
    print(f"  after PATCH True:  {r.json()}")


def test_unknown_environment_rejected():
    tok = _login()
    r = requests.get(f"{API}/settings", headers={"Authorization": f"Bearer {tok}", "X-Environment": "does-not-exist"})
    assert r.status_code == 400, f"expected 400, got {r.status_code}: {r.text}"


def main():
    tests = [
        ("GET /settings come admin", test_get_settings_as_admin),
        ("Nessun token → 401/403", test_no_token_unauthorized),
        ("PATCH toggle off→on", test_patch_toggle_off_and_back),
        ("Ambiente sconosciuto → 400", test_unknown_environment_rejected),
    ]
    fails = 0
    for label, fn in tests:
        print(f"\n=== {label} ===")
        try:
            fn()
            print("  PASS ✅")
        except AssertionError as e:
            print(f"  FAIL ❌ {e}")
            fails += 1
        except Exception as e:
            print(f"  ERROR ⚠ {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
            fails += 1
    print()
    if fails:
        print(f"{fails}/{len(tests)} test FALLITI")
        return 1
    print(f"Tutti i {len(tests)} test PASS ✅")
    return 0


if __name__ == "__main__":
    sys.exit(main())
