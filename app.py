"""Radar SECOP I — interfaz web (Streamlit)."""
import os
from datetime import datetime, timedelta
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import radar_core as rc

st.set_page_config(page_title="Radar SECOP I", page_icon="📡", layout="wide")
st.markdown("""<style>
h1, h2, h3 {color:#1F3864;}
div.stButton > button[kind="primary"] {background:#1F3864; border-color:#1F3864;}
</style>""", unsafe_allow_html=True)

# ---------- acceso con contraseña (opcional, variable APP_PASSWORD)
clave = os.environ.get("APP_PASSWORD", "")
if clave and not st.session_state.get("autorizado"):
    st.title("📡 Radar SECOP I")
    if st.text_input("Contraseña", type="password") == clave:
        st.session_state["autorizado"] = True
        st.rerun()
    st.stop()

@st.cache_resource
def control():
    return rc.Control()

ctrl = control()
hoy = datetime.now(rc.ZONA).date()

st.title("📡 Radar SECOP I")
st.caption("Obras, interventorías y consultorías de infraestructura en el Caribe · SECOP I (contratos.gov.co)")

# ---------- 1. fechas
with st.container(border=True):
    st.subheader("1 · Fechas de creación a buscar")
    c1, c2, c3 = st.columns(3)
    desde = c1.date_input("Creados desde", hoy - timedelta(days=hoy.weekday()), format="DD/MM/YYYY")
    hasta = c2.date_input("Creados hasta", hoy, format="DD/MM/YYYY")
    dias = c3.number_input("Días hacia adelante en la búsqueda", min_value=0, max_value=120, value=60, step=5)
    if desde > hasta:
        st.error("La fecha inicial no puede ser posterior a la final.")
    st.info(f"En el portal se buscará del **{desde:%d/%m/%Y}** al **{hasta + timedelta(days=int(dias)):%d/%m/%Y}**. "
            f"Solo se tabulan los procesos cuya ficha diga que fueron **creados** entre el {desde:%d/%m/%Y} y el {hasta:%d/%m/%Y}.")
    b1, b2 = st.columns([1, 4])
    if b1.button("▶ Iniciar radar", type="primary", disabled=ctrl.ocupado or desde > hasta):
        rc.iniciar(ctrl, desde, hasta, int(dias), guardar_en_sheets=bool(os.environ.get("SHEET_ID")))
        st.rerun()
    if ctrl.ocupado and b2.button("⏹ Cancelar"):
        ctrl.cancelar = True

# ---------- 2. estado en vivo
@st.fragment(run_every=2)
def panel():
    estados = {"LIBRE": "Listo para iniciar", "ABRIENDO": "Abriendo el portal…",
               "ESPERANDO_VALIDACION": "Esperando tu validación en el portal",
               "CAPTURANDO": "Leyendo el listado de procesos…", "FICHAS": "Revisando fichas oficiales…",
               "GUARDANDO": "Guardando en Google Sheets…", "TERMINADO": "Terminado ✅",
               "CANCELADO": "Cancelado", "ERROR": "Error ❌"}
    with st.container(border=True):
        st.subheader("2 · Estado")
        st.markdown(f"**{estados.get(ctrl.estado, ctrl.estado)}**")
        st.progress(min(max(ctrl.progreso, 0.0), 1.0))

        if ctrl.estado == "ESPERANDO_VALIDACION":
            st.warning("En el navegador de abajo: verifica las fechas, completa la validación y pulsa **Buscar**. "
                       "El radar continúa solo cuando aparezcan los resultados.")
            st.link_button("Abrir el navegador en pantalla completa", "/vnc/vnc.html?autoconnect=1&resize=scale&path=vnc/websockify")
            components.iframe("/vnc/vnc.html?autoconnect=1&resize=scale&path=vnc/websockify", height=620)

        with st.expander("Registro", expanded=ctrl.estado in ("ERROR",)):
            st.code("\n".join(ctrl.mensajes[-25:]) or "Sin actividad")

        if ctrl.estado == "TERMINADO" and ctrl.resultado:
            res, filas = ctrl.resultado["resumen"], pd.DataFrame(ctrl.resultado["filas"])
            m = st.columns(5)
            m[0].metric("Registros leídos", res["registros"])
            m[1].metric("Para cargar", res["para_cargar"])
            m[2].metric("Revisión", res["revision"])
            m[3].metric("Nuevos al Sheet", res["nuevos"]["PARA CARGAR"] + res["nuevos"]["REVISIÓN"])
            m[4].metric("Páginas", f"{res['paginas_leidas']}/{res['paginas_total']}")
            for a in res["avisos"]:
                st.warning(a)
            if os.environ.get("SHEET_ID"):
                import sheets
                st.link_button("Abrir Google Sheet", sheets.url_hoja())
            for est in ("PARA CARGAR", "REVISIÓN"):
                sub = filas[filas["ESTADO RADAR"] == est] if not filas.empty else filas
                st.markdown(f"#### {est.title()} ({len(sub)})")
                if not sub.empty:
                    st.dataframe(sub[["FECHA DEL PROCESO", "TIPO", "NOMBRE DEL PROYECTO", "DEPARTAMENTO", "VALOR",
                                      "ENTIDAD CONTRATANTE", "MOTIVO", "FUENTE"]], hide_index=True,
                                 column_config={"FUENTE": st.column_config.LinkColumn("Ficha", display_text="Abrir"),
                                                "VALOR": st.column_config.NumberColumn(format="$ %,.0f")})
            if not filas.empty:
                st.download_button("Descargar todo (CSV)", filas.to_csv(index=False).encode("utf-8-sig"),
                                   f"radar_secop_i_{res['desde']:%Y%m%d}_{res['hasta']:%Y%m%d}.csv", "text/csv")

panel()
