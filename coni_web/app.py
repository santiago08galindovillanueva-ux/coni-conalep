"""
   app.py: el servidor web de Coni (Flask).
   Sirve la pigina, la app instalable (PWA) y la API que usa JavaScript:
   chat de texto, mensajes de audio, fotos e historial de conversaciones.
   Para abrirlo:  python app.py   y entra a  http://localhost:5000
"""

import os
import re
import secrets  # claves y numeros al azar seguros
import time
from collections import defaultdict, deque
from datetime import timedelta

from flask import (Flask, abort, jsonify, render_template, request,
                   send_from_directory, session)

import database as bd
import medios
from cerebro import (MAX_MENSAJE, MENU, Buscador, GestorCerebros, Respuesta,
                     estado_busqueda)

CARPETA = os.path.dirname(os.path.abspath(__file__))
CARPETA_SUBIDAS = os.environ.get("CONI_SUBIDAS",
                                 os.path.join(CARPETA, "subidas"))
os.makedirs(CARPETA_SUBIDAS, exist_ok=True)

MAX_AUDIO = 4 * 1024 * 1024  # un audio de 60 segundos pesa unos 2 MB
# asi se llaman nuestras fotos
NOMBRE_FOTO = re.compile(r"^[0-9a-f]{32}\.jpg$")


# la clave secreta firma la cookie que identifica a cada persona
def leer_clave_secreta():
    if os.environ.get("CONI_SECRET_KEY"):  # en internet se pone como variable
        return os.environ["CONI_SECRET_KEY"]
    ruta = os.path.join(CARPETA, ".clave_secreta")
    if not os.path.exists(ruta):  # la primera vez crea una y la guarda
        with open(ruta, "w", encoding="utf-8") as archivo:
            archivo.write(secrets.token_hex(32))
        try:
            os.chmod(ruta, 0o600)  # solo el dueño puede leerla
        except OSError:
            pass
    with open(ruta, encoding="utf-8") as archivo:
        return archivo.read().strip()


app = Flask(__name__)
app.secret_key = leer_clave_secreta()
app.config.update(
    MAX_CONTENT_LENGTH=10 * 1024 * 1024,   # nada pesa mas de 10 MB
    SESSION_COOKIE_HTTPONLY=True,          # JavaScript no puede leer la cookie
    SESSION_COOKIE_SAMESITE="Lax",         # otras paginas no la pueden usar
    SESSION_COOKIE_SECURE=os.environ.get("CONI_HTTPS") == "1",
    PERMANENT_SESSION_LIFETIME=timedelta(days=365),
)

bd.crear_base_datos()                        # crea las tablas si no existen
medios.limpiar_imagenes_viejas(CARPETA_SUBIDAS)
# Creamos el cerebro de Coni (uno por conversacion, con un buscador compartido)
gestor = GestorCerebros(Buscador())


# ---------- identidad y limite de uso ----------
# cada navegador recibe un identificador al azar guardado en su cookie
def usuario_actual():
    if "uid" not in session:
        session["uid"] = secrets.token_hex(16)
        session.permanent = True
    return session["uid"]


PETICIONES = defaultdict(deque)  # uid -> momentos de sus ultimas peticiones


# evita que una persona sature la busqueda: maximo 20 mensajes por minuto
def demasiadas_peticiones(uid, limite=20, ventana=60):
    ahora = time.time()
    cola = PETICIONES[uid]
    while cola and ahora - cola[0] > ventana:
        cola.popleft()  # olvida las peticiones viejas
    if len(cola) >= limite:
        return True
    cola.append(ahora)
    if len(PETICIONES) > 5000:  # limpieza: quita a quienes ya no escriben
        for clave in [k for k, v in PETICIONES.items() if not v]:
            del PETICIONES[clave]
    return False


def error(mensaje, codigo):
    return jsonify({"error": mensaje}), codigo


# ---------- conversaciones ----------
# crea una conversacion nueva con el saludo de Coni ya guardado
def crear_conversacion(uid):
    bd.eliminar_vacias(uid)  # no deja acumular conversaciones vacias
    conversacion_id = bd.nueva_conversacion(usuario=uid)
    saludo = gestor.bienvenida()
    datos = saludo.a_diccionario()
    extra = {k: v for k, v in datos.items() if k != "texto"}
    bd.guardar_mensaje(conversacion_id, "coni", saludo.texto, extra)
    return conversacion_id


