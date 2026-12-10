"""Motor del Radar SECOP I: búsqueda, lectura de fichas, clasificación y envío a Google Sheets."""
import asyncio, json, os, re, threading, unicodedata
from datetime import datetime, date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ZONA = ZoneInfo("America/Bogota")
UMBRAL_INTERVENTORIA = 200_000_000   # mayor a
UMBRAL_OBRA = 1_000_000_000          # mayor a
MAX_PAGINAS = 1000
PAUSA_PAGINA = 2.0
PAUSA_FICHA = 1.5
MINUTOS_VALIDACION = 15
DOMINIO = "https://" + "www.contratos.gov.co"
URL_BUSQUEDA = DOMINIO + "/consultas/inicioConsulta.do"
URL_FICHA = DOMINIO + "/consultas/detalleProceso.do?numConstancia={}"
CACHE_FICHAS = Path(os.environ.get("RADAR_CACHE", "/tmp/radar_cache_fichas.json"))

# ------------------------------------------------------------------ utilidades
def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "").upper())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", s).strip()

def clave(s):
    return re.sub(r"[^A-Z0-9]", "", norm(s))

def es_caribe(dep):
    d = norm(dep)
    return d in {"ATLANTICO", "BOLIVAR", "CESAR", "CORDOBA", "LA GUAJIRA", "MAGDALENA", "SUCRE"} \
        or d.startswith("SAN ANDRES") or d.startswith("ARCHIPIELAGO")

CARIBE_TEXTO = ["ATLANTICO", "BOLIVAR", "CESAR", "CORDOBA", "LA GUAJIRA", "GUAJIRA",
                "MAGDALENA", "SUCRE", "ARCHIPIELAGO", "PROVIDENCIA"]

def numero(s):
    if isinstance(s, (int, float)):
        return float(s)
    s = re.sub(r"[^\d,\.]", "", str(s or ""))
    if not s:
        return None
    if "," in s and "." in s:
        dec = "," if s.rfind(",") > s.rfind(".") else "."
        mil = "." if dec == "," else ","
        s = s.replace(mil, "").replace(dec, ".")
    elif "," in s:
        s = s.replace(",", "") if len(s.split(",")[-1]) == 3 else s.replace(",", ".")
    elif "." in s and len(s.split(".")[-1]) == 3:
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None

MESES = {"JANUARY": 1, "FEBRUARY": 2, "MARCH": 3, "APRIL": 4, "MAY": 5, "JUNE": 6, "JULY": 7,
         "AUGUST": 8, "SEPTEMBER": 9, "OCTOBER": 10, "NOVEMBER": 11, "DECEMBER": 12,
         "ENERO": 1, "FEBRERO": 2, "MARZO": 3, "ABRIL": 4, "MAYO": 5, "JUNIO": 6, "JULIO": 7,
         "AGOSTO": 8, "SEPTIEMBRE": 9, "SETIEMBRE": 9, "OCTUBRE": 10, "NOVIEMBRE": 11, "DICIEMBRE": 12}

def campo(texto, etiqueta):
    m = re.search(re.escape(etiqueta) + r"[\s:]*([^\n\t]+)", texto)
    return m.group(1).strip() if m else ""

def lugares_listado(ubicacion):
    deps, muns = [], []
    for tramo in re.split(r"\s*;\s*", ubicacion or ""):
        if ":" in tramo:
            dep, mun = tramo.split(":", 1)
            if dep.strip() and dep.strip() not in deps:
                deps.append(dep.strip())
            for x in re.split(r"\s*,\s*", mun.strip()):
                if x and x not in muns:
                    muns.append(x)
    return deps, muns

