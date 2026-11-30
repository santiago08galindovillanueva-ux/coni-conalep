"""
En este proyecto se hizo un chat bot
que auyda a los estudiantes del conalep
con tramites, palnteles carrera con informacion
local y investigacion en el internet ademas de avisar
si la inforacion es local o te internet.
El programa esta para computadoras y telefonos(android y iphon)
en forma de aplicacion y paguina web
"""

import ast
import ipaddress  # revisa que una direccion web sea publica (seguridad)
import operator  # junto con ast sirve para la calculadora
import random
import re  # detecta nombres operaciones y quita espacios o letras de mas
import socket  # averigua a que direccion apunta una pagina web
import threading  # varias personas pueden usar a Coni a la vez
import time  # marca cuando se guardo algo en la memoria
import unicodedata  # quita acentos
import warnings  # quita los avisos modestos
# busca en varios lugares a la vez
from concurrent.futures import ThreadPoolExecutor, as_completed
from concurrent.futures import TimeoutError as TiempoAgotado
from dataclasses import dataclass, field, replace  # guarda datos
from datetime import datetime  # ve la hora y la fecha
from difflib import SequenceMatcher  # detecta la falta de ortografia
from urllib.parse import urljoin, urlparse  # parte las direcciones web

# Oculta avisos inofensivos de las librerías
warnings.filterwarnings("ignore")

# Librería de búsqueda 1: Wikipedia
try:
    import wikipedia
    wikipedia.set_lang("es")
except ImportError:
    wikipedia = None

# Librería de búsqueda 2: DuckDuckGo
try:
    from ddgs import DDGS
except ImportError:
    try:
        from duckduckgo_search import DDGS
    except ImportError:
        DDGS = None

# Librerías para leer por dentro las páginas que encuentra el buscador
# (wikipedia ya las instala solas: requests y beautifulsoup4)
try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    requests = None
    BeautifulSoup = None


URL_CONALEP = "https://www.conalep.edu.mx"
ENLACE_OFICIAL = ("Sitio oficial de CONALEP", URL_CONALEP)
FUENTE_LOCAL = "información local de CONALEP"

MENU = ["Carreras", "Planteles", "Trámites", "Servicios"]
MAX_MENSAJE = 300  # caracteres que se leen de cada mensaje

# ajustes de la investigación en internet
TIEMPO_CACHE = 15 * 60       # segundos que se recuerda una búsqueda ya hecha
MAX_PAGINAS = 2              # páginas web que se leen por dentro
MAX_BYTES_PAGINA = 600_000   # lo máximo que se descarga de cada página
ESPERA_PAGINAS = 9           # segundos máximos esperando a las páginas
AGENTE_WEB = "Mozilla/5.0 (compatible; ConiBot/1.0; proyecto escolar CONALEP)"

# palabras que se pueden o frases que puede utilizar
INTENCIONES = {
    "creado_por": {
        "palabras": ["creado", "creadores", "creador", "crearon"],
        "frases": ["porque te creo", "para que te creo",
                   "porque fuistes creado",
                   "para que fuistes creado",
                   "Quiénes te crearon",
                   "Quién te programó",
                   "Quienes te crearon"],
                   },

    "carreras": {
        "palabras": ["carrera", "carreras", "estudiar", "oferta",
                     "especialidad", "especialidades", "bachillerato",
                     "estudio", "profesion"],
        "frases": ["que puedo estudiar", "que carreras",
                   "oferta educativa"],
    },
    "planteles": {
        "palabras": ["plantel", "planteles", "ubicacion", "ubicaciones",
                     "direccion", "sede", "campus", "cercano"],
        "frases": ["mas cercano", "cerca de mi"],
    },
    "tramites": {
        "palabras": ["tramite", "tramites", "inscripcion", "inscribir",
                     "inscribirme", "requisitos", "documentos", "ficha",
                     "admision", "ingreso", "ingresar", "reinscripcion",
                     "papeles", "convocatoria"],
        "frases": ["como me inscribo", "como entro"],
    },
    "servicios": {
        "palabras": ["servicio", "servicios", "beca", "becas", "practicas",
                     "titulacion", "certificacion", "biblioteca",
                     "vinculacion"],
        "frases": ["servicio social"],
    },
    "duracion": {
        "palabras": ["duracion", "dura", "semestre", "semestres"],
        "frases": ["cuanto dura", "cuantos semestres", "cuantos anos",
                   "cuanto tiempo dura"],
    },
    "costo": {
        "palabras": ["costo", "costos", "cuesta", "precio", "cuota",
                     "cuotas", "gratis", "mensualidad"],
        "frases": ["cuanto cuesta", "cuanto se paga", "es gratis"],
    },
    "que_es_conalep": {
        "palabras": [],
        "frases": ["que es conalep", "que es el conalep",
                   "que significa conalep", "sobre conalep",
                   "acerca de conalep"],
    },
    "busqueda": {
        "palabras": ["explica", "define"],
        "frases": ["que es", "que son", "quien es", "quien fue",
                   "dime sobre", "hablame de", "cuentame de",
                   "cuentame sobre", "investigar sobre"],
        "fuertes": ["busca", "buscar", "busco", "buscame", "investiga",
                    "investigar", "averigua"],
    },
    "identidad": {
        "palabras": [],
        "frases": ["quien eres", "como te llamas", "tu nombre",
                   "eres un robot"],
    },
    "hora": {
        "palabras": [],
        "frases": ["que hora", "hora es", "que dia es", "que fecha",
                   "fecha de hoy", "dime la hora"],
    },
    "historial": {
        "palabras": ["historial"],
        "frases": ["que te pregunte", "mis preguntas"],
    },
    "ayuda": {
        "palabras": ["ayuda", "ayudame", "opciones", "menu", "comandos"],
        "frases": ["que puedes hacer", "como funcionas"],
    },
    "gracias": {
        "palabras": ["gracias", "agradezco", "thanks", "grax"],
        "frases": [],
    },
    "despedida": {
        "palabras": ["adios", "bye", "chao", "chau", "despedida"],
        "frases": ["hasta luego", "hasta pronto", "nos vemos", "me voy"],
    },
    "saludo": {
        "palabras": ["hola", "buenas", "buenos", "hey", "saludos", "ola",
                     "hello"],
        "frases": ["buenos dias", "buenas tardes", "buenas noches",
                   "que tal"],
    },
    "seguimiento": {
        "palabras": ["detalles", "amplia", "ampliar", "si", "claro", "dale",
                     "ok", "vale", "adelante"],
        "frases": ["mas informacion", "dime mas", "cuentame mas",
                   "mas detalles", "por favor"],
    },
}

# Palabras que no importan
PALABRAS_VACIAS = {
    "busca", "buscar", "busco", "buscame", "investiga", "investigar",
    "averigua", "informacion", "sobre", "de", "del", "la", "el", "los",
    "las", "un", "una", "que", "es", "son", "quien", "fue", "dime",
    "hablame", "cuentame", "explica", "define", "por", "favor", "en",
    "internet", "web", "acerca", "me", "puedes", "podrias", "quiero",
    "saber", "conocer", "tema", "algo", "mas", "para", "con", "y", "a",
}

