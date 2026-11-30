"""
   database.py: guarda las conversaciones y los mensajes en SQLite.
   Cada conversación pertenece a una persona (por su cookie), así nadie
   puede ver las conversaciones de otra aunque la app esté en internet.
"""

import json  # guarda enlaces y sugerencias dentro de una sola columna
import os
import sqlite3
from contextlib import contextmanager

# Nombre de nuestra base de datos (junto a este archivo, sin importar desde
# donde se ejecute el programa)
CARPETA = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.environ.get("CONI_DB", os.path.join(CARPETA, "coni.db"))
TITULO_INICIAL = "Nueva conversación"


def conectar():
    conexion = sqlite3.connect(DB_NAME, timeout=10)
    conexion.row_factory = sqlite3.Row
    # sin esta linea SQLite ignora ON DELETE CASCADE y quedan
    # mensajes huerfanos
    conexion.execute("PRAGMA foreign_keys = ON")
    return conexion


# abre la base, guarda los cambios al terminar y siempre la cierra
@contextmanager
def abrir():
    conexion = conectar()
    try:
        yield conexion
        conexion.commit()
    finally:
        conexion.close()


# si la tabla ya existia (version vieja) le agrega la columna que falta
def _agregar_columna(cursor, tabla, columna, definicion):
    columnas = [fila["name"] for fila in
                cursor.execute(f"PRAGMA table_info({tabla})")]
    if columna not in columnas:
        cursor.execute(
            f"ALTER TABLE {tabla} ADD COLUMN {columna} {definicion}")


def crear_base_datos():
    with abrir() as conexion:
        cursor = conexion.cursor()

        # Tabla para guardar las conversaciones
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS conversaciones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL,
                fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Tabla para guardar los mensajes
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS mensajes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                conversacion_id INTEGER NOT NULL,
                emisor TEXT NOT NULL,
                contenido TEXT NOT NULL,
                fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (conversacion_id)
                    REFERENCES conversaciones(id)
                    ON DELETE CASCADE
            )
        """)

        # columnas nuevas: de quien es la conversacion y los datos extra
        # del mensaje (enlaces, sugerencias, foto, audio...)
        _agregar_columna(cursor, "conversaciones", "usuario", "TEXT")
        _agregar_columna(cursor, "mensajes", "extra", "TEXT")

        # indices: hacen mas rapidas las busquedas
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_conv_usuario "
                       "ON conversaciones(usuario)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_msg_conv "
                       "ON mensajes(conversacion_id)")


# SQLite guarda la hora en UTC; se manda con "Z" para que el navegador
# la convierta a la hora local de cada persona
def _fecha_iso(texto):
    return texto.replace(" ", "T") + "Z" if texto else ""


def nueva_conversacion(titulo=TITULO_INICIAL, usuario=None):
    with abrir() as conexion:
        cursor = conexion.execute(
            "INSERT INTO conversaciones (titulo, usuario) VALUES (?, ?)",
            (titulo, usuario)
        )
        return cursor.lastrowid


# dice si la conversacion existe y es de esa persona
def conversacion_es_de(conversacion_id, usuario):
    if not conversacion_id or not usuario:
        return False
    with abrir() as conexion:
        fila = conexion.execute(
            "SELECT 1 FROM conversaciones WHERE id = ? AND usuario = ?",
            (conversacion_id, usuario)
        ).fetchone()
    return fila is not None


def guardar_mensaje(conversacion_id, emisor, contenido, extra=None):
    with abrir() as conexion:
        cursor = conexion.execute("""
            INSERT INTO mensajes
            (conversacion_id, emisor, contenido, extra)
            VALUES (?, ?, ?, ?)
        """, (conversacion_id, emisor, contenido,
              json.dumps(extra, ensure_ascii=False) if extra else None))
        return cursor.lastrowid


# cambia el titulo (se usa la primera pregunta como nombre de la conversacion)
def poner_titulo(conversacion_id, titulo):
    with abrir() as conexion:
        conexion.execute("UPDATE conversaciones SET titulo = ? WHERE id = ?",
                         (titulo[:60], conversacion_id))


def obtener_titulo(conversacion_id):
    with abrir() as conexion:
        fila = conexion.execute(
            "SELECT titulo FROM conversaciones WHERE id = ?",
            (conversacion_id,)).fetchone()
    return fila["titulo"] if fila else ""


# usuario=None devuelve todas (como antes); con usuario, solo las suyas
def obtener_conversaciones(usuario=None):
    consulta = "SELECT * FROM conversaciones"
    parametros = ()
    if usuario is not None:
        # solo las que tienen al menos un mensaje de la persona (las que
        # solo tienen el saludo de bienvenida no se muestran)
        consulta += (" WHERE usuario = ? AND EXISTS (SELECT 1 FROM mensajes m"
                     " WHERE m.conversacion_id = conversaciones.id"
                     " AND m.emisor = 'usuario')")
        parametros = (usuario,)
    consulta += " ORDER BY fecha_creacion DESC, id DESC"
    with abrir() as conexion:
        filas = conexion.execute(consulta, parametros).fetchall()
    return [{"id": f["id"], "titulo": f["titulo"],
             "fecha_creacion": _fecha_iso(f["fecha_creacion"])}
            for f in filas]


def obtener_mensajes(conversacion_id, usuario=None):
    # si se indica usuario, solo devuelve mensajes de conversaciones suyas
    if usuario is not None and not conversacion_es_de(conversacion_id,
                                                      usuario):
        return []
    with abrir() as conexion:
        filas = conexion.execute("""
            SELECT * FROM mensajes
            WHERE conversacion_id = ?
            ORDER BY fecha ASC, id ASC
        """, (conversacion_id,)).fetchall()
    resultados = []
    for fila in filas:
        try:
            extra = json.loads(fila["extra"]) if fila["extra"] else {}
        except ValueError:
            extra = {}  # dato dañado: se ignora en vez de romper el chat
        resultados.append({"id": fila["id"], "emisor": fila["emisor"],
                           "contenido": fila["contenido"],
                           "fecha": _fecha_iso(fila["fecha"]),
                           "extra": extra})
    return resultados


# solo lo que escribio la persona (sirve para reconstruir la memoria de Coni)
# antes_de_id: ignora el mensaje actual y los que vengan despues
def obtener_preguntas(conversacion_id, antes_de_id=None):
    with abrir() as conexion:
        filas = conexion.execute("""
            SELECT contenido FROM mensajes
            WHERE conversacion_id = ? AND emisor = 'usuario'
            AND contenido <> '' AND id < ?
            ORDER BY id ASC
        """, (conversacion_id, antes_de_id or 2**62)).fetchall()
    return [f["contenido"] for f in filas]


def eliminar_conversacion(conversacion_id, usuario):
    with abrir() as conexion:
        cursor = conexion.execute(
            "DELETE FROM conversaciones WHERE id = ? AND usuario = ?",
            (conversacion_id, usuario))
        return cursor.rowcount > 0


# borra las conversaciones de la persona donde nunca escribio nada
# (se llama al crear una nueva para que no se acumulen conversaciones vacias)
def eliminar_vacias(usuario):
    with abrir() as conexion:
        conexion.execute("""
            DELETE FROM conversaciones
            WHERE usuario = ? AND NOT EXISTS (
                SELECT 1 FROM mensajes m
                WHERE m.conversacion_id = conversaciones.id
                AND m.emisor = 'usuario')
        """, (usuario,))
