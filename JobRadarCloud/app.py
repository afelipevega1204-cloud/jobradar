"""JobRadar - Panel web (Streamlit Community Cloud)."""
import base64, html, json
from datetime import datetime, timezone
import requests
import streamlit as st
from core.scoring import prioridad, nivel, texto_edad, minutos_desde, calcular_match, PERFIL
from core import almacen

st.set_page_config(page_title="JobRadar", page_icon="🎯", layout="centered", initial_sidebar_state="collapsed")
try:
    S = dict(st.secrets)
except Exception:
    S = {}
REPO, TOKEN = S.get("GITHUB_REPO", ""), S.get("GITHUB_TOKEN", "")
H = {"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json"} if TOKEN else {}
COL = {"rojo": "#FF4D4F", "naranja": "#FF9F1C", "verde": "#22C55E", "amarillo": "#EAB308", "gris": "#64748B"}
e = html.escape

# ------------------------------------------------------------------ estilos
st.markdown("""<style>
#MainMenu, footer, header, [data-testid="stToolbar"] {visibility:hidden;}
.stApp {background: radial-gradient(900px 500px at 0% -10%, #1E293B 0%, #0B1120 58%) fixed;}
.block-container {padding-top:1.2rem; max-width:760px;}
.brand {font-weight:800; font-size:.8rem; letter-spacing:.2em; color:#94A3B8;} .brand b {color:#38BDF8;}
.dot {display:inline-block;width:8px;height:8px;border-radius:50%;background:#22C55E;margin-left:6px;animation:p 2s infinite}
@keyframes p {0%{box-shadow:0 0 0 0 rgba(34,197,94,.6)}70%{box-shadow:0 0 0 8px rgba(34,197,94,0)}100%{box-shadow:0 0 0 0 rgba(34,197,94,0)}}
.hola {font-size:1.7rem; font-weight:800; color:#F8FAFC; margin:.25rem 0 0;}
.sub {color:#94A3B8; font-size:.86rem; margin-bottom:.9rem;}
.kpis {display:grid; grid-template-columns:repeat(3,1fr); gap:10px; margin:.3rem 0 1rem;}
.kpi {background:rgba(30,41,59,.6); border:1px solid #1E293B; border-radius:16px; padding:12px 14px;}
.kpi .n {font-size:1.7rem; font-weight:800; color:#fff; line-height:1;} .kpi .l {font-size:.62rem; letter-spacing:.12em; color:#94A3B8; margin-top:6px;}
.card {background:#111A2E; border:1px solid #1E293B; border-left:5px solid var(--c); border-radius:16px; padding:14px 16px 8px; margin-top:14px;}
.card.hero {background:linear-gradient(135deg,rgba(255,77,79,.17),rgba(56,189,248,.07)); border:1px solid rgba(255,77,79,.5);
  border-left:5px solid var(--c); box-shadow:0 0 30px rgba(255,77,79,.14); padding:20px 18px 10px;}
.top {display:flex; justify-content:space-between; gap:12px;}
.tag {display:inline-block; font-size:.62rem; font-weight:800; letter-spacing:.1em; padding:3px 9px; border-radius:99px; background:var(--c); color:#0B1120;}
.t {font-weight:700; color:#F1F5F9; font-size:1.02rem; margin:.5rem 0 .1rem; line-height:1.25;} .hero .t {font-size:1.3rem;}
.e {color:#94A3B8; font-size:.8rem;}
.edad {text-align:right; font-weight:800; color:var(--c); font-size:1.45rem; line-height:1; white-space:nowrap;} .hero .edad {font-size:2.2rem;}
.edad small {display:block; font-size:.56rem; letter-spacing:.12em; color:#94A3B8; margin-top:4px; font-weight:600;}
.met {display:flex; gap:20px; margin:.7rem 0 .2rem;} .met div {font-weight:800; color:#fff; font-size:1.1rem;}
.met span {display:block; font-size:.56rem; color:#94A3B8; letter-spacing:.12em; font-weight:600;}
.chip {display:inline-block; font-size:.68rem; padding:2px 8px; border-radius:99px; margin:4px 4px 0 0; background:#0F172A; border:1px solid #334155; color:#CBD5E1;}
.chip.ok {border-color:#166534; color:#86EFAC;} .chip.no {border-color:#713F12; color:#FCD34D;}
div.stLinkButton > a {background:linear-gradient(90deg,#FF4D4F,#FF7A45)!important; color:#fff!important; border:0!important;
  font-weight:800!important; border-radius:12px!important;}
.stButton > button {border-radius:12px; border:1px solid #334155; background:transparent; color:#CBD5E1;}
.vacio {text-align:center; padding:46px 16px; color:#64748B; border:1px dashed #334155; border-radius:18px; margin-top:16px;}
</style>""", unsafe_allow_html=True)

