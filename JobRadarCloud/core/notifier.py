"""Envía la alerta a Telegram con el botón que abre directo la vacante."""
import html, requests
from .scoring import texto_edad, nivel

def enviar(cfg, v, prio):
    tok, chat = cfg["telegram"]["token"], cfg["telegram"]["chat_id"]
    etiqueta, _ = nivel(v["match"], v["publicada"])
    reloj = "Publicada" if v["hora_exacta"] else "Detectada"
    ok = " · ".join(v["coinciden"][:6]) or "—"
    falta = " · ".join(v["faltan"][:3])
    e = html.escape
    txt = (f"🔥 <b>{etiqueta} · {reloj.upper()} HACE {e(texto_edad(v['publicada']).upper())}</b>\n\n"
           f"<b>{e(v['titulo'])}</b>\n🏢 {e(v['empresa'] or '—')}\n📍 {e(v['ubicacion'] or '—')}\n\n"
           f"🎯 Match: <b>{v['match']}%</b>   ⚡ Prioridad: <b>{prio}</b>\n"
           f"✅ {e(ok)}\n" + (f"⚠️ Falta: {e(falta)}\n" if falta else ""))
    kb = {"inline_keyboard": [[{"text": "🚀 POSTULAR AHORA", "url": v["url"]}]]}
    r = requests.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                      json={"chat_id": chat, "text": txt, "parse_mode": "HTML",
                            "reply_markup": kb, "disable_web_page_preview": True}, timeout=20)
    r.raise_for_status()

def probar(cfg):
    tok, chat = cfg["telegram"]["token"], cfg["telegram"]["chat_id"]
    r = requests.post(f"https://api.telegram.org/bot{tok}/sendMessage",
                      json={"chat_id": chat, "text": "✅ JobRadar conectado. Aquí te llegarán las vacantes.",
                            "reply_markup": {"inline_keyboard": [[{"text": "🚀 Abrir LinkedIn Jobs", "url": "https://www.linkedin.com/jobs/"}]]}},
                      timeout=20)
    print(r.status_code, r.text[:300])