# usa la conversacion pedida si es de esta persona; si no, crea otra
def resolver_conversacion(uid, pedido):
    try:
        pedido = int(pedido)
    except (TypeError, ValueError):
        pedido = None
    if pedido and bd.conversacion_es_de(pedido, uid):
        return pedido
    return crear_conversacion(uid)


# guarda lo que dijo la persona, pide la respuesta y tambien la guarda
def contestar(conversacion_id, texto, extra_usuario, accion):
    id_mensaje = bd.guardar_mensaje(conversacion_id, "usuario", texto,
                                    extra_usuario)
    try:
        # si el servidor se reinicio, Coni recupera lo que le habias dicho
        respuesta = gestor.usar(
            conversacion_id, accion,
            previas=lambda: bd.obtener_preguntas(conversacion_id, id_mensaje))
    except Exception:
        # si algo falla avisa en vez de romper la pagina
        app.logger.exception("Error al responder")
        respuesta = Respuesta("Tuve un problema al procesar tu mensaje. "
                              "¿Puedes intentarlo de nuevo?", sugerencias=MENU)
    datos = respuesta.a_diccionario()
    extra = {k: v for k, v in datos.items() if k != "texto"}
    bd.guardar_mensaje(conversacion_id, "coni", respuesta.texto, extra)
    # la primera pregunta se convierte en el nombre de la conversacion
    if bd.obtener_titulo(conversacion_id) == bd.TITULO_INICIAL:
        bd.poner_titulo(conversacion_id, (texto or "Foto")[:40])
    datos["conversacion_id"] = conversacion_id
    return datos


# ---------- paginas y archivos de la app ----------
@app.route("/")
def inicio():
    return render_template("index.html")


# el service worker debe servirse desde la raiz para controlar toda la app
@app.route("/sw.js")
def service_worker():
    respuesta = send_from_directory(app.static_folder, "sw.js",
                                    mimetype="application/javascript")
    # siempre revisa si hay nuevo
    respuesta.headers["Cache-Control"] = "no-cache"
    return respuesta


@app.route("/manifest.webmanifest")
def manifiesto():
    return send_from_directory(app.static_folder, "manifest.webmanifest",
                               mimetype="application/manifest+json")


# entrega las fotos que subieron (solo con nombres validos, nunca rutas)
@app.route("/media/<nombre>")
def media(nombre):
    if not NOMBRE_FOTO.match(nombre):
        abort(404)
    respuesta = send_from_directory(CARPETA_SUBIDAS, nombre)
    respuesta.headers["Cache-Control"] = "private, max-age=86400"
    return respuesta


# ---------- API ----------
# dice que funciones estan disponibles en este servidor
@app.get("/api/estado")
def api_estado():
    return jsonify({"audio": medios.AUDIO_DISPONIBLE,
                    "ocr": medios.OCR_DISPONIBLE,
                    "busqueda": estado_busqueda()})


@app.get("/api/conversaciones")
def api_listar():
    return jsonify(bd.obtener_conversaciones(usuario_actual()))


@app.post("/api/conversaciones")
def api_nueva():
    uid = usuario_actual()
    conversacion_id = crear_conversacion(uid)
    return jsonify({"id": conversacion_id,
                    "mensajes": bd.obtener_mensajes(conversacion_id, uid)})


@app.get("/api/conversaciones/<int:conversacion_id>/mensajes")
def api_mensajes(conversacion_id):
    uid = usuario_actual()
    if not bd.conversacion_es_de(conversacion_id, uid):
        return error("Esa conversación no existe.", 404)
    return jsonify({"id": conversacion_id,
                    "mensajes": bd.obtener_mensajes(conversacion_id, uid)})


@app.delete("/api/conversaciones/<int:conversacion_id>")
def api_borrar(conversacion_id):
    if not bd.eliminar_conversacion(conversacion_id, usuario_actual()):
        return error("Esa conversación no existe.", 404)
    return jsonify({"ok": True})


# mensaje de texto
@app.post("/api/chat")
def conversar():
    uid = usuario_actual()
    if demasiadas_peticiones(uid):
        return error("Vas muy rápido. Espera unos segundos.", 429)
    datos = request.get_json(silent=True) or {}
    mensaje = str(datos.get("mensaje", "")).strip()[:MAX_MENSAJE]
    if not mensaje:
        return error("Escribe un mensaje.", 400)
    conversacion_id = resolver_conversacion(uid, datos.get("conversacion_id"))
    # Enviamos la pregunta al cerebro de ESTA conversacion
    return jsonify(contestar(conversacion_id, mensaje, {"tipo": "texto"},
                             lambda cerebro: cerebro.responder(mensaje)))


