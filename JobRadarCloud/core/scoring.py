"""MATCH (qué tanto encajas), FRESCURA (qué tan nueva es) y PRIORIDAD (qué aplicar primero)."""
import re, difflib
from datetime import datetime, timezone
from pathlib import Path
import yaml

PERFIL = yaml.safe_load((Path(__file__).resolve().parent.parent / "perfil.yaml").read_text(encoding="utf-8"))

def _norm(t):
    t = (t or "").lower()
    for a, b in zip("áéíóúñ", "aeioun"):
        t = t.replace(a, b)
    return re.sub(r"\s+", " ", t)

def puntaje_titulo(titulo):
    """0-100: parecido del título con tus cargos objetivo."""
    t = _norm(titulo); mejor = 0.0
    tw = set(re.findall(r"\w+", t))
    for c in PERFIL["cargos_objetivo"]:
        c = _norm(c); cw = set(re.findall(r"\w+", c))
        overlap = len(tw & cw) / max(len(cw), 1)
        ratio = difflib.SequenceMatcher(None, t, c).ratio()
        mejor = max(mejor, 0.65 * overlap + 0.35 * ratio)
    return min(100, round(mejor * 100))

def calcular_match(titulo, descripcion="", ubicacion=""):
    texto = _norm(f"{titulo} {descripcion}")
    coinciden, faltan, peso_ok, peso_total = [], [], 0, 0
    for nombre, s in PERFIL["skills"].items():
        peso_total += s["peso"]
        if any(_norm(p) in texto for p in s["palabras"]):
            coinciden.append(nombre); peso_ok += s["peso"]
        else:
            faltan.append(nombre)
    p_titulo = puntaje_titulo(titulo)
    p_skills = 100 * peso_ok / max(peso_total * 0.45, 1)   # con ~45% de tus skills ya es 100
    p_skills = min(100, p_skills)
    loc = _norm(ubicacion + " " + descripcion[:400])
    p_loc = 100 if any(_norm(u) in loc for u in PERFIL["ubicaciones_ok"]) else (60 if not ubicacion else 30)

    if len(descripcion) < 250:      # alerta de correo: casi solo hay título
        match = 0.80 * p_titulo + 0.10 * p_skills + 0.10 * p_loc
        faltan = []                 # sin descripción no podemos afirmar qué falta
    else:
        match = 0.45 * p_titulo + 0.40 * p_skills + 0.15 * p_loc
    if any(x in _norm(titulo) + " " for x in PERFIL["excluir_titulo"]):
        match = min(match, 35)
    return round(match), coinciden, faltan

_CURVA = [(0, 100), (15, 97), (30, 90), (60, 80), (180, 60), (720, 35), (1440, 20), (4320, 5)]

def minutos_desde(fecha):
    return max(0, (datetime.now(timezone.utc) - fecha).total_seconds() / 60)

def frescura(fecha):
    m = minutos_desde(fecha)
    for (x0, y0), (x1, y1) in zip(_CURVA, _CURVA[1:]):
        if m <= x1:
            return round(y0 + (y1 - y0) * (m - x0) / (x1 - x0))
    return 0

def prioridad(match, fecha, ubicacion=""):
    remoto = 100 if re.search(r"remot", _norm(ubicacion)) else 50
    return round(0.55 * match + 0.40 * frescura(fecha) + 0.05 * remoto)

def nivel(match, fecha):
    m = minutos_desde(fecha)
    if match < PERFIL["alertas"]["match_minimo"]:
        return ("BAJO MATCH", "gris")
    if m <= 15: return ("ULTRA", "rojo")
    if m <= 60: return ("MUY ALTA", "naranja")
    if m <= 180: return ("ALTA", "verde")
    if m <= 1440: return ("NORMAL", "amarillo")
    return ("SECUNDARIA", "gris")

def texto_edad(fecha):
    m = int(minutos_desde(fecha))
    if m < 60: return f"{m} min"
    if m < 1440: return f"{m // 60} h {m % 60:02d} min"
    return f"{m // 1440} d"
