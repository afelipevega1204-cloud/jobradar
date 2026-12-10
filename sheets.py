"""Escritura en Google Sheets con deduplicación por constancia."""
import json, os
from datetime import datetime
from zoneinfo import ZoneInfo
import gspread

COLUMNAS = ["FECHA DEL PROCESO", "FECHA DE CARGUE", "TIPO", "NOMBRE DEL PROYECTO", "DEPARTAMENTO", "MUNICIPIO",
            "VALOR", "ENTIDAD CONTRATANTE", "No PROCESO", "CONSTANCIA", "FUENTE", "ESTADO RADAR", "MOTIVO",
            "TIPO CONTRATO FICHA", "ESTADO PROCESO"]
HOJAS = {"PARA CARGAR": "Para cargar", "REVISIÓN": "Revision"}
HOJA_CORRIDAS = "Corridas"
COL_CORRIDAS = ["Fecha y hora", "Creados desde", "Creados hasta", "Búsqueda hasta", "Registros", "Páginas",
                "Para cargar", "Revisión", "Descartados", "Nuevos para cargar", "Nuevos en revisión", "Avisos"]

def _libro():
    credenciales = json.loads(os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"])
    return gspread.service_account_from_dict(credenciales).open_by_key(os.environ["SHEET_ID"])

def _hoja(libro, nombre, columnas):
    try:
        ws = libro.worksheet(nombre)
    except gspread.WorksheetNotFound:
        ws = libro.add_worksheet(title=nombre, rows=1000, cols=len(columnas))
    if ws.row_values(1) != columnas:
        if not ws.row_values(1):
            ws.update([columnas], "A1")
            ws.format("1:1", {"textFormat": {"bold": True, "foregroundColor": {"red": 1, "green": 1, "blue": 1}},
                              "backgroundColor": {"red": 0.12, "green": 0.22, "blue": 0.39}})
            ws.freeze(rows=1)
    return ws

def url_hoja():
    return f"https://docs.google.com/spreadsheets/d/{os.environ.get('SHEET_ID', '')}"

def guardar(filas, resumen):
    libro = _libro()
    hojas = {k: _hoja(libro, v, COLUMNAS) for k, v in HOJAS.items()}
    existentes = set()
    for ws in hojas.values():
        encabezado = ws.row_values(1)
        if "CONSTANCIA" in encabezado:
            existentes.update(x for x in ws.col_values(encabezado.index("CONSTANCIA") + 1)[1:] if x)
    nuevos = {k: [] for k in HOJAS}
    for f in filas:
        if f["ESTADO RADAR"] in HOJAS and f["CONSTANCIA"] and f["CONSTANCIA"] not in existentes:
            nuevos[f["ESTADO RADAR"]].append([("" if f.get(c) is None else f.get(c)) for c in COLUMNAS])
            existentes.add(f["CONSTANCIA"])
    for k, lista in nuevos.items():
        if lista:
            hojas[k].append_rows(lista, value_input_option="USER_ENTERED")
    wc = _hoja(libro, HOJA_CORRIDAS, COL_CORRIDAS)
    ahora = datetime.now(ZoneInfo("America/Bogota")).strftime("%d/%m/%Y %H:%M")
    wc.append_row([ahora, f"{resumen['desde']:%d/%m/%Y}", f"{resumen['hasta']:%d/%m/%Y}",
                   f"{resumen['busca_hasta']:%d/%m/%Y}", resumen["registros"],
                   f"{resumen['paginas_leidas']} de {resumen['paginas_total']}", resumen["para_cargar"],
                   resumen["revision"], resumen["descartados"], len(nuevos["PARA CARGAR"]), len(nuevos["REVISIÓN"]),
                   " | ".join(resumen["avisos"])], value_input_option="USER_ENTERED")
    return {k: len(v) for k, v in nuevos.items()}

def probar_conexion():
    libro = _libro()
    return libro.title