# ------------------------------------------------------------------ clave de acceso
if S.get("APP_CLAVE") and not st.session_state.get("ok"):
    st.markdown("<div class='brand'>JOB<b>RADAR</b> 🎯</div><div class='hola'>Acceso privado</div>", unsafe_allow_html=True)
    c = st.text_input("Clave", type="password")
    if c:
        if c == S["APP_CLAVE"]: st.session_state.ok = True; st.rerun()
        else: st.error("Clave incorrecta")
    st.stop()

# ------------------------------------------------------------------ datos en GitHub
def gh_leer(ruta):
    if not REPO: return None, None
    r = requests.get(f"https://api.github.com/repos/{REPO}/contents/{ruta}", headers=H, timeout=20)
    if r.status_code != 200: return None, None
    j = r.json(); return json.loads(base64.b64decode(j["content"]).decode("utf-8")), j["sha"]

@st.cache_data(ttl=30, show_spinner=False)
def vacantes():
    d, _ = gh_leer("data/vacantes.json")
    return d["vacantes"] if d else almacen.cargar_local()

def estados():
    if "estados" not in st.session_state:
        d, sha = gh_leer("data/estados.json"); st.session_state.estados, st.session_state.sha = (d or {}), sha
    return st.session_state.estados

def marcar(vid, estado):
    est = estados(); est[vid] = estado
    if REPO and TOKEN:
        _, sha = gh_leer("data/estados.json")
        body = {"message": f"estado {estado}", "content": base64.b64encode(json.dumps(est, ensure_ascii=False).encode()).decode()}
        if sha: body["sha"] = sha
        r = requests.put(f"https://api.github.com/repos/{REPO}/contents/data/estados.json", headers=H, json=body, timeout=20)
        if r.status_code not in (200, 201): st.toast("No se pudo guardar en GitHub (revisa el token)", icon="⚠️")
    st.rerun()

# ------------------------------------------------------------------ tarjetas
def chips(v, n=6):
    return "".join(f'<span class="chip ok">✓ {e(x)}</span>' for x in v.get("coinciden", [])[:n]) + \
           "".join(f'<span class="chip no">⚠ {e(x)}</span>' for x in v.get("faltan", [])[:3])

def tarjeta(v, hero=False, aplicada=False):
    lvl, c = nivel(v["match"], v["pub"]); c = COL[c]
    st.markdown(f"""<div class="card {'hero' if hero else ''}" style="--c:{c}"><div class="top">
      <div><span class="tag">{'🔥 ' if hero else ''}{lvl}{' · #1' if hero else ''}</span>
      <div class="t">{e(v['titulo'])}</div><div class="e">{e(v.get('empresa') or '—')} · {e(v.get('ubicacion') or '—')}</div></div>
      <div class="edad">{texto_edad(v['pub'])}<small>{'PUBLICADA' if v.get('hora_exacta') else 'DETECTADA'}</small></div></div>
      <div class="met"><div>{v['match']}%<span>MATCH</span></div><div>{v['prio']}<span>PRIORIDAD</span></div>
      <div style="font-size:.72rem;color:#94A3B8;align-self:flex-end;font-weight:600">{e(v.get('fuente',''))}</div></div>
      {chips(v, 6 if hero else 4)}</div>""", unsafe_allow_html=True)
    a, b, d = st.columns([3.2, 1, 1])
    a.link_button("🚀 ABRIR DE NUEVO" if aplicada else "🚀 POSTULAR AHORA", v["url"], use_container_width=True)
    if aplicada:
        if b.button("↺", key="n" + v["id"], help="Deshacer", use_container_width=True): marcar(v["id"], "nueva")
    else:
        if b.button("✓", key="a" + v["id"], help="Ya apliqué", use_container_width=True): marcar(v["id"], "aplicada")
        if d.button("✕", key="d" + v["id"], help="Descartar", use_container_width=True): marcar(v["id"], "descartada")