# ------------------------------------------------------------------ ficha oficial
def leer_ficha(texto):
    f = {"ficha_ok": "Información General del Proceso" in texto}
    f["tipo_proceso_ficha"] = campo(texto, "Tipo de Proceso")
    f["estado_ficha"] = campo(texto, "Estado del Proceso")
    f["tipo_contrato"] = campo(texto, "Tipo de Contrato")
    m = re.search(r"Cuant[ií]a a Contratar[\s:]*\$?\s*([\d.,]+)", texto)
    f["cuantia_ficha"] = numero(m.group(1)) if m else None
    f["fecha_creacion"], f["fuente_fecha"] = None, ""
    m = re.search(r"Creaci[oó]n de Proceso\s*(\d{1,2})\s+de\s+([A-Za-zÁÉÍÓÚáéíóú]+)\s+de\s+(\d{4})", texto)
    if m and norm(m.group(2)) in MESES:
        f["fecha_creacion"] = date(int(m.group(3)), MESES[norm(m.group(2))], int(m.group(1))).isoformat()
        f["fuente_fecha"] = "Hito: Creación de Proceso"
    else:
        docs = texto.split("Documentos del Proceso", 1)[-1] if "Documentos del Proceso" in texto else ""
        fechas = []
        for d, mth, y in re.findall(r"(\d{2})-(\d{2})-(\d{4})\s+\d{1,2}:\d{2}\s*[AP]M", docs):
            try:
                fechas.append(date(int(y), int(mth), int(d)))
            except ValueError:
                pass
        if fechas:
            f["fecha_creacion"] = min(fechas).isoformat()
            f["fuente_fecha"] = "Primer documento publicado (verificar)"
    deps, muns = [], []
    m = re.search(r"Departamento y Municipio de Ejecuci[oó]n(.*?)Departamento y Municipio de Obtenci", texto, re.S)
    if m:
        for linea in m.group(1).splitlines():
            if ":" in linea:
                dep, mun = linea.split(":", 1)
                dep = dep.strip()
                if dep and dep not in deps:
                    deps.append(dep)
                for x in re.split(r"\s*,\s*", mun.strip()):
                    if x and x not in muns:
                        muns.append(x)
    f["departamentos"], f["municipios"] = deps, muns
    return f

# ------------------------------------------------------------------ clasificación
OBRA_RE = r"\b(CONSTRUCCION|MEJORAMIENTO|REHABILITACION|PAVIMENT\w*|ADECUACION|AMPLIACION|OPTIMIZACION|REPOSICION|RECUPERACION|OBRAS?)\b"
NO_OBRA_RE = r"\b(SUMINISTRO|ADQUISICION|COMPRAVENTA|ARRENDAMIENTO|PRESTACION DE SERVICIOS)\b"
CONSULTORIA_OBRA_RE = (
    r"\b(OBRAS?|CONSTRUCC\w*|ESTUDIOS? Y DISENOS?|DISENOS? (TECNICOS?|ESTRUCTURAL\w*|ARQUITECTONIC\w*|DE INGENIERIA|FASE)"
    r"|INFRAESTRUCTURA|VIAS?|VIAL(ES)?|CARRETER\w*|PAVIMENT\w*|PUENTES?|ACUEDUCTOS?|ALCANTARILL\w*|AGUA POTABLE"
    r"|SANEAMIENTO|PTAP|PTAR|POZOS?|CAPTACION|GEOTECN\w*|GEOTOMOGRAF\w*|TOPOGRAF\w*|HIDRAULIC\w*|HIDROLOGIC\w*"
    r"|EDIFICACION\w*|URBANISTIC\w*|ESPACIO PUBLICO|PREDIAL\w*|AVALUOS?|FACTIBILIDAD|PREFACTIBILIDAD|PLAN MAESTRO"
    r"|DRENAJES?|CANAL\w*|MUROS?|ALUMBRADO|ELECTRIFICACION)\b")

