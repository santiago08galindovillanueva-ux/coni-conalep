"""
   crear_iconos.py: genera los iconos de la app a partir de static
   /avatar_conalep.png
   Ejecútalo una sola vez:  python crear_iconos.py
   (si tienes una versión del avatar de mayor resolución, ponla en su lugar
   y vuelve a ejecutarlo para que los iconos se vean más nítidos)
"""

import os

from PIL import Image

CARPETA = os.path.dirname(os.path.abspath(__file__))
AVATAR = os.path.join(CARPETA, "static", "avatar_conalep.png")
SALIDA = os.path.join(CARPETA, "static", "icons")
VERDE = (7, 89, 79)  # verde CONALEP del encabezado
LANCZOS = getattr(Image, "Resampling", Image).LANCZOS


# avatar cuadrado de cierto tamaño, sobre fondo verde
def avatar_en(tamano, margen=0.0):
    original = Image.open(AVATAR).convert("RGBA")
    lienzo = Image.new("RGB", (tamano, tamano), VERDE)
    lado = int(tamano * (1 - 2 * margen))
    reducida = original.resize((lado, lado), LANCZOS)
    pos = (tamano - lado) // 2
    lienzo.paste(reducida, (pos, pos), reducida)
    return lienzo


os.makedirs(SALIDA, exist_ok=True)
avatar_en(192).save(os.path.join(SALIDA, "icon-192.png"))
avatar_en(512).save(os.path.join(SALIDA, "icon-512.png"))
# "maskable": Android la recorta en circulo o cuadrado, por eso lleva margen
# del 12 %
avatar_en(512, margen=0.12).save(os.path.join(SALIDA, "icon-maskable-512.png"))
# iPhone: 180 px y sin transparencia
avatar_en(180).save(os.path.join(SALIDA, "apple-touch-icon.png"))
print("Iconos creados en", SALIDA)
