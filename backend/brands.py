"""Config statica multi-brand per la validazione di `users.brand_id` e il
dropdown nel form utente della console.

Copia ridotta (solo id/name/is_active — qui non serve catalog_path/theme)
di AITricoProtocol/backend/data/brands.json. Repo separati, nessun import
cross-repo (convenzione già in uso nel progetto): quando aggiungi un brand
in AITricoProtocol, aggiungilo anche qui. Pochi brand (max 4-5 a regime,
oggi solo "MDV01"/Medavita), quindi il rischio di disallineamento è basso.

L'id (es. "MDV01") è un codice opaco, non il nome parlante — il nome
visibile (es. "Medavita") sta nel campo `name`."""
from __future__ import annotations

import json
from pathlib import Path

_BRANDS_PATH = Path(__file__).parent / "brands.json"

with open(_BRANDS_PATH, encoding="utf-8") as _fh:
    _BRANDS: dict[str, dict] = json.load(_fh)

DEFAULT_BRAND_ID = "MDV01"


def is_valid_brand(brand_id: str) -> bool:
    return brand_id in _BRANDS


def available_brands(active_only: bool = True) -> list[dict]:
    items = _BRANDS.items()
    if active_only:
        items = ((b, cfg) for b, cfg in items if cfg.get("is_active", True))
    return sorted(({"id": b, "name": cfg.get("name", b)} for b, cfg in items), key=lambda x: x["id"])