def clasificar(tipo_contrato, objeto):
    tc, ob = norm(tipo_contrato), norm(objeto)
    if "INTERVENTOR" in tc:
        return "INTERVENTORÍA", False
    if ("CONSULTOR" in tc or "OBRA" in tc) and re.search(r"^\W*INTERVENTOR|\bINTERVENTORIA (TECNICA|INTEGRAL|AL|A LA|DE|PARA)", ob):
        return "INTERVENTORÍA", False
    if "CONSULTOR" in tc:
        return "CONSULTORÍA", False
    if tc.startswith("OBRA"):
        return "OBRA", False
    if re.search(r"COMPRAVENTA|SUMINISTRO|ARRENDAMIENTO", tc):
        return None, False
    if re.search(r"^\W*INTERVENTOR", ob):
        return "INTERVENTORÍA", True
    if re.search(r"\bCONSULTOR|\bESTUDIOS? Y DISENOS?\b", ob):
        return "CONSULTORÍA", True
    if re.search(OBRA_RE, ob) and not re.search(NO_OBRA_RE, ob):
        return "OBRA", True
    return None, False

def cumple_cuantia(tipo, valor):
    if tipo == "CONSULTORÍA":
        return True
    if valor is None:
        return False
    return valor > (UMBRAL_INTERVENTORIA if tipo == "INTERVENTORÍA" else UMBRAL_OBRA)

def prefiltro(r):
    if norm(r["estado"]).startswith(("LIQUIDADO", "TERMINADO")):
        return False
    deps, _ = lugares_listado(r["ubicacion"])
    ob = norm(r["objeto"])
    caribe = any(es_caribe(d) for d in deps) or any(re.search(r"\b" + c + r"\b", ob) for c in CARIBE_TEXTO)
    if not caribe:
        return False
    valor = numero(r["cuantia"])
    consultoria = re.search(r"\bCONSULTOR|\bESTUDIOS?\b|\bDISENOS?\b|\bINTERVENTOR", ob) or "CONCURSO DE MERITOS" in norm(r["tipo_proceso"])
    return bool(consultoria) or (valor is not None and valor > UMBRAL_INTERVENTORIA)

def decidir(r, desde, hasta):
    """Devuelve dict con estado PARA CARGAR / REVISIÓN / DESCARTADO y datos normalizados."""
    f = r.get("ficha", {})
    deps = f.get("departamentos") or lugares_listado(r["ubicacion"])[0]
    muns = f.get("municipios") or lugares_listado(r["ubicacion"])[1]
    valor = f.get("cuantia_ficha") or numero(r["cuantia"])
    fc = date.fromisoformat(f["fecha_creacion"]) if f.get("fecha_creacion") else None
    tipo, inferido = clasificar(f.get("tipo_contrato", ""), r["objeto"])
    out = {"tipo": tipo, "deps": deps, "muns": muns, "valor": valor, "fc": fc}
    def res(estado, motivo):
        out.update(estado=estado, motivo=motivo)
        return out
    if "error" in f:
        return res("REVISIÓN", f["error"])
    if fc is None:
        return res("REVISIÓN", "Ficha sin fecha de creación")
    if not (desde <= fc <= hasta):
        return res("DESCARTADO", f"Creado el {fc:%d/%m/%Y}, fuera del rango")
    if tipo is None:
        return res("DESCARTADO", f"Tipo de contrato '{f.get('tipo_contrato', '')}' no aplica")
    if not cumple_cuantia(tipo, valor):
        return res("DESCARTADO", f"{tipo} sin la cuantía mínima")
    if tipo == "CONSULTORÍA" and not re.search(CONSULTORIA_OBRA_RE, norm(r["objeto"])):
        return res("REVISIÓN", "Consultoría sin relación clara con obras")
    if not any(es_caribe(d) for d in deps):
        return res("REVISIÓN", "Ejecución oficial fuera del Caribe")
    if inferido:
        return res("REVISIÓN", f"Tipo inferido por el objeto (ficha dice '{f.get('tipo_contrato', '')}')")
    if "Primer documento" in f.get("fuente_fecha", ""):
        return res("REVISIÓN", "Fecha tomada del primer documento")
    return res("PARA CARGAR", "Cumple todas las reglas")