# carrera y breve descripcion
CARRERAS = {
    "informatica": (
        "Informática",
        "Desarrollo de software, redes, soporte técnico y bases de datos.",
    ),
    "enfermeria": (
        "Enfermería General",
        "Cuidado y atención de pacientes en hospitales, clínicas y "
        "comunidad.",
    ),
    "electromecanica": (
        "Electromecánica Industrial",
        "Instalación y mantenimiento de equipos eléctricos y mecánicos.",
    ),
    "administracion": (
        "Administración",
        "Gestión de recursos y procesos para apoyar a las empresas.",
    ),
    "contabilidad": (
        "Contabilidad",
        "Registros financieros, impuestos y nóminas.",
    ),
    "autotronica": (
        "Autotrónica",
        "Diagnóstico y mantenimiento de sistemas electrónicos de "
        "vehículos (es la carrera automotriz).",
    ),
    "mecatronica": (
        "Mecatrónica",
        "Combina mecánica, electrónica y control para automatizar "
        "procesos.",
    ),
    "alimentos": (
        "Alimentos y Bebidas",
        "Preparación, higiene y servicio de alimentos.",
    ),
}

# palabras que puede utilisar para referirse a las carreras
ALIAS_CARRERAS = {
    "automotriz": "autotronica", "automotrices": "autotronica",
    "automovil": "autotronica", "automoviles": "autotronica",
    "auto": "autotronica", "autos": "autotronica",
    "carro": "autotronica", "carros": "autotronica",
    "coche": "autotronica", "coches": "autotronica",
    "vehiculos": "autotronica",
    "computacion": "informatica", "programacion": "informatica",
    "sistemas": "informatica", "computadoras": "informatica",
    "enfermero": "enfermeria", "enfermera": "enfermeria",
    "contador": "contabilidad", "contaduria": "contabilidad",
    "cocina": "alimentos", "gastronomia": "alimentos",
    "robotica": "mecatronica", "electricidad": "electromecanica",
}

# estados que puede escribir el usuario
ESTADOS = [
    "Aguascalientes", "Baja California Sur", "Baja California", "Campeche",
    "Chiapas", "Chihuahua", "Ciudad de México", "Coahuila", "Colima",
    "Durango", "Estado de México", "Guanajuato", "Guerrero", "Hidalgo",
    "Jalisco", "Michoacán", "Morelos", "Nayarit", "Nuevo León", "Oaxaca",
    "Puebla", "Querétaro", "Quintana Roo", "San Luis Potosí", "Sinaloa",
    "Sonora", "Tabasco", "Tamaulipas", "Tlaxcala", "Veracruz", "Yucatán",
    "Zacatecas",
]

# forma de referirse a cdmx
ALIAS_ESTADOS = {"cdmx": "Ciudad de México", "edomex": "Estado de México"}

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado",
        "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]

# chistes malos que me dio mi hermano
CHISTES = [
    "¿Por qué los programadores confunden Halloween con Navidad? "
    "Porque 31 OCT = 25 DEC.",
    "¿Qué le dice un bit a otro? Nos vemos en el bus.",
    "Mi código funciona y no sé por qué. Mi código no funciona y "
    "tampoco sé por qué.",

    # datos que no sirven de nada
]
DATOS_CURIOSOS = [
    "Los pulpos tienen tres corazones y sangre azul.",
    "La miel bien guardada puede conservarse por siglos sin echarse "
    "a perder.",
    "ELIZA, uno de los primeros chatbots, se creó en los años 60.",
]

# respuesta a preguntas amables
RESPUESTAS_SIMPLES = [
    (["como estas", "como te va", "que tal estas", "como te sientes"],
     ["¡Muy bien, gracias por preguntar! ¿Y tú, cómo estás?",
      "¡Excelente! Lista para ayudarte. ¿Y tú, cómo vas?"]),
    (["que edad tienes", "cuantos anos tienes"],
     ["Soy un programa, así que no tengo edad, pero siempre estoy lista "
      "para ayudarte."]),
    (["quien te creo", "quien te hizo", "quien te programo",
      "quien te desarrollo"],
     ["Me programaron como proyecto en Python para orientar a quienes "
      "quieren conocer CONALEP."]),
    (["chiste"], CHISTES),
    (["dato curioso", "dime algo curioso"], DATOS_CURIOSOS),
    (["que idiomas hablas", "hablas ingles"],
     ["Por ahora hablo español."]),
    (["donde vives", "donde estas"],
     ["Vivo dentro de tu computadora, en un archivo de Python."]),
    (["que haces", "a que te dedicas"],
     ["Oriento sobre carreras, planteles, trámites y servicios de "
      "CONALEP, y busco temas en internet."]),
    (["eres humana", "eres una persona", "eres real"],
     ["No, soy una asistente virtual, pero haré lo posible por ayudarte."]),
    (["estas ahi", "me escuchas"],
     ["¡Aquí estoy! ¿En qué te ayudo?"]),
    (["color favorito"],
     ["El verde CONALEP, por supuesto."]),
    (["eres genial", "buen trabajo", "eres lista", "me ayudaste"],
     ["¡Gracias! Me alegra serte útil."]),
    (["te quiero", "te amo"],
     ["¡Qué lindo! Yo estoy aquí para ayudarte con CONALEP."]),
]

# reconoce nombre
PATRON_NOMBRE = re.compile(
    r"\b(?:me llamo|mi nombre es)\s+([a-záéíóúüñ]{2,20})",
    re.IGNORECASE)

# Calculadora simple
OPERACIONES = {
    ast.Add: operator.add, ast.Sub: operator.sub,
    ast.Mult: operator.mul, ast.Div: operator.truediv,
}
PALABRAS_OPERADOR = [
    (" multiplicado por ", "*"), (" dividido entre ", "/"),
    (" dividido por ", "/"), (" por ", "*"), (" entre ", "/"),
    (" mas ", "+"), (" más ", "+"), (" menos ", "-"),
]
# pregunta de operaciones
PEDIR_CALCULO = ("cuanto es", "cuanto son", "calcula", "resuelve",
                 "resultado de", "cuanto da")
PATRON_OPERACION = r"\d+(?:\.\d+)?(?:\s*[-+*/]\s*\d+(?:\.\d+)?)+"


# quita mayusculas y asentos
def normalizar(texto):
    texto = unicodedata.normalize("NFD", texto.lower())
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    texto = re.sub(r"[^a-z0-9\s]", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


# ve si la palabras es parecida
def similar(token, palabra):
    if token == palabra:
        return True
    if len(token) < 4 or len(palabra) < 4 or token[0] != palabra[0]:
        return False  # muy cortas o con distinta inicial: no se comparan
    umbral = 0.75 if len(palabra) <= 5 else 0.8
    return SequenceMatcher(None, token, palabra).ratio() >= umbral


# busca la pabra que respeta los limites
def hay_frase(frase, texto_norm):
    return f" {frase} " in f" {texto_norm} "


# busca si hablas de un estado
def detectar_estado(texto_norm):
    """Devuelve el estado mencionado (o None). Prueba los largos antes."""
    for alias, estado in ALIAS_ESTADOS.items():
        if hay_frase(alias, texto_norm):
            return estado
    for estado in ESTADOS:
        if hay_frase(normalizar(estado), texto_norm):
            return estado
    return None


# busca si ablas de una carrera
def detectar_carrera(tokens):
    """Devuelve la clave de la carrera mencionada (o None)."""
    for token in tokens:
        if token in ALIAS_CARRERAS:       # oalabra exacto
            return ALIAS_CARRERAS[token]
        for clave in CARRERAS:            # nombre con posibles errores
            if similar(token, clave):
                return clave
    return None


# ve la hora y responde conforme a ello
def saludo_horario():
    hora = datetime.now().hour
    if hora < 12:
        return "Buenos días"
    return "Buenas tardes" if hora < 19 else "Buenas noches"


# PREGUNTAS SENCILLAS

# solo numeros
def _evaluar(nodo):
    if isinstance(nodo, ast.Expression):
        return _evaluar(nodo.body)
    if isinstance(nodo, ast.Constant) and isinstance(nodo.value,
                                                     (int, float)):
        return nodo.value
    if isinstance(nodo, ast.UnaryOp) and isinstance(nodo.op, ast.USub):
        return -_evaluar(nodo.operand)
    if isinstance(nodo, ast.BinOp) and type(nodo.op) in OPERACIONES:
        funcion = OPERACIONES[type(nodo.op)]
        return funcion(_evaluar(nodo.left), _evaluar(nodo.right))
    raise ValueError("operación no permitida")


# resuelve operaciones basicas
def calcular(mensaje):
    texto = f" {mensaje.lower()} "
    for palabra, simbolo in PALABRAS_OPERADOR:
        texto = texto.replace(palabra, simbolo)
    texto = texto.replace("÷", "/")
    texto = re.sub(r"(?<=\d)\s*[x×]\s*(?=\d)", "*", texto)
    texto = re.sub(r"(?<=\d),(?=\d)", ".", texto)

    coincidencia = re.search(PATRON_OPERACION, texto)
    if not coincidencia:
        return None
    solo_operacion = re.fullmatch(PATRON_OPERACION, texto.strip())
    pide_calculo = any(p in normalizar(mensaje) for p in PEDIR_CALCULO)
    if not (solo_operacion or pide_calculo):
        return None

    expresion = re.sub(r"\b0+(\d)", r"\1", coincidencia.group(0))
    try:
        resultado = _evaluar(ast.parse(expresion, mode="eval"))
    except ZeroDivisionError:
        return "No se puede dividir entre cero."
    except (ValueError, SyntaxError):
        return None
    if abs(resultado) > 1e12:
        return "Ese número es demasiado grande para mí."
    if isinstance(resultado, float):
        resultado = int(resultado) if resultado.is_integer() \
            else round(resultado, 4)
    bonita = re.sub(r"\s*([-+*/])\s*", r" \1 ", expresion)
    bonita = bonita.replace("*", "×").replace("/", "÷")
    return f"{bonita} = {resultado}"

# BUSCADOR
# revisa que un enlace sea de internet (http/https) y no algo raro


def url_web(url):
    return isinstance(url, str) and url.startswith(("http://", "https://"))


# dice que librerias de busqueda estan instaladas (la pagina lo consulta)
def estado_busqueda():
    return {"wikipedia": wikipedia is not None,
            "web": DDGS is not None,
            "paginas": requests is not None and BeautifulSoup is not None}


@dataclass
class Respuesta:
    texto: str
    enlaces: list = field(default_factory=list)       # enlaces (titulo, url)
    sugerencias: list = field(default_factory=list)   # preguntas rapidas
    fuente: str = ""   # de dónde salió la respuesta (local / internet)
    detalle: str = ""  # texto extra que se ve al tocar "Leer más"

    # convierte la respuesta en diccionario para mandarla a la pagina (JSON)
    def a_diccionario(self):
        return {
            "texto": self.texto,
            "detalle": self.detalle,
            # solo enlaces http/https: nunca "javascript:" ni cosas raras
            "enlaces": [[t, u] for t, u in self.enlaces if url_web(u)],
            "sugerencias": list(self.sugerencias),
            "fuente": self.fuente,
        }


# respuesta local
def local(texto, enlaces=None, sugerencias=None):
    return Respuesta(texto, enlaces or [], sugerencias or [],
                     fuente=FUENTE_LOCAL)


# ---------- herramientas para investigar ----------
# separa un texto en frases (usa . ! ? como cortes)
def separar_frases(texto):
    texto = re.sub(r"\s+", " ", texto or "").strip()
    frases = re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿¡0-9])", texto)
    return [f.strip() for f in frases if f.strip()]


# junta frases hasta llegar al limite de letras
def partir_frases(frases, limite):
    """Devuelve (las_que_caben, las_que_sobran)."""
    corto = ""
    for i, frase in enumerate(frases):
        if corto and len(corto) + len(frase) + 1 > limite:
            return corto, frases[i:]
        corto = f"{corto} {frase}".strip()
    return corto, []


# saca las palabras importantes de lo que se pregunto
def palabras_clave(texto):
    return [t for t in normalizar(texto).split()
            if t not in PALABRAS_VACIAS and len(t) > 2]


# cuenta cuantas palabras importantes aparecen en una frase
def puntuar_frase(frase, claves):
    if not claves:
        return 1
    palabras = normalizar(frase).split()
    # compara las primeras 5 letras para aceptar plurales (planteles/plantel)
    return sum(1 for c in claves
               if any(p.startswith(c[:5]) for p in palabras))


# se queda con las frases que mas hablan del tema (en su orden original)
def mejores_frases(parrafos, claves, cantidad):
    candidatas, vistas = [], set()
    for parrafo in parrafos:
        for frase in separar_frases(parrafo):
            huella = normalizar(frase)[:60]
            if 40 <= len(frase) <= 350 and huella not in vistas:
                vistas.add(huella)
                candidatas.append((puntuar_frase(frase, claves),
                                   len(candidatas), frase))
    buenas = [c for c in candidatas if c[0] > 0]
    buenas = sorted(buenas, key=lambda c: (-c[0], c[1]))[:cantidad]
    return [c[2] for c in sorted(buenas, key=lambda c: c[1])]


# seguridad: acepta solo paginas publicas
# (nunca la red de la casa o del servidor)
def url_publica(url):
    try:
        partes = urlparse(url)
        if partes.scheme not in ("http", "https") or not partes.hostname:
            return False
        for datos in socket.getaddrinfo(partes.hostname, partes.port or 443,
                                        proto=socket.IPPROTO_TCP):
            if not ipaddress.ip_address(datos[4][0]).is_global:
                return False
        return True
    except (OSError, ValueError):
        return False


