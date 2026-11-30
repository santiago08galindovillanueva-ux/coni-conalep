"""
   medios.py: todo lo que tiene que ver con AUDIOS y FOTOS.
   - Audio: convierte la voz en texto (para que Coni entienda lo que dijiste).
   - Foto: la revisa, la reduce, le quita los datos ocultos (como la ubicación)
     y, si el servidor tiene Tesseract instalado, lee el texto que haya en
     ella.
"""

import io  # trata los bytes como si fueran un archivo
import os
import re
import shutil  # averigua si Tesseract esta instalado en la computadora
import time
import uuid  # nombres al azar para las fotos (nadie los puede adivinar)

from PIL import Image, ImageOps, UnidentifiedImageError

# Librería para pasar voz a texto (opcional)
try:
    import speech_recognition as sr
except ImportError:
    sr = None

# Librería para leer texto dentro de fotos (opcional, necesita Tesseract)
try:
    import pytesseract
    if os.environ.get("TESSERACT_CMD"):  # ruta manual (comun en Windows)
        pytesseract.pytesseract.tesseract_cmd = os.environ["TESSERACT_CMD"]
except ImportError:
    pytesseract = None

AUDIO_DISPONIBLE = sr is not None
OCR_DISPONIBLE = pytesseract is not None and (
    shutil.which("tesseract") is not None
    or os.path.exists(os.environ.get("TESSERACT_CMD", "")))

MAX_LADO = 1280  # las fotos se reducen a 1280 px como maximo


# pasa un audio WAV a texto usando el reconocimiento de voz de Google
def transcribir_audio(datos_wav):
    """Devuelve (texto, error). texto="" si no se entendio nada."""
    if sr is None:
        return None, ("Falta instalar la librería de voz. "
                      "Ejecuta: pip install SpeechRecognition")
    reconocedor = sr.Recognizer()
    try:
        with sr.AudioFile(io.BytesIO(datos_wav)) as fuente:
            audio = reconocedor.record(fuente)  # lee todo el audio
        texto = reconocedor.recognize_google(audio, language="es-MX")
        return texto.strip(), None
    except sr.UnknownValueError:
        return "", None  # hablaron pero no se entendio nada
    except sr.RequestError:
        return None, ("No pude conectarme al servicio de voz. "
                      "Revisa tu conexión a internet.")
    except Exception:
        return None, "No pude leer ese audio. Intenta grabarlo otra vez."


# revisa que el archivo sea una foto de verdad, la reduce y la guarda
def guardar_imagen(flujo, carpeta):
    """Devuelve (nombre_del_archivo, imagen_PIL, error)."""
    try:
        imagen = Image.open(flujo)
        imagen.load()  # si el archivo esta danado, falla aqui
        imagen = ImageOps.exif_transpose(imagen)  # la gira como se tomo
        # las fotos con transparencia se pegan sobre fondo blanco
        if imagen.mode in ("RGBA", "LA", "P"):
            rgba = imagen.convert("RGBA")
            fondo = Image.new("RGB", rgba.size, "white")
            fondo.paste(rgba, mask=rgba.getchannel("A"))
            imagen = fondo
        else:
            imagen = imagen.convert("RGB")
        imagen.thumbnail((MAX_LADO, MAX_LADO))
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        return None, None, "Ese archivo no parece una imagen válida."
    nombre = uuid.uuid4().hex + ".jpg"
    # al guardar de nuevo se pierden los datos ocultos
    # (GPS, modelo del celular)
    imagen.save(os.path.join(carpeta, nombre), "JPEG", quality=85,
                optimize=True)
    return nombre, imagen, None


# lee el texto que aparezca dentro de la foto (si Tesseract esta instalado)
def leer_texto(imagen):
    if not OCR_DISPONIBLE:
        return ""
    try:
        gris = ImageOps.grayscale(imagen)
        try:
            texto = pytesseract.image_to_string(gris, lang="spa+eng",
                                                timeout=15)
        except pytesseract.TesseractError:  # falta el idioma español
            texto = pytesseract.image_to_string(gris, timeout=15)
    except Exception:
        return ""
    texto = re.sub(r"\s+", " ", texto).strip()
    # si casi no hay palabras reales es ruido (foto de un paisaje, etc.)
    palabras = [p for p in texto.split() if len(p) >= 3 and p.isalpha()]
    return texto if len(palabras) >= 3 else ""


# borra fotos viejas para no llenar el disco del servidor
def limpiar_imagenes_viejas(carpeta, dias=30):
    limite = time.time() - dias * 86400
    for nombre in os.listdir(carpeta):
        ruta = os.path.join(carpeta, nombre)
        try:
            if nombre.endswith(".jpg") and os.path.getmtime(ruta) < limite:
                os.remove(ruta)
        except OSError:
            pass  # si no se puede borrar ahora, se intenta la proxima vez