# ------------------------------------------------------------------ listado del portal
LISTADO_JS = r"""
() => {
  const zona = document.querySelector('#infdetalle');
  if (!zona) return null;
  const t = s => String(s || '').replace(/\s+/g, ' ').trim();
  const filas = [...zona.querySelectorAll('tr')]
    .filter(r => r.cells.length >= 9 && /^\d+$/.test(t(r.cells[0].innerText)))
    .map(r => {
      const m = r.innerHTML.match(/(?:consultaProceso\s*\(\s*['"]?|numConstancia=)\s*(\d{2}-\d{1,2}-\d{3,})/i);
      return { c: [...r.cells].slice(0, 9).map(x => t(x.innerText)), uid: m ? m[1] : '' };
    });
  return { texto: t(zona.innerText), filas };
}
"""
PAG_RE = re.compile(r"([\d.,]+)\s*registros encontrados,\s*mostrando p[aá]gina\s*(\d+)\s*\(\s*(\d+)\s*registros por p[aá]gina", re.I)

def validar_pagina(datos):
    if not datos:
        return None
    m = PAG_RE.search(datos["texto"])
    if not m:
        return None
    total, pagina, tam = int(re.sub(r"\D", "", m.group(1))), int(m.group(2)), int(m.group(3))
    filas = datos["filas"]
    if not filas or len(filas) > tam or filas[0]["c"][0] != str((pagina - 1) * tam + 1):
        return None
    return total, pagina, tam, filas

# ------------------------------------------------------------------ control compartido con la app
class Control:
    """Estado compartido entre la app (Streamlit) y el hilo del radar."""
    def __init__(self):
        self.lock = threading.Lock()
        self.reiniciar()

    def reiniciar(self):
        self.estado = "LIBRE"        # LIBRE, ABRIENDO, ESPERANDO_VALIDACION, CAPTURANDO, FICHAS, GUARDANDO, TERMINADO, ERROR, CANCELADO
        self.progreso = 0.0
        self.mensajes = []
        self.resultado = None
        self.cancelar = False
        self.listo = threading.Event()
        self.hilo = None

    def log(self, msg):
        hora = datetime.now(ZONA).strftime("%H:%M:%S")
        self.mensajes.append(f"{hora}  {msg}")
        self.mensajes = self.mensajes[-200:]

    @property
    def ocupado(self):
        return self.hilo is not None and self.hilo.is_alive()

def iniciar(ctrl, desde, hasta, dias_adelante, guardar_en_sheets=True):
    with ctrl.lock:
        if ctrl.ocupado:
            return False
        ctrl.reiniciar()
        ctrl.hilo = threading.Thread(target=lambda: asyncio.run(_radar(ctrl, desde, hasta, dias_adelante, guardar_en_sheets)),
                                     daemon=True)
        ctrl.hilo.start()
        return True

