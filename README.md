---
title: Radar SECOP I
emoji: 📡
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# 📡 Radar SECOP I

Aplicación web para identificar obras, interventorías y consultorías de infraestructura del Caribe en SECOP I y enviarlas a Google Sheets.

- Fechas de creación configurables; búsqueda por defecto **60 días hacia adelante**.
- La validación del portal se completa desde la misma página, con un navegador remoto (funciona en PC, tablet o celular).
- Resultados en Google Sheets: pestañas **Para cargar**, **Revision** y **Corridas**, sin duplicar constancias.

## Variables secretas (Settings → Variables and secrets del Space)
| Nombre | Contenido |
|---|---|
| `GOOGLE_SERVICE_ACCOUNT_JSON` | Contenido completo del archivo JSON de la cuenta de servicio |
| `SHEET_ID` | ID del Google Sheet (lo que va entre `/d/` y `/edit` en su URL) |
| `APP_PASSWORD` | Contraseña para entrar a la app |

## Reglas
- Obra: cuantía mayor a $1.000.000.000.
- Interventoría: cuantía mayor a $200.000.000.
- Consultoría relacionada con obras: cualquier cuantía; otras consultorías → Revisión.
- Tipos inferidos por el objeto, fechas no confirmadas o ejecución fuera del Caribe → Revisión.