# clase que busca informacion en internet (wikipedia, duckduckgo y paginas)
class Buscador:
    def __init__(self):
        self.cache = {}  # consulta -> (momento, respuesta ya armada)

    # busca un resumen en wikipedia (elige el titulo que mas se parece)
    def buscar_wikipedia(self, consulta):
        """Devuelve (resultado, opciones, error). resultado=None si no hay.
        opciones = significados posibles cuando el tema es ambiguo."""
        if wikipedia is None:  # si la libreria no esta instalada ni lo intenta
            return None, [], "La librería wikipedia no está instalada."
        claves, opciones = palabras_clave(consulta), []
        try:
            titulos = wikipedia.search(consulta, results=5)

            # el titulo parecido a lo pedido gana, pero el orden de wikipedia
            # tambien cuenta (se le resta un poco por cada lugar que baja)
            def valor(par):
                posicion, titulo = par
                parecido = SequenceMatcher(None, normalizar(titulo),
                                           normalizar(consulta)).ratio()
                return parecido - 0.08 * posicion
            ordenados = [t for _, t in sorted(enumerate(titulos), key=valor,
                                              reverse=True)]
            for titulo in ordenados[:3]:
                try:
                    pagina = wikipedia.page(titulo, auto_suggest=False)
                except wikipedia.exceptions.DisambiguationError as error:
                    # recuerda opciones
                    opciones = opciones or error.options[:4]
                    continue
                except wikipedia.exceptions.PageError:
                    continue  # página inexistente: siguiente
                resumen = pagina.summary.strip()
                # descarta resultados que no tienen nada que ver con lo pedido
                texto_norm = normalizar(pagina.title + " " + resumen[:600])
                if claves and not any(c[:5] in texto_norm for c in claves):
                    continue
                # lo principal en 600 letras; lo demas va a "Leer más"
                corto, resto = partir_frases(separar_frases(resumen), 600)
                return {"titulo": pagina.title, "resumen": corto,
                        "extra": " ".join(resto)[:1500],
                        "url": pagina.url}, opciones, None
            return None, opciones, None  # no encontro nada, ni hubo error
        except Exception as error:
            return None, opciones, str(error)  # guarda el error para avisar

    # busca resultados actuales en duckduckgo
    def buscar_web(self, consulta):
        """Devuelve (lista_de_resultados, error)."""
        if DDGS is None:  # si la libreria no esta instalada ni lo intenta
            return [], "La librería ddgs no está instalada."
        try:
            with DDGS(timeout=10) as ddgs:
                # trae hasta 8 resultados en español de mexico
                resultados = list(ddgs.text(consulta, region="mx-es",
                                            safesearch="moderate",
                                            max_results=8))
            # quita los que no traen enlace y los repetidos del mismo sitio
            sitios, limpios = set(), []
            for r in resultados:
                url = r.get("href", "")
                sitio = urlparse(url).hostname or ""
                if url_web(url) and sitio not in sitios:
                    sitios.add(sitio)
                    limpios.append(r)
            return limpios[:4], None  # nos quedamos con los 4 mejores
        except Exception as error:
            return [], str(error)  # sin internet o bloqueo: devuelve el error

    # entra a una pagina y saca sus parrafos de texto
    def leer_pagina(self, url):
        """Devuelve (sitio, [parrafos]). Lista vacia si no se pudo leer."""
        sitio = (urlparse(url).hostname or "").removeprefix("www.")
        if requests is None or BeautifulSoup is None:
            return sitio, []
        try:
            actual = url
            # sigue maximo 3 redirecciones, revisando cada una
            for _ in range(4):
                if not url_publica(actual):
                    return sitio, []
                r = requests.get(actual, headers={"User-Agent": AGENTE_WEB},
                                 timeout=(3, 6), stream=True,
                                 allow_redirects=False)
                if r.is_redirect:
                    actual = urljoin(actual, r.headers.get("Location", ""))
                    r.close()
                    continue
                break
            else:
                return sitio, []  # demasiadas redirecciones
            tipo = r.headers.get("Content-Type", "").lower()
            if r.status_code != 200 or "html" not in tipo:
                r.close()
                return sitio, []
            trozos, total = [], 0
            for trozo in r.iter_content(65536):  # descarga por partes
                trozos.append(trozo)
                total += len(trozo)
                if total >= MAX_BYTES_PAGINA:
                    break  # ya es suficiente, no baja mas
            r.close()
            sopa = BeautifulSoup(b"".join(trozos), "html.parser")
            # quita menus, anuncios y codigo que no son parte del articulo
            for etiqueta in sopa(["script", "style", "nav", "footer", "header",
                                  "aside", "form", "noscript", "iframe"]):
                etiqueta.decompose()
            parrafos = [" ".join(p.get_text(" ", strip=True).split())
                        for p in sopa.find_all("p")]
            return sitio, [p for p in parrafos if len(p) >= 60][:80]
        except Exception:
            # cualquier falla: simplemente no se usa la pagina
            return sitio, []

    # lee varias paginas al mismo tiempo y devuelve lo mas
    # importante de cada una
    def leer_paginas(self, pool, resultados, claves):
        futuros = {pool.submit(self.leer_pagina, r["href"]): r
                   for r in resultados}
        leidas = []
        try:
            for futuro in as_completed(futuros, timeout=ESPERA_PAGINAS):
                sitio, parrafos = futuro.result()
                frases = mejores_frases(parrafos, claves, 4)
                if frases:
                    leidas.append((futuros[futuro]["href"], sitio, frases))
        except TiempoAgotado:
            pass  # las que tardaron de mas se ignoran
        orden = {r["href"]: i for i, r in enumerate(resultados)}
        leidas.sort(key=lambda x: orden[x[0]])  # respeta el orden del buscador
        return leidas

    # junta wikipedia, duckduckgo y
    # el contenido de las paginas en una respuesta
    def buscar(self, consulta, usar_wikipedia=True):
        """Investiga en varios lugares a la vez y arma la respuesta."""
        # si hace poco se busco lo mismo, responde al instante
        clave_cache = (normalizar(consulta), usar_wikipedia)
        guardada = self.cache.get(clave_cache)
        if guardada and time.time() - guardada[0] < TIEMPO_CACHE:
            r = guardada[1]
            return replace(r, enlaces=list(r.enlaces),
                           sugerencias=list(r.sugerencias))

        claves = palabras_clave(consulta)
        pool = ThreadPoolExecutor(max_workers=6)
        try:
            # lanza las dos busquedas al mismo tiempo para tardar menos
            tarea_wiki = (pool.submit(self.buscar_wikipedia, consulta)
                          if usar_wikipedia else None)
            tarea_web = pool.submit(self.buscar_web, consulta)
            wiki, opciones, error_wiki = (tarea_wiki.result() if tarea_wiki
                                          else (None, [], None))
            web, error_web = tarea_web.result()
            # entra a las primeras paginas para sacar lo que si responde
            paginas = (self.leer_paginas(pool, web[:MAX_PAGINAS], claves)
                       if web else [])
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

        # partes = texto principal, detalles =
        # "Leer más", fuentes = de donde salio
        partes, detalles, enlaces, fuentes, vistos = [], [], [], [], set()

        def agregar_enlace(titulo, url):
            if url and url not in vistos:  # no repite enlaces
                vistos.add(url)
                enlaces.append((titulo, url))

        if wiki:  # si wikipedia encontro algo lo agrega primero
            partes.append(f"Según Wikipedia ({wiki['titulo']}):\n"
                          f"{wiki['resumen']}")
            if wiki["extra"]:
                detalles.append(f"Más sobre «{wiki['titulo']}» en "
                                f"Wikipedia:\n{wiki['extra']}")
            agregar_enlace(f"Wikipedia: {wiki['titulo']}", wiki["url"])
            fuentes.append("Wikipedia")
        if web:  # si la web encontro algo
            fuentes.append("DuckDuckGo")
            for r in web:
                agregar_enlace((r.get("title") or "Sin título")[:60],
                               r.get("href", ""))
            if paginas:
                # lo leido dentro de las paginas es mejor que el resumen corto
                for i, (_, sitio, frases) in enumerate(paginas):
                    bloque = "\n".join(f"• {f}" for f in frases)
                    if i == 0 and not wiki:
                        partes.append(f"Esto encontré en la web ({sitio}):\n"
                                      f"{bloque}")
                    else:
                        detalles.append(f"También en {sitio}:\n{bloque}")
            else:
                # no se pudo leer ninguna pagina:
                # usa los resumenes de DuckDuckGo
                lineas = ["Resultados actuales de la web (DuckDuckGo):"]
                for r in web:
                    cuerpo = (r.get("body") or "")[:160].strip()
                    lineas.append(f"• {r.get('title', 'Sin título')}\n"
                                  f"  {cuerpo}...")
                (detalles if wiki else partes).append("\n".join(lineas))

        # si hubo resultados los junta y los manda con la fuente
        if partes:
            sugerencias = ["Carreras", "Planteles", "Trámites", "Ayuda"]
            if opciones:  # el tema era ambiguo: ofrece los otros significados
                sugerencias = [f"Busca {o}" for o in opciones[:3]] + ["Ayuda"]
            respuesta = Respuesta("\n\n".join(partes), enlaces, sugerencias,
                                  fuente=" y ".join(fuentes),
                                  detalle="\n\n".join(detalles))
            if len(self.cache) > 100:  # la memoria no crece sin limite
                self.cache.clear()
            self.cache[clave_cache] = (time.time(), respuesta)
            return replace(respuesta, enlaces=list(enlaces),
                           sugerencias=list(sugerencias))
        # no hay resultados: revisa por que para avisar bien al usuario
        if opciones:  # wikipedia dijo que el tema puede ser varias cosas
            return Respuesta(f"«{consulta}» puede referirse a varias cosas. "
                             "¿A cuál te refieres?",
                             sugerencias=[f"Busca {o}" for o in opciones[:4]])
        if wikipedia is None and DDGS is None:  # faltan las dos librerias
            return Respuesta("Faltan las librerías de búsqueda. Instálalas "
                             "con: pip install wikipedia ddgs",
                             sugerencias=MENU)
        if error_web and (error_wiki or not usar_wikipedia):  # sin internet
            return Respuesta("No pude conectarme a internet para buscar. "
                             "Revisa tu conexión e inténtalo de nuevo.",
                             sugerencias=MENU)
        # hubo internet pero nada que mostrar
        return Respuesta(f"No encontré resultados para «{consulta}». "
                         "Prueba con otras palabras o un tema más "
                         "específico.", sugerencias=MENU)