# ------------------------------------------------------------------ ejecución
async def _radar(ctrl, desde, hasta, dias_adelante, guardar):
    from playwright.async_api import async_playwright, Error as PWError
    busca_hasta = hasta + timedelta(days=dias_adelante)
    cache = json.loads(CACHE_FICHAS.read_text(encoding="utf-8")) if CACHE_FICHAS.exists() else {}
    listado, avisos = {}, []
    try:
        ctrl.estado = "ABRIENDO"
        ctrl.log(f"Procesos creados entre {desde:%d/%m/%Y} y {hasta:%d/%m/%Y}")
        ctrl.log(f"Búsqueda en el portal: {desde:%d/%m/%Y} a {busca_hasta:%d/%m/%Y} ({dias_adelante} días adelante)")
        async with async_playwright() as p:
            nav = await p.chromium.launch(headless=False, args=["--window-position=0,0", "--window-size=1280,800",
                                                                 "--no-first-run", "--disable-dev-shm-usage"])
            ctx = await nav.new_context(locale="es-CO", timezone_id="America/Bogota", viewport={"width": 1280, "height": 720})
            page = await ctx.new_page()
            try:
                await page.goto(URL_BUSQUEDA, wait_until="domcontentloaded", timeout=60000)
                for nombre, valor in (("fechaInicial", desde), ("fechaFinal", busca_hasta)):
                    try:
                        c = page.locator(f'input[name="{nombre}"]')
                        if await c.count():
                            await c.first.fill(f"{valor:%d/%m/%Y}")
                    except PWError:
                        pass
                ctrl.estado = "ESPERANDO_VALIDACION"
                ctrl.log("Completa la validación en el navegador remoto y pulsa Buscar.")

                actual, limite = None, MINUTOS_VALIDACION * 120
                for _ in range(limite):
                    if ctrl.cancelar:
                        raise asyncio.CancelledError
                    try:
                        v = validar_pagina(await page.evaluate(LISTADO_JS))
                        if v and v[1] == 1:
                            actual = v
                            break
                    except PWError:
                        pass
                    await asyncio.sleep(0.5)
                if not actual:
                    raise RuntimeError("No se detectaron resultados de búsqueda a tiempo.")

                ctrl.estado = "CAPTURANDO"
                total0, tam = actual[0], actual[2]
                paginas_total = -(-total0 // tam)
                paginas = min(paginas_total, MAX_PAGINAS)
                ctrl.log(f"{total0:,} registros en {paginas_total} páginas".replace(",", "."))
                if paginas_total > MAX_PAGINAS:
                    avisos.append(f"Se leen solo {MAX_PAGINAS} de {paginas_total} páginas; acorta el rango.")

                async def esperar(n, seg):
                    for _ in range(seg * 2):
                        try:
                            v = validar_pagina(await page.evaluate(LISTADO_JS))
                            if v and v[1] == n:
                                return v
                        except PWError:
                            pass
                        await asyncio.sleep(0.5)
                    return None

                leidas = 0
                for n in range(1, paginas + 1):
                    if ctrl.cancelar:
                        raise asyncio.CancelledError
                    total, _, _, filas = actual
                    for f in filas:
                        r = dict(zip(["fila", "numero_proceso", "tipo_proceso", "estado", "entidad",
                                      "objeto", "ubicacion", "cuantia", "fecha_listado"], f["c"]))
                        r["constancia"] = f["uid"]
                        listado[f["uid"] or clave(r["entidad"] + r["numero_proceso"] + r["objeto"][:60])] = r
                    leidas = n
                    ctrl.progreso = 0.6 * n / paginas
                    if n % 10 == 0 or n == paginas:
                        ctrl.log(f"Página {n}/{paginas} · {len(listado)} procesos")
                    if n == paginas:
                        break
                    await asyncio.sleep(PAUSA_PAGINA)
                    sig = page.locator("#infdetalle a, #infdetalle button").filter(
                        has_text=re.compile(r"^\s*Siguiente\s*$", re.I))
                    ok = False
                    for el in await sig.all():
                        if await el.is_visible():
                            await el.click(timeout=8000)
                            ok = True
                            break
                    actual = await esperar(n + 1, 20) if ok else None
                    if not actual:
                        avisos.append(f"La paginación se detuvo en la página {n} de {paginas_total}.")
                        break

                ctrl.estado = "FICHAS"
                candidatos = [r for r in listado.values() if prefiltro(r)]
                ctrl.log(f"Candidatos a revisar en ficha oficial: {len(candidatos)}")
                tab = await ctx.new_page()
                for i, r in enumerate(candidatos, 1):
                    if ctrl.cancelar:
                        raise asyncio.CancelledError
                    uid = r["constancia"]
                    if not uid:
                        r["ficha"] = {"error": "Sin constancia"}
                        continue
                    if cache.get(uid, {}).get("ficha_ok"):
                        r["ficha"] = cache[uid]
                    else:
                        texto = ""
                        for _ in range(2):
                            try:
                                await tab.goto(URL_FICHA.format(uid), wait_until="domcontentloaded", timeout=40000)
                                await tab.wait_for_timeout(800)
                                texto = await tab.inner_text("body")
                                if "Información General del Proceso" in texto:
                                    break
                            except PWError:
                                pass
                            await asyncio.sleep(3)
                        fi = leer_ficha(texto)
                        if fi["ficha_ok"]:
                            cache[uid] = fi
                            r["ficha"] = fi
                        else:
                            r["ficha"] = {"error": "No se pudo leer la ficha"}
                        await asyncio.sleep(PAUSA_FICHA)
                    ctrl.progreso = 0.6 + 0.35 * i / max(len(candidatos), 1)
                    if i % 10 == 0 or i == len(candidatos):
                        ctrl.log(f"Fichas {i}/{len(candidatos)}")
                        CACHE_FICHAS.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            finally:
                await nav.close()

        ctrl.estado = "GUARDANDO"
        filas_salida = []
        hoy = datetime.now(ZONA).date()
        for r in listado.values():
            if "ficha" not in r:
                continue
            d = decidir(r, desde, hasta)
            filas_salida.append({
                "ESTADO RADAR": d["estado"], "MOTIVO": d["motivo"],
                "FECHA DEL PROCESO": d["fc"].strftime("%d/%m/%Y") if d["fc"] else "",
                "FECHA DE CARGUE": hoy.strftime("%d/%m/%Y"),
                "TIPO": d["tipo"] or "", "NOMBRE DEL PROYECTO": r["objeto"],
                "DEPARTAMENTO": "; ".join(x.upper() for x in d["deps"]),
                "MUNICIPIO": "; ".join(x.upper() for x in d["muns"]),
                "VALOR": d["valor"], "ENTIDAD CONTRATANTE": r["entidad"],
                "No PROCESO": r["numero_proceso"], "CONSTANCIA": r["constancia"],
                "FUENTE": URL_FICHA.format(r["constancia"]) if r["constancia"] else "",
                "TIPO CONTRATO FICHA": r["ficha"].get("tipo_contrato", ""), "ESTADO PROCESO": r["estado"]})
        resumen = {"registros": len(listado), "paginas_leidas": leidas, "paginas_total": paginas_total,
                   "para_cargar": sum(f["ESTADO RADAR"] == "PARA CARGAR" for f in filas_salida),
                   "revision": sum(f["ESTADO RADAR"] == "REVISIÓN" for f in filas_salida),
                   "descartados": sum(f["ESTADO RADAR"] == "DESCARTADO" for f in filas_salida),
                   "avisos": avisos, "desde": desde, "hasta": hasta, "busca_hasta": busca_hasta}
        nuevos = {"PARA CARGAR": 0, "REVISIÓN": 0}
        if guardar:
            import sheets
            nuevos = sheets.guardar(filas_salida, resumen)
            ctrl.log(f"Google Sheets: {nuevos['PARA CARGAR']} nuevos para cargar, {nuevos['REVISIÓN']} nuevos en revisión")
        resumen["nuevos"] = nuevos
        ctrl.resultado = {"filas": filas_salida, "resumen": resumen}
        for a in avisos:
            ctrl.log("AVISO: " + a)
        ctrl.progreso = 1.0
        ctrl.estado = "TERMINADO"
        ctrl.log("Radar terminado.")
    except asyncio.CancelledError:
        ctrl.estado = "CANCELADO"
        ctrl.log("Ejecución cancelada.")
    except Exception as e:
        ctrl.estado = "ERROR"
        ctrl.log(f"ERROR: {e}")
    finally:
        try:
            CACHE_FICHAS.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass
