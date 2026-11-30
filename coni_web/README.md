# Coni · Asistente virtual de CONALEP Puebla

Chatbot que orienta sobre carreras, planteles, trámites y servicios de CONALEP, y que
investiga cualquier tema en internet. Funciona como **página web** y como **app instalable**
en Android, iPhone y computadora (PWA).

## Qué puede hacer

- **Chat de texto** con respuestas locales sobre CONALEP, calculadora, charla breve y nombre del usuario.
- **Investigación en internet**: busca en Wikipedia y DuckDuckGo, *entra a las páginas* encontradas
  y se queda con las frases que sí hablan del tema. Muestra la **Fuente** de cada respuesta.
- **Leer más**: cada respuesta larga trae un botón que despliega el resto, y cada fuente es un
  botón que abre la página original en otra pestaña.
- **Mensajes de audio**: toca el micrófono, habla, vuelve a tocarlo y se envía. Coni transcribe
  y responde (máximo 60 s).
- **Fotos**: toca la cámara y elige o toma una foto; puedes escribir un mensaje junto con ella.
  Si el servidor tiene Tesseract instalado, Coni lee el texto que haya en la imagen.
- **Escuchar**: botón en cada respuesta para que Coni la lea en voz alta, y un interruptor en el
  encabezado para leer todas automáticamente.
- **Historial**: las conversaciones se guardan (SQLite) y cada persona solo ve las suyas.
- **App instalable**, modo oscuro automático y abre aunque no haya internet (solo la pantalla;
  para conversar sí se necesita conexión).

## Archivos

```
coni_web/
├── app.py                   servidor Flask (API de chat, audio, fotos, historial)
├── cerebro.py               inteligencia de Coni + buscador (sin tkinter)
├── chatbot_conalep.py       versión de ESCRITORIO (tkinter), usa cerebro.py
├── database.py              base de datos SQLite
├── medios.py                audio a texto y procesamiento de fotos
├── crear_iconos.py          genera los iconos de la app desde el avatar
├── requirements.txt         librerías necesarias
├── Procfile                 arranque en servicios de hospedaje
├── templates/index.html     página
└── static/
    ├── style.css            diseño (celular, computadora, modo oscuro)
    ├── script.js            lógica del navegador
    ├── sw.js                service worker (funcionar sin conexión)
    ├── manifest.webmanifest datos de la app instalable
    ├── avatar_conalep.png
    └── icons/               iconos de la app (los crea crear_iconos.py)
```

## Instalación

Necesitas Python 3.10 o más nuevo.

```bash
python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # Mac / Linux
pip install -r requirements.txt
python crear_iconos.py         # solo la primera vez
python app.py
```

Abre **http://localhost:5000**. La versión de escritorio sigue disponible con `python chatbot_conalep.py`.

## Usarlo en el celular

El micrófono y la instalación como app **solo funcionan con HTTPS** (`localhost` cuenta como seguro).
Por eso, desde el celular tienes tres caminos:

1. **Solo probar el chat (misma red Wi‑Fi)**: arranca con `CONI_HOST=0.0.0.0 python app.py`
   (en Windows PowerShell: `$env:CONI_HOST="0.0.0.0"; python app.py`) y abre `http://IP-DE-TU-PC:5000`.
   El chat, las fotos y la lectura en voz alta funcionan; **el micrófono y la instalación no**.
2. **Probar todo con HTTPS temporal**: usa un túnel (por ejemplo Cloudflare Tunnel o ngrok) que apunte
   al puerto 5000; te da una dirección `https://...` para abrir en el celular.
3. **Publicarlo** en un servicio de hospedaje con HTTPS (ver abajo). Es la opción definitiva.

### Instalar como app

- **Android (Chrome)**: botón de descarga en el encabezado de Coni, o menú ⋮ → *Instalar app*.
- **iPhone (Safari)**: botón *Compartir* → *Agregar a pantalla de inicio*. Coni muestra esta guía
  al tocar el botón de descarga del encabezado.
- **Computadora (Chrome / Edge)**: botón de descarga del encabezado, o el icono de instalar en la barra de direcciones.

## Funciones opcionales

| Función | Qué instalar |
|---|---|
| Mensajes de audio | `pip install SpeechRecognition` (ya está en `requirements.txt`). Usa el reconocimiento de voz gratuito de Google, necesita internet. |
| Leer texto de fotos | `pip install pytesseract` y el programa **Tesseract** con el idioma español (`spa`). En Windows indica su ruta con la variable `TESSERACT_CMD`. |