# ------------------------------------------------------------------ pantalla
@st.fragment(run_every=60)
def tablero():
    est = estados(); minimo = PERFIL["alertas"]["match_minimo"]
    todas = []
    for v in vacantes():
        v = dict(v); v["pub"] = almacen.a_fecha(v["publicada"])
        v["prio"] = prioridad(v["match"], v["pub"], v.get("ubicacion", "")); v["estado"] = est.get(v["id"], "nueva")
        todas.append(v)
    nuevas = [v for v in todas if v["estado"] == "nueva" and v["match"] >= minimo]
    aplicadas = [v for v in todas if v["estado"] == "aplicada"]
    hora = datetime.now(timezone.utc).astimezone().strftime("%H:%M")
    st.markdown(f"<div class='sub'>Actualizado {hora} · {len(nuevas)} vacantes en radar</div>"
                f"<div class='kpis'><div class='kpi'><div class='n'>{sum(minutos_desde(v['pub'])<=60 for v in nuevas)}</div><div class='l'>🔥 &lt; 60 MIN</div></div>"
                f"<div class='kpi'><div class='n'>{sum(v['match']>=85 for v in nuevas)}</div><div class='l'>🎯 MATCH ≥ 85</div></div>"
                f"<div class='kpi'><div class='n'>{len(aplicadas)}</div><div class='l'>✅ APLICADAS</div></div></div>", unsafe_allow_html=True)
    vista = st.segmented_control("Orden", ["⚡ Más nuevas", "🎯 Mejor match", "✅ Aplicadas"], default="⚡ Más nuevas",
                                 label_visibility="collapsed") or "⚡ Más nuevas"
    if vista == "✅ Aplicadas":
        if not aplicadas: st.markdown("<div class='vacio'>Aún no marcas vacantes como aplicadas.</div>", unsafe_allow_html=True)
        for v in sorted(aplicadas, key=lambda x: -x["pub"].timestamp()): tarjeta(v, aplicada=True)
        return
    nuevas.sort(key=(lambda x: -x["prio"]) if vista.startswith("⚡") else (lambda x: (-x["match"], minutos_desde(x["pub"]))))
    if not nuevas:
        st.markdown("<div class='vacio'>🛰️ El radar está escuchando.<br>Aquí aparecerán las vacantes en cuanto lleguen.</div>", unsafe_allow_html=True); return
    for i, v in enumerate(nuevas[:40]): tarjeta(v, hero=(i == 0))

h = datetime.now().hour
st.markdown(f"<div class='brand'>JOB<b>RADAR</b> 🎯<span class='dot'></span></div>"
            f"<div class='hola'>{'Buenos días' if h < 12 else 'Buenas tardes' if h < 19 else 'Buenas noches'}, {e(PERFIL['nombre'])} 👋</div>",
            unsafe_allow_html=True)
tablero()

with st.expander("🧠 Calcular match de una vacante (pega la descripción)"):
    tit = st.text_input("Título del cargo"); ubi = st.text_input("Ubicación")
    desc = st.text_area("Descripción de la vacante", height=160)
    if st.button("Calcular", use_container_width=True) and tit:
        m, ok, no = calcular_match(tit, desc, ubi)
        st.metric("Match", f"{m}%")
        st.markdown(chips({"coinciden": ok, "faltan": no}, 13), unsafe_allow_html=True)
