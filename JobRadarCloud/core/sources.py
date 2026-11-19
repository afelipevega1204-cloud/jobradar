"""Fuentes de vacantes (todas legítimas, sin hacer scraping de LinkedIn):
 1) Correos de alertas de LinkedIn que llegan a TU buzón  -> link directo a LinkedIn
 2) API pública de Lever      -> hora exacta de publicación
 3) API pública de Greenhouse -> hora exacta de publicación
"""
import email, imaplib, re, html
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import requests

# ---------------------------------------------------------------- 1) LinkedIn por correo
class _Anclas(HTMLParser):
    def __init__(self):
        super().__init__(); self.items, self._href, self._txt = [], None, []
    def handle_starttag(self, tag, attrs):
        if tag == "a": self._href, self._txt = dict(attrs).get("href", ""), []
    def handle_data(self, d):
        if self._href is not None: self._txt.append(d)
    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            self.items.append((self._href, " ".join(" ".join(self._txt).split()))); self._href = None

_ID = re.compile(r"linkedin\.com/(?:comm/)?jobs/view/(\d+)")

def _cuerpo_html(msg):
    for parte in msg.walk():
        if parte.get_content_type() == "text/html":
            return parte.get_payload(decode=True).decode(parte.get_content_charset() or "utf-8", "ignore")
    return ""

def linkedin_correo(cfg):
    c = cfg["correo"]
    if not c.get("activo"): return []
    box = imaplib.IMAP4_SSL(c["servidor_imap"]); box.login(c["usuario"], c["clave_de_aplicacion"])
    box.select("INBOX", readonly=True)        # solo lectura: no marca nada como leído
    desde = (datetime.now() - timedelta(days=c.get("revisar_ultimos_dias", 2))).strftime("%d-%b-%Y")
    _, data = box.search(None, f'(FROM "{c["remitente_linkedin"]}" SINCE {desde})')
    vacantes = []
    for num in data[0].split()[-60:]:
        _, raw = box.fetch(num, "(BODY.PEEK[])")
        msg = email.message_from_bytes(raw[0][1])
        try: llegada = parsedate_to_datetime(msg["Date"]).astimezone(timezone.utc)
        except Exception: llegada = datetime.now(timezone.utc)
        p = _Anclas(); p.feed(_cuerpo_html(msg))
        textos = {}
        for href, txt in p.items:
            m = _ID.search(html.unescape(href))
            if m and txt: textos.setdefault(m.group(1), []).append(txt)
        for jid, ts in textos.items():
            ts = [t for t in ts if len(t) > 2 and "view job" not in t.lower() and "ver empleo" not in t.lower()]
            if not ts: continue
            empresa, ubic = "", ""
            if len(ts) > 1:
                partes = [x.strip() for x in re.split(r"[·•|]", ts[1])]
                empresa = partes[0]; ubic = partes[1] if len(partes) > 1 else ""
            vacantes.append(dict(id=f"li-{jid}", fuente="LinkedIn (alerta)", titulo=ts[0], empresa=empresa,
                                 ubicacion=ubic, url=f"https://www.linkedin.com/jobs/view/{jid}/",
                                 descripcion=" ".join(ts[1:]), publicada=llegada, hora_exacta=False))
    box.logout()
    return vacantes

# ---------------------------------------------------------------- 2) Lever
def _limpiar(h): return re.sub(r"<[^>]+>", " ", html.unescape(h or ""))

def lever(slugs):
    out = []
    for s in slugs:
        try:
            r = requests.get(f"https://api.lever.co/v0/postings/{s}?mode=json", timeout=20); r.raise_for_status()
            for j in r.json():
                out.append(dict(id=f"lv-{j['id']}", fuente=f"Lever · {s}", titulo=j.get("text", ""),
                                empresa=s.title(), ubicacion=(j.get("categories") or {}).get("location", ""),
                                url=j.get("hostedUrl") or j.get("applyUrl"), descripcion=j.get("descriptionPlain", "")[:4000],
                                publicada=datetime.fromtimestamp(j["createdAt"] / 1000, timezone.utc), hora_exacta=True))
        except Exception as e:
            print(f"  [Lever {s}] {e}")
    return out

# ---------------------------------------------------------------- 3) Greenhouse
def greenhouse(slugs):
    out = []
    for s in slugs:
        try:
            r = requests.get(f"https://boards-api.greenhouse.io/v1/boards/{s}/jobs?content=true", timeout=30); r.raise_for_status()
            for j in r.json().get("jobs", []):
                f = j.get("first_published") or j.get("updated_at")
                out.append(dict(id=f"gh-{j['id']}", fuente=f"Greenhouse · {s}", titulo=j.get("title", ""),
                                empresa=j.get("company_name") or s.title(), ubicacion=(j.get("location") or {}).get("name", ""),
                                url=j.get("absolute_url"), descripcion=_limpiar(j.get("content"))[:4000],
                                publicada=datetime.fromisoformat(f.replace("Z", "+00:00")).astimezone(timezone.utc),
                                hora_exacta=bool(j.get("first_published"))))
        except Exception as e:
            print(f"  [Greenhouse {s}] {e}")
    return out