Sin ellas, Coni avisa con un mensaje claro y todo lo demás sigue funcionando.

## Publicarlo en internet

1. Sube la carpeta a un servicio que ejecute Python (Render, Railway, PythonAnywhere, Fly.io, etc.;
   revisa sus planes vigentes).
2. Comando de arranque: `gunicorn app:app --workers 1 --threads 8 --timeout 60` (ya está en `Procfile`).
   **Usa 1 solo worker**: la memoria de cada conversación vive en el proceso.
3. Define las variables `CONI_SECRET_KEY` (texto largo al azar) y `CONI_HTTPS=1`.
4. Algunos servicios borran el disco al reiniciar. Si quieres conservar el historial y las fotos,
   usa un disco persistente y apunta `CONI_DB` y `CONI_SUBIDAS` a él.

### Variables de entorno

| Variable | Para qué sirve | Por defecto |
|---|---|---|
| `CONI_HOST` | `0.0.0.0` para aceptar otros dispositivos | `127.0.0.1` |
| `PORT` | puerto | `5000` |
| `CONI_DEBUG` | `1` para modo desarrollo (nunca en internet) | apagado |
| `CONI_SECRET_KEY` | clave que firma las cookies | se crea en `.clave_secreta` |
| `CONI_HTTPS` | `1` si usas HTTPS (cookie segura) | apagado |
| `CONI_DB` / `CONI_SUBIDAS` | rutas de la base de datos y las fotos | junto a `app.py` |
| `TESSERACT_CMD` | ruta de Tesseract | busca en el PATH |

## API

| Método y ruta | Descripción |
|---|---|
| `POST /api/chat` | `{mensaje, conversacion_id}` → respuesta de Coni |
| `POST /api/audio` | WAV en el campo `audio` → transcripción y respuesta |
| `POST /api/imagen` | campos `imagen` y `pie` → respuesta |
| `GET/POST /api/conversaciones` | listar / crear |
| `GET /api/conversaciones/<id>/mensajes` | mensajes de una conversación |
| `DELETE /api/conversaciones/<id>` | borrar |
| `GET /api/estado` | funciones disponibles en el servidor |

La respuesta trae `texto`, `detalle` (lo que se ve con *Leer más*), `enlaces`, `sugerencias` y `fuente`.

## Problemas comunes

- **«Faltan las librerías de búsqueda»**: `pip install wikipedia ddgs`.
- **El micrófono no responde**: abre la página con `https://` o `localhost` y permite el micrófono.
- **Si cambias `style.css` o `script.js` y el celular no lo refleja**: sube el número de `VERSION` en `static/sw.js`.
- **No suena la voz en iPhone**: sube el volumen y quita el modo silencio; toca el botón *Escuchar* una vez.
- **DuckDuckGo no devuelve resultados**: puede limitar peticiones temporales; espera unos minutos.

## Privacidad y seguridad

- Cada navegador recibe un identificador anónimo en una cookie; nadie ve conversaciones ajenas.
- Las fotos se reducen y se les borran los datos ocultos (ubicación GPS, modelo del teléfono).
- Los audios no se guardan en el servidor; se envían al reconocimiento de voz de Google para transcribirlos.
- Los enlaces solo se abren si son `http/https`, y el servidor nunca visita direcciones de redes privadas.
- Límite de 20 mensajes por minuto por persona.

## Cambios respecto a la versión anterior

- `chatbot_conalep.py` importaba `tkinter`, que no existe en un servidor: la lógica pasó a `cerebro.py`.
- Antes había un solo Coni para todos los usuarios (se mezclaban nombres y temas): ahora hay uno por conversación.
- `database.py` ya se usa de verdad (antes no estaba conectado) y se le agregaron dueño por conversación y datos extra.
- La página ignoraba `enlaces`, `sugerencias` y `fuente`; por eso «Leer más» no hacía nada. Ahora se muestran todos.
- Investigación nueva: elige mejor el artículo, avisa cuando un tema es ambiguo, lee el contenido de las páginas,
  recuerda búsquedas recientes (15 min) y trae «Leer más».
- Se corrigieron espacios que faltaban en la respuesta «¿quién te creó?» (salía «trámitesescolares») y se pasó a femenino («Fui creada»).
  Revisa la ortografía de los nombres del equipo y de la maestra, que se dejaron tal cual.