# =====================================================================
# 5. CEREBRO (intenciones + contexto + decisión)
# =====================================================================
# clase que entiende que quiere el usuario y decide que responder
class Cerebro:
    def __init__(self, buscador):
        self.buscador = buscador  # el buscador que usa cuando va a internet
        self.preguntas = []       # lista de todo lo que ha preguntado
        # Memoria de la conversación
        self.contexto = {
            "nombre": None,              # nombre del usuario
            "pendiente_busqueda": None,  # búsqueda que se confirma con "sí"
            "esperando_estado": False,   # el bot acaba de preguntar estado
            "carrera_en_plantel": None,  # carrera que se busca por estado
            "estado": None,
            "carrera": None,
            "ultimo_tema": None,
            "creado_por":  None,
        }
        # une cada intencion con la funcion que le responde
        self.manejadores = {
            "saludo": self.r_saludo, "despedida": self.r_despedida,
            "gracias": self.r_gracias, "identidad": self.r_identidad,
            "que_es_conalep": self.r_que_es, "carreras": self.r_carreras,
            "planteles": self.r_planteles, "tramites": self.r_tramites,
            "servicios": self.r_servicios, "duracion": self.r_duracion,
            "costo": self.r_costo, "hora": self.r_hora,
            "historial": self.r_historial, "ayuda": self.r_ayuda,
            "seguimiento": self.r_seguimiento, "creado_por": self.r_creado_por
        }

    # ---------- comprensión ----------
    # le pone puntos a cada intencion y se queda con la que gane
    def detectar_intencion(self, texto_norm, tokens):
        """Puntúa cada intención y devuelve la mejor (o None)."""
        mejor, mejor_puntos = None, 0
        for nombre, datos in INTENCIONES.items():
            # cada frase completa que aparezca vale 2 puntos
            puntos = sum(2 for f in datos.get("frases", [])
                         if hay_frase(f, texto_norm))
            # palabras normales valen 1 punto y las "fuertes" valen 3
            for peso, clave in ((1, "palabras"), (3, "fuertes")):
                for token in tokens:
                    if any(similar(token, p) for p in datos.get(clave, [])):
                        puntos += peso
            if puntos > mejor_puntos:  # ">" => en empate gana la primera
                mejor, mejor_puntos = nombre, puntos
        return mejor

    # saca de que tema quiere buscar el usuario
    def extraer_tema(self, mensaje):
        """Quita palabras vacías y verbos de búsqueda; queda el tema."""
        verbos = INTENCIONES["busqueda"]["fuertes"]
        tema = []
        for original in re.findall(r"[\wáéíóúüñ]+", mensaje.lower()):
            norm = normalizar(original)
            es_verbo = any(similar(norm, v) for v in verbos)
            if norm in PALABRAS_VACIAS or es_verbo:
                continue  # si no aporta nada la salta
            tema.append(original)  # guarda la palabra con su acento original
        return " ".join(tema)

    # agrega el nombre del usuario para que se sienta personal
    def nombre_usuario(self):
        """', Ana' si el usuario dijo su nombre; si no, cadena vacía."""
        nombre = self.contexto["nombre"]
        return f", {nombre}" if nombre else ""

    # ---------- decisión principal ----------
    # primer mensaje que se ve al abrir la ventana
    def bienvenida(self):
        return Respuesta(
            f"{saludo_horario()}, soy Coni, asistente virtual del Colegio "
            "Nacional de Educación Profesional Técnica (CONALEP). "
            "Puedo orientarte sobre carreras, planteles, trámites y "
            "servicios, o buscar cualquier tema en internet (por ejemplo: "
            "busca fotosíntesis). También puedes mandarme audios o fotos.",
            sugerencias=MENU)

    # funcion principal: recibe el mensaje y decide que contestar
    def responder(self, mensaje):
        mensaje = mensaje.strip()[:MAX_MENSAJE]  # corta mensajes muy largos
        self.preguntas.append(mensaje)           # lo guarda en las preguntas
        self.preguntas = self.preguntas[-50:]    # solo recuerda las ultimas 50
        norm = normalizar(mensaje)               # sin acentos ni mayusculas
        tokens = norm.split()                    # lo separa en palabras
        ctx = self.contexto

        # La memoria de "turno anterior" se lee y se reinicia
        esperaba_estado = ctx["esperando_estado"]
        pendiente = ctx["pendiente_busqueda"]
        carrera_previa = ctx["carrera_en_plantel"]
        ctx["esperando_estado"] = False
        ctx["pendiente_busqueda"] = None
        ctx["carrera_en_plantel"] = None

        # 0) Preguntas sencillas: se contestan sin buscar nada
        sencilla = self.responder_sencilla(mensaje, norm)
        if sencilla:
            return sencilla

        # revisa que intencion, estado y carrera menciona el mensaje
        intencion = self.detectar_intencion(norm, tokens)
        estado = detectar_estado(norm)
        carrera = detectar_carrera(tokens)
        pregunta_plantel = any(similar(t, "plantel") for t in tokens)

        # 1) Búsqueda explícita en internet
        if intencion == "busqueda":
            tema = self.extraer_tema(mensaje)
            if tema:
                return self.buscar_tema(tema)
            # dijo "busca" pero no dijo que, se lo pregunta
            return Respuesta("¿Qué tema quieres que busque? "
                             "Por ejemplo: busca fotosíntesis.",
                             sugerencias=MENU)
        # 2) El usuario confirma algo que le ofrecí
        if intencion == "seguimiento" and pendiente:
            return self.buscar_tema(pendiente)
        # 3) Carrera + plantel o estado: "¿hay automotriz en un plantel?"
        if carrera and (pregunta_plantel or estado):
            return self.buscar_carrera_en_plantel(carrera, estado)
        # 4) Estado o ciudad (contexto de planteles)
        if estado and (esperaba_estado or intencion in (None, "planteles")):
            ctx["estado"] = estado  # recuerda el estado para despues
            if carrera_previa:
                return self.buscar_carrera_en_plantel(carrera_previa, estado)
            return self.buscar_tema(
                f"plantel CONALEP {estado}",
                f"Busco planteles de CONALEP en {estado}:", solo_web=True)
        # si le pregunto el estado y escribe una ciudad que no esta en la lista
        if esperaba_estado and intencion is None and len(tokens) <= 4:
            return self.buscar_tema(
                f"plantel CONALEP {mensaje}",
                f"Busco planteles de CONALEP cerca de «{mensaje}»:",
                solo_web=True)
        # 5) Carrera concreta
        if carrera and intencion in (None, "carreras"):
            return self.r_carrera(carrera)
        # 6) Respuestas programadas
        if intencion in self.manejadores:
            return self.manejadores[intencion]()
        # 7) No es tema de CONALEP: se intenta con internet
        tema = self.extraer_tema(mensaje)
        if len(tema) >= 3:
            return self.buscar_tema(tema)
        # no entendio nada y no hay tema que buscar
        return Respuesta("No entendí muy bien. Puedes preguntarme por "
                         "carreras, planteles, trámites o escribir: busca "
                         "fotosíntesis.", sugerencias=MENU)

    # contesta cuando el usuario manda una foto (con o sin texto escrito)
    def responder_imagen(self, texto_detectado="", pie="", ocr_activo=True):
        """texto_detectado = lo que se leyo dentro de la foto (si se pudo)."""
        pie = pie.strip()
        if pie:  # si escribio algo junto a la foto, se contesta eso
            respuesta = self.responder(pie)
            if texto_detectado:  # y lo leido en la foto queda en "Leer más"
                extra = f"Texto que detecté en tu foto:\n«{texto_detectado
                                                           [:600]}»"
                respuesta.detalle = f"{extra}\n\n{respuesta.detalle}".strip()
            return respuesta
        if texto_detectado:  # solo foto, pero tenia texto: ofrece buscarlo
            corto = texto_detectado[:MAX_MENSAJE]
            self.contexto["pendiente_busqueda"] = corto  # por si dice "sí"
            return Respuesta(
                f"Recibí tu foto y esto pude leer en ella:\n«{corto}»\n\n"
                "¿Quieres que lo busque en internet?",
                sugerencias=["Sí, más información", "Ayuda"])
        if not ocr_activo:  # el servidor no tiene el lector de texto instalado
            return Respuesta(
                "¡Recibí tu foto! Todavía no puedo interpretar imágenes. "
                "Si me escribes tu duda junto con la foto,"
                " te ayudo con gusto.",
                sugerencias=MENU)
        return Respuesta(
            "Recibí tu foto, pero no encontré texto que pueda leer en ella "
            "(aún no reconozco dibujos ni personas). Escríbeme tu duda "
            "junto con la foto y te ayudo.", sugerencias=MENU)

    # contesta nombre, operaciones y charla breve sin buscar en internet
    def responder_sencilla(self, mensaje, norm):
        """Nombre del usuario, operaciones y charla breve."""
        ctx = self.contexto
        # primero revisa si pregunta su nombre, si no "como me llamo yo"
        # se confundiria con "me llamo yo" y guardaria "Yo" como nombre
        if hay_frase("como me llamo", norm) or \
                hay_frase("cual es mi nombre", norm):
            if ctx["nombre"]:
                return Respuesta(f"Te llamas {ctx['nombre']}.")
            return Respuesta("Aún no me lo dices. Puedes escribir: "
                             "me llamo Ana.")
        # guarda el nombre si dice "me llamo ..." o "mi nombre es ..."
        nombre = PATRON_NOMBRE.search(mensaje)
        if nombre:
            ctx["nombre"] = nombre.group(1).capitalize()
            return Respuesta(f"¡Mucho gusto, {ctx['nombre']}! ¿Qué te "
                             "gustaría saber de CONALEP?", sugerencias=MENU)
        # intenta resolver una operacion
        resultado = calcular(mensaje)
        if resultado:
            return Respuesta(resultado, sugerencias=MENU)
        # si solo escribio numeros y simbolos pero no pudo resolverlo
        if re.fullmatch(r"[\d\s.,+\-*/x×÷()]+", mensaje) and norm:
            return Respuesta("Solo sé sumar, restar, multiplicar y dividir. "
                             "Por ejemplo: cuánto es 12 x 5.",
                             sugerencias=MENU)
        # busca si es una charla breve (como estas, chiste, etc.)
        for formas, respuestas in RESPUESTAS_SIMPLES:
            if any(hay_frase(f, norm) for f in formas):
                return Respuesta(random.choice(respuestas),  # una al azar
                                 sugerencias=MENU)
        return None  # no era sencilla: sigue con el resto del cerebro

    # busca el tema en internet y lo guarda como ultimo tema
    def buscar_tema(self, tema, encabezado=None, solo_web=False):
        """Busca en internet. solo_web=True omite Wikipedia (planteles)."""
        self.contexto["ultimo_tema"] = tema
        respuesta = self.buscador.buscar(tema, usar_wikipedia=not solo_web)
        if encabezado:  # pone un titulo antes de los resultados
            respuesta.texto = f"{encabezado}\n\n{respuesta.texto}"
        return respuesta

    # busca en que planteles hay una carrera y pide el estado si falta
    def buscar_carrera_en_plantel(self, clave, estado=None):
        """'¿En qué plantel hay X?': busca y pide el estado si falta."""
        ctx = self.contexto
        nombre = CARRERAS[clave][0]  # nombre completo de la carrera
        ctx["carrera"] = nombre
        lugar = f" en {estado}" if estado else ""
        consulta = f"CONALEP plantel carrera {nombre}"
        if estado:
            consulta += f" {estado}"  # afina la busqueda con el estado
        respuesta = self.buscar_tema(
            consulta,
            f"Busco en qué planteles de CONALEP se imparte {nombre}"
            f"{lugar}:", solo_web=True)
        if estado:
            ctx["estado"] = estado
        else:
            # no dijo estado: lo recuerda para pedirselo y seguir despues
            ctx["esperando_estado"] = True
            ctx["carrera_en_plantel"] = clave
            respuesta.texto += ("\n\nLa oferta cambia según el plantel. "
                                "Dime tu estado o ciudad y afino la "
                                "búsqueda.")
            respuesta.sugerencias = ["Puebla", "Jalisco", "Ciudad de México",
                                     "Nuevo León"]
        return respuesta

    # ---------- respuestas programadas ----------
    # saluda segun la hora y el nombre
    def r_saludo(self):
        return Respuesta(
            f"{saludo_horario()}{self.nombre_usuario()}, ¡qué gusto "
            "saludarte! Soy Coni de CONALEP. ¿Quieres saber de carreras, "
            "planteles, trámites o que busque un tema en internet?",
            sugerencias=MENU)

    def r_creado_por(self):
        return Respuesta(
            "Fui creada con el propósito de brindar apoyo y orientación a "
            "los alumnos del CONALEP, facilitando la realización de trámites "
            "escolares y proporcionando información útil sobre los procesos "
            "administrativos de la institución. Mi objetivo es resolver "
            "dudas, ofrecer asistencia y ayudar a los estudiantes a realizar "
            "sus trámites de manera sencilla, rápida y eficiente.\n\n"
            "Fui desarrollada por el equipo conformado por:\n\n"
            "Santiago Galindo Villanueva\n"
            "Edgar Aparicio Hernandez\n"
            "Francisco Obed Reyes Candia\n"
            "Diego Jimenez Lopez\n"
            "Karen Maite Guzman Rosas\n\n"
            "CONALEP\n"
            "En la materia de Dominio de paradigma de programación\n"
            "supervisado por la maestra\n"
            "Emma Garanza Gutieres",
            sugerencias=MENU)

    # se despide
    def r_despedida(self):
        return Respuesta(
            f"¡Hasta pronto{self.nombre_usuario()}! Aquí estaré cuando "
            "quieras saber más de CONALEP.")

    # responde a los agradecimientos
    def r_gracias(self):
        return Respuesta(
            f"¡Con gusto{self.nombre_usuario()}! ¿Hay algo más en lo que "
            "pueda ayudarte?", sugerencias=MENU)

    # dice quien es Coni
    def r_identidad(self):
        return Respuesta(
            "Soy Coni, la asistente virtual de CONALEP. Respondo sobre "
            "carreras, planteles, trámites y servicios, y puedo buscar "
            "temas en Wikipedia y en la web.",
            sugerencias=["Ayuda"] + MENU[:3])

    # explica que es CONALEP
    def r_que_es(self):
        return local(
            "CONALEP es el Colegio Nacional de Educación Profesional "
            "Técnica, creado en 1978. Forma profesionales técnicos "
            "bachiller con carreras prácticas para incorporarse al "
            "trabajo o continuar estudiando.",
            [ENLACE_OFICIAL],
            ["Carreras", "Planteles", "Trámites"])

    # muestra la lista de todas las carreras
    def r_carreras(self):
        lista = "\n".join(f"• {nombre}" for nombre, _ in CARRERAS.values())
        return local(
            f"Algunas carreras técnicas de CONALEP:\n{lista}\n\n"
            "La oferta puede variar según el plantel. Toca una carrera "
            "para ver su descripción.",
            sugerencias=["Informática", "Enfermería", "Autotrónica",
                         "Planteles"])

    # describe una sola carrera y ofrece buscar mas detalle
    def r_carrera(self, clave):
        nombre, descripcion = CARRERAS[clave]
        self.contexto["carrera"] = nombre
        # deja pendiente la busqueda por si el usuario dice "si"
        self.contexto["pendiente_busqueda"] = f"carrera {nombre} CONALEP"
        return local(
            f"{nombre}: {descripcion}\n\n"
            "¿Quieres que busque más detalle en internet?",
            sugerencias=["Sí, más información", "Planteles", "Trámites",
                         "Carreras"])

    # habla de planteles y pide el estado (o usa el que ya dijo)
    def r_planteles(self):
        ctx = self.contexto
        if ctx["estado"]:  # si ya habia dicho un estado lo ofrece de nuevo
            ctx["pendiente_busqueda"] = f"plantel CONALEP {ctx['estado']}"
            return local(
                f"Antes mencionaste {ctx['estado']}. ¿Busco los planteles "
                "de ahí o prefieres decirme otro estado o ciudad?",
                [ENLACE_OFICIAL],
                ["Sí, más información", "Puebla", "Jalisco", "Carreras"])
        ctx["esperando_estado"] = True  # el siguiente mensaje sera el estado
        return local(
            "CONALEP tiene planteles en todo el país. Dime tu estado o "
            "ciudad (por ejemplo: Puebla) y busco los planteles para ti.",
            [ENLACE_OFICIAL],
            ["Puebla", "Jalisco", "Ciudad de México", "Nuevo León"])

    # explica los pasos para inscribirse
    def r_tramites(self):
        return local(
            "Pasos generales para ingresar (pueden variar por plantel y "
            "ciclo escolar):\n"
            "1. Consulta la convocatoria de ingreso de tu plantel.\n"
            "2. Reúne documentos comunes: acta de nacimiento, CURP, "
            "certificado o constancia de secundaria, fotografías y "
            "comprobante de domicilio.\n"
            "3. Realiza el registro y los pagos que indique el plantel.\n"
            "4. Para continuar, cada semestre se hace la reinscripción.\n\n"
            "Confirma fechas y requisitos con tu plantel.",
            [ENLACE_OFICIAL],
            ["Planteles", "Carreras", "Servicios"])

    # lista los servicios y apoyos de los planteles
    def r_servicios(self):
        return local(
            "Servicios y apoyos que suelen ofrecer los planteles:\n"
            "• Servicio social y prácticas profesionales\n"
            "• Becas (según convocatoria vigente)\n"
            "• Orientación educativa y biblioteca\n"
            "• Certificación de competencias y titulación\n"
            "• Vinculación con empresas\n\n"
            "La disponibilidad depende de cada plantel.",
            sugerencias=["Trámites", "Carreras", "Planteles"])

    # dice cuanto dura la carrera
    def r_duracion(self):
        return local(
            "Las carreras de profesional técnico bachiller suelen cursarse "
            "en 6 semestres (3 años). Al terminar se obtiene el título de "
            "profesional técnico bachiller y el certificado de "
            "bachillerato. Confirma el plan de estudios con tu plantel.",
            [ENLACE_OFICIAL], ["Carreras", "Trámites", "Servicios"])

    # explica por que no hay un costo exacto
    def r_costo(self):
        return local(
            "Las cuotas de inscripción y otros pagos varían según el "
            "plantel y el ciclo escolar, por eso no puedo darte un monto "
            "exacto. Consulta la convocatoria de tu plantel o pregunta "
            "directamente en la escuela.",
            [ENLACE_OFICIAL], ["Trámites", "Servicios", "Planteles"])

    # dice la fecha y la hora de hoy
    def r_hora(self):
        ahora = datetime.now()
        dia = DIAS[ahora.weekday()]   # weekday() da 0 para lunes
        mes = MESES[ahora.month - 1]  # month empieza en 1, la lista en 0
        return Respuesta(
            f"Hoy es {dia} {ahora.day} de {mes} de {ahora.year} y son "
            f"las {ahora.strftime('%H:%M')}.")

    # muestra las ultimas preguntas que hizo el usuario
    def r_historial(self):
        previas = self.preguntas[:-1][-5:]  # sin la actual, solo las ultimas 5
        if not previas:
            return Respuesta("Aún no me has hecho otras preguntas. "
                             "¡Empecemos!", sugerencias=MENU)
        lista = "\n".join(f"• {p}" for p in previas)
        return Respuesta(f"Tus últimas preguntas fueron:\n{lista}\n\n"
                         "También puedes abrir el botón «Historial» de "
                         "arriba.")

    # explica todo lo que puede hacer Coni
    def r_ayuda(self):
        return Respuesta(
            "Puedo ayudarte con:\n"
            "• Carreras: «¿qué carreras hay?» o «Informática»\n"
            "• Planteles: «¿hay automotriz en algún plantel?»\n"
            "• Trámites: «¿cómo me inscribo?»\n"
            "• Servicios, duración y costos de CONALEP\n"
            "• Internet: «busca fotosíntesis», «¿qué es un átomo?»\n"
            "• Preguntas sencillas: «cuánto es 12 x 5», «cuéntame un "
            "chiste», la hora o tu historial.\n"
            "• Voz y fotos: toca el micrófono para mandarme un audio o la "
            "cámara para enviarme una foto.",
            sugerencias=MENU)

    # cuando dice "dime mas" ofrece aspectos del ultimo tema que se busco
    def r_seguimiento(self):
        tema = self.contexto["ultimo_tema"]
        if tema:
            return Respuesta(
                f"Sobre «{tema}» puedo profundizar. Elige un aspecto o "
                "escribe qué quieres saber:",
                sugerencias=[f"Busca {tema} historia",
                             f"Busca {tema} características",
                             f"Busca {tema} ejemplos"])
        # no hay tema anterior, le pregunta de que quiere saber mas
        return Respuesta("¿Sobre qué tema quieres que te dé más "
                         "información?", sugerencias=MENU)