# mensaje de audio: llega en WAV, se pasa a texto y se contesta como un mensaje
@app.post("/api/audio")
def api_audio():
    uid = usuario_actual()
    if demasiadas_peticiones(uid):
        return error("Vas muy rápido. Espera unos segundos.", 429)
    archivo = request.files.get("audio")
    if not archivo:
        return error("No llegó ningún audio.", 400)
    audio = archivo.read(MAX_AUDIO + 1)
    if len(audio) > MAX_AUDIO:
        return error("El audio es demasiado largo (máximo 60 segundos).", 413)
    if not audio.startswith(b"RIFF"):  # todos los WAV empiezan con "RIFF"
        return error("Formato de audio no válido.", 415)
    texto, fallo = medios.transcribir_audio(audio)
    if fallo:
        return error(fallo, 503)
    if not texto:
        return error("No pude entender el audio. Habla cerca del micrófono "
                     "e inténtalo otra vez.", 422)
    texto = texto[:MAX_MENSAJE]
    conversacion_id = resolver_conversacion(uid,
                                            request.form.get("conversacion_id")
                                            )
    datos = contestar(conversacion_id, texto, {"tipo": "audio"},
                      lambda cerebro: cerebro.responder(texto))
    datos["transcripcion"] = texto  # la pagina la muestra debajo del audio
    return jsonify(datos)


# foto (con o sin texto escrito)
@app.post("/api/imagen")
def api_imagen():
    uid = usuario_actual()
    if demasiadas_peticiones(uid):
        return error("Vas muy rápido. Espera unos segundos.", 429)
    archivo = request.files.get("imagen")
    if not archivo:
        return error("No llegó ninguna imagen.", 400)
    pie = (request.form.get("pie") or "").strip()[:MAX_MENSAJE]
    nombre, imagen, fallo = medios.guardar_imagen(archivo.stream,
                                                  CARPETA_SUBIDAS)
    if fallo:
        return error(fallo, 415)
    detectado = medios.leer_texto(imagen)  # texto dentro de la foto (OCR)
    conversacion_id = resolver_conversacion(uid,
                                            request.form.get("conversacion_id")
                                            )
    url = f"/media/{nombre}"
    datos = contestar(
        conversacion_id, pie, {"tipo": "imagen", "imagen": url},
        lambda cerebro: cerebro.responder_imagen(detectado, pie,
                                                 medios.OCR_DISPONIBLE))
    datos["imagen"] = url
    return jsonify(datos)


# ---------- seguridad y errores ----------
# cabeceras que le dicen al navegador que no ejecute nada raro
@app.after_request
def cabeceras_seguridad(respuesta):
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    respuesta.headers["Referrer-Policy"] = "same-origin"
    respuesta.headers["Permissions-Policy"] = (
        "microphone=(self), camera=(self), geolocation=()")
    respuesta.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' blob: data:; "
        "media-src 'self' blob:; style-src 'self'; script-src 'self'; "
        "connect-src 'self'; manifest-src 'self'; worker-src 'self'; "
        "base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
    if request.path.startswith("/api/"):
        respuesta.headers["Cache-Control"] = "no-store"  # nunca guardar chats
    return respuesta


@app.errorhandler(413)
def archivo_grande(_):
    return error("El archivo es demasiado grande (máximo 10 MB).", 413)


@app.errorhandler(404)
def no_encontrado(_):
    if request.path.startswith("/api/"):
        return error("No encontrado.", 404)
    return "Página no encontrada", 404


@app.errorhandler(500)
def fallo_interno(_):
    if request.path.startswith("/api/"):
        return error("Error interno del servidor.", 500)
    return "Error interno del servidor", 500


if __name__ == "__main__":
    # 127.0.0.1 = solo esta computadora. Para abrirlo desde el celular en la
    # misma red usa:  CONI_HOST=0.0.0.0  (ver el README)
    app.run(host=os.environ.get("CONI_HOST", "127.0.0.1"),
            port=int(os.environ.get("PORT", 5000)),
            debug=os.environ.get("CONI_DEBUG") == "1")
