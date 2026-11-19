# JobRadar ☁️ — 100 % en la nube, sin instalar nada

GitHub revisa vacantes cada ~5 min → te avisa por Telegram con botón 🚀 POSTULAR AHORA →
el panel en Streamlit te muestra todo ordenado por minutos. Todo desde el navegador.

## PASO 1 · Bot de Telegram
1. Telegram → **@BotFather** → `/newbot` → copia el **token**.
2. Escríbele `hola` a tu bot.
3. Navegador: `https://api.telegram.org/botTU_TOKEN/getUpdates` → copia el número de `"chat":{"id":` → **chat_id**.

## PASO 2 · Gmail (para las alertas de LinkedIn)
1. Cuenta de Google → Seguridad → activa **Verificación en 2 pasos**.
2. Busca **Contraseñas de aplicaciones** → crea una llamada JobRadar → copia las 16 letras.
3. Gmail → ⚙️ Ver toda la configuración → **Reenvío y correo POP/IMAP** → **Habilitar IMAP** → Guardar.
4. LinkedIn: busca cada cargo → filtro **últimas 24 horas** → activa **Alerta de empleo**
   (Gestionar alertas: Diaria · Correo + notificación) usando ese Gmail.

## PASO 3 · Subir a GitHub
1. github.com → **New repository** → nombre `jobradar` → **Public** → marca *Add a README* → Create.
   (Público porque los repos privados tienen minutos gratis limitados y el radar se agotaría.
   Tus claves NO quedan visibles: van en Secrets.)
2. Descomprime el ZIP. En el repo: **Add file → Upload files** → arrastra TODO el contenido de la carpeta → **Commit changes**.
3. Verifica que exista la carpeta `.github/workflows`. Si no aparece:
   **Add file → Create new file** → nombre `.github/workflows/radar.yml` → pega el contenido de ese archivo → Commit.
   Repite con `probar_telegram.yml`.

## PASO 4 · Secrets en GitHub
Repo → **Settings → Secrets and variables → Actions → New repository secret**. Crea:
| Nombre | Valor |
|---|---|
| TELEGRAM_TOKEN | token de BotFather |
| TELEGRAM_CHAT_ID | tu chat_id |
| GMAIL_USUARIO | tucorreo@gmail.com |
| GMAIL_CLAVE_APP | las 16 letras |
(Opcional, pestaña **Variables**: `EMPRESAS_LEVER`, `EMPRESAS_GREENHOUSE` separadas por coma.)

## PASO 5 · Encender el radar
1. Pestaña **Actions** → si pide, **I understand… enable them**.
2. **Probar Telegram** → **Run workflow** → te llega un mensaje. ✅
3. **JobRadar** → **Run workflow** (primera corrida). Desde ahí corre solo cada ~5 min.

## PASO 6 · Token para el panel
github.com → foto → **Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token**
- Repository access: **Only select repositories** → `jobradar`
- Permissions → **Contents: Read and write** → Generate → copia el token.

## PASO 7 · Publicar el panel en Streamlit
1. **share.streamlit.io** → entra con GitHub → **Create app** → repo `jobradar`, rama `main`, archivo `app.py`.
2. **Advanced settings → Secrets** → pega (con tus datos):
```
APP_CLAVE = "tu-clave-para-entrar"
GITHUB_REPO = "TU_USUARIO/jobradar"
GITHUB_TOKEN = "github_pat_..."
```
3. **Deploy**. Guarda el link en favoritos del celular y del PC.

## Ajustes
Edita `perfil.yaml` directo en GitHub (ícono ✏️): cargos, skills, umbrales de alerta.

## Lo que debes saber
- GitHub no garantiza los 5 minutos exactos: en horas pico puede atrasarse o saltarse una ronda.
- "DETECTADA hace X" en LinkedIn = cuándo llegó el correo de alerta, no la publicación exacta.
- Si el panel dice que está dormido, toca el botón para despertarlo (~1 min). Las alertas de Telegram no dependen del panel.
- Si Telegram dice 400/401: revisa token/chat_id. Si el correo falla: revisa la contraseña de aplicación y que IMAP esté activo.
  Los errores se ven en Actions → JobRadar → la última corrida → "Buscar vacantes".
