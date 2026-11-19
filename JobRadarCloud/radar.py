"""Lo ejecuta GitHub Actions cada ~5 minutos. Tú no tienes que correrlo.
Lee la configuración de los "Secrets" de GitHub."""
import os, sys
from datetime import datetime, timezone
import yaml
from core import sources, notifier, almacen
from core.scoring import calcular_match, prioridad, minutos_desde, PERFIL

def lista(nombre):
    return [x.strip() for x in os.getenv(nombre, "").split(",") if x.strip()]

CFG = {
    "telegram": {"token": os.getenv("TELEGRAM_TOKEN", ""), "chat_id": os.getenv("TELEGRAM_CHAT_ID", "")},
    "correo": {"activo": bool(os.getenv("GMAIL_USUARIO")), "servidor_imap": "imap.gmail.com",
               "usuario": os.getenv("GMAIL_USUARIO", ""), "clave_de_aplicacion": os.getenv("GMAIL_CLAVE_APP", ""),
               "remitente_linkedin": "linkedin.com", "revisar_ultimos_dias": 2},
}
HORAS_MAX = 72

def main():
    if "--probar" in sys.argv:
        notifier.probar(CFG); return
    guardadas = almacen.cargar_local()
    ids = {v["id"] for v in guardadas}
    primera = len(guardadas) == 0
    vac = []
    try: vac += sources.linkedin_correo(CFG)
    except Exception as e: print("[Correo]", e)
    vac += sources.lever(lista("EMPRESAS_LEVER"))
    vac += sources.greenhouse(lista("EMPRESAS_GREENHOUSE"))

    nuevas = alertas = 0
    for v in vac:
        if not v.get("url") or v["id"] in ids: continue
        if minutos_desde(v["publicada"]) > HORAS_MAX * 60: continue
        v["match"], v["coinciden"], v["faltan"] = calcular_match(v["titulo"], v["descripcion"], v["ubicacion"])
        v["detectada"] = datetime.now(timezone.utc).isoformat()
        p = prioridad(v["match"], v["publicada"], v["ubicacion"]); a = PERFIL["alertas"]
        v["notificada"] = False
        if v["match"] >= a["match_minimo"] and p >= a["prioridad_minima"] and (not primera or minutos_desde(v["publicada"]) <= 60):
            try: notifier.enviar(CFG, v, p); v["notificada"] = True; alertas += 1
            except Exception as e: print("[Telegram]", e)
        v["publicada"] = v["publicada"].isoformat(); v["descripcion"] = v["descripcion"][:1500]
        guardadas.append(v); ids.add(v["id"]); nuevas += 1

    # limpia lo viejo
    guardadas = [v for v in guardadas if minutos_desde(almacen.a_fecha(v["publicada"])) <= HORAS_MAX * 60]
    almacen.guardar_local(guardadas)
    print(f"revisadas {len(vac)} · nuevas {nuevas} · alertas {alertas} · en radar {len(guardadas)}")

if __name__ == "__main__":
    main()