# =====================================================================
# 6. GESTOR (un cerebro por conversación, para la versión web)
# =====================================================================
# antes habia un solo Cerebro para todos: si dos personas escribian a la vez
# se mezclaban sus nombres y sus temas. Ahora cada conversacion tiene el suyo.
class GestorCerebros:
    def __init__(self, buscador, maximo=500, vida=6 * 3600):
        self.buscador = buscador  # un solo buscador compartido (y su cache)
        self.maximo = maximo      # cuantas conversaciones guarda en memoria
        self.vida = vida          # segundos sin usarse antes de olvidarlas
        # id de conversacion -> [cerebro, ultimo_uso, candado propio]
        self.entradas = {}
        self.candado = threading.Lock()

    # primer mensaje de una conversacion nueva
    def bienvenida(self):
        return Cerebro(self.buscador).bienvenida()

    # busca (o crea) el cerebro de una conversacion
    def _entrada(self, conversacion_id, previas):
        with self.candado:
            ahora = time.time()
            # olvida las conversaciones que llevan mucho tiempo sin usarse
            for clave in [k for k, e in self.entradas.items()
                          if ahora - e[1] > self.vida]:
                del self.entradas[clave]
            # si aun hay demasiadas, quita la mas vieja
            while len(self.entradas) >= self.maximo:
                viejo = min(self.entradas, key=lambda k: self.entradas[k][1])
                del self.entradas[viejo]
            entrada = self.entradas.get(conversacion_id)
            if entrada is None:
                cerebro = Cerebro(self.buscador)
                if previas:  # el servidor se reinicio: recupera lo que dijo
                    self._recordar(cerebro, previas())
                entrada = [cerebro, ahora, threading.Lock()]
                self.entradas[conversacion_id] = entrada
            entrada[1] = ahora
            return entrada

    # vuelve a aprender el nombre y las preguntas desde la base de datos
    @staticmethod
    def _recordar(cerebro, preguntas):
        cerebro.preguntas = [p[:MAX_MENSAJE] for p in preguntas][-50:]
        for pregunta in preguntas:
            nombre = PATRON_NOMBRE.search(pregunta)
            if nombre:
                cerebro.contexto["nombre"] = nombre.group(1).capitalize()

    # ejecuta una accion con el cerebro de la conversacion (de uno en uno)
    def usar(self, conversacion_id, accion, previas=None):
        cerebro, _, candado = self._entrada(conversacion_id, previas)
        with candado:  # dos mensajes de la misma conversacion no se pisan
            return accion(cerebro)

    # atajo: contesta un mensaje de texto
    def responder(self, conversacion_id, mensaje, previas=None):
        return self.usar(conversacion_id,
                         lambda cerebro: cerebro.responder(mensaje), previas)
