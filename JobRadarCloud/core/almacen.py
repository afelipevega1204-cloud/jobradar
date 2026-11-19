"""Guarda las vacantes en data/vacantes.json (vive en tu repositorio de GitHub)."""
import json
from pathlib import Path
from datetime import datetime

RAIZ = Path(__file__).resolve().parent.parent
VAC = RAIZ / "data" / "vacantes.json"

def cargar_local():
    try: return json.loads(VAC.read_text(encoding="utf-8")).get("vacantes", [])
    except Exception: return []

def guardar_local(lista):
    VAC.parent.mkdir(exist_ok=True)
    VAC.write_text(json.dumps({"vacantes": lista}, ensure_ascii=False, indent=1, default=str), encoding="utf-8")

def a_fecha(s): return datetime.fromisoformat(s) if isinstance(s, str) else s
