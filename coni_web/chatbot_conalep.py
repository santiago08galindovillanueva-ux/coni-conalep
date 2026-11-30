"""
   chatbot_conalep.py: versión de ESCRITORIO de Coni (ventana con tkinter).
   Toda la inteligencia (carreras, búsqueda en internet, calculadora...) está
   ahora en cerebro.py, que también usa la versión web. Aquí solo queda la
   ventana: animación de "escribiendo...", texto letra por letra, historial
   y enlaces que se abren en el navegador.
   Para abrirla:  python chatbot_conalep.py
"""

import os  # sirve para guiar el codigo para el guardado de datos y la imagen
import queue  # le da la informacion obtenida a tkinter
import threading  # busca en segundo plano
import time  # da tiempo para mostrar la animación
import webbrowser  # abrir enlaces
from datetime import datetime  # ve la hora y la fecha
import tkinter as tk  # crea la ventana

# carga el avatar
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageTk

# la inteligencia de Coni vive en cerebro.py
from cerebro import MENU, Buscador, Cerebro, Respuesta

# diseño y funcionamiento
VERDE_CONALEP = "#007A33"
VERDE_CLARO = "#E8F5E9"
FONDO = "white"
COLOR_ENLACE = "#0B5ED7"
FUENTE = "Segoe UI"

# averigua en que carpeta esta el archivo
CARPETA = os.path.dirname(os.path.abspath(__file__))
RUTA_AVATAR = os.path.join(CARPETA, "static", "avatar_conalep.png")
RUTA_HISTORIAL = os.path.join(CARPETA, "historial_coni.txt")

# Calidad de reducción de imágenes
LANCZOS = getattr(Image, "Resampling", Image).LANCZOS


# =====================================================================
# 6. INTERFAZ GRÁFICA
# =====================================================================
# clase que dibuja la ventana y conecta todo con el cerebro
class ChatbotCONALEP:
    ANCHO_TEXTO = 270          # píxeles antes de saltar de línea
    PAUSA_ESCRIBIENDO = 0.7    # segundos mínimos del indicador animado

    def __init__(self, root):
        # configura la ventana principal
        self.root = root
        self.root.title("Chatbot CONALEP - Coni")
        self.root.geometry("420x680")
        self.root.minsize(380, 520)  # tamaño minimo para que no se deforme
        self.root.configure(bg=FONDO)

        self.cerebro = Cerebro(Buscador())
        self.cola = queue.Queue()  # el hilo deja aquí la respuesta
        self.historial = []        # (hora, quien, texto)
        self.indicador = None      # burbuja "escribiendo..."
        self.indicador_texto = None
        # animacion pendiente (para poder cancelarla)
        self.id_animacion = None
        self.ocupado = True        # bloqueado mientras Coni escribe

        # Se guardan como atributos para que tkinter no los borre
        self.avatar_grande = self.cargar_avatar(RUTA_AVATAR, 52)
        self.avatar_pequeno = self.cargar_avatar(RUTA_AVATAR, 34)
        try:
            self.root.iconphoto(True, self.avatar_pequeno)
        except Exception:
            pass  # el icono es solo decorativo

        self.crear_interfaz()
        self.mostrar_respuesta(self.cerebro.bienvenida())  # primer mensaje
        self.root.after(100, self.revisar_cola)  # empieza a revisar la cola

    # ---------- avatar ----------
    # prepara la foto redonda de Coni
    def cargar_avatar(self, ruta, tamano):
        """Foto circular y nítida; si no hay imagen, dibuja una 'C'."""
        grande = tamano * 4  # se trabaja al 4x y se reduce = bordes suaves
        try:
            # abre la imagen y le pone fondo blanco si es transparente
            original = Image.open(ruta).convert("RGBA")
            fondo = Image.new("RGBA", original.size, "white")
            fondo.alpha_composite(original)
            # la recorta cuadrada para que no se deforme
            img = ImageOps.fit(fondo.convert("RGB"), (grande, grande),
                               LANCZOS)
        except Exception:
            img = self.avatar_por_defecto(grande)  # si falla usa la "C"
        # crea una mascara circular y se la pone a la imagen
        mascara = Image.new("L", (grande, grande), 0)
        ImageDraw.Draw(mascara).ellipse((0, 0, grande, grande), fill=255)
        img = img.convert("RGBA")
        img.putalpha(mascara)
        return ImageTk.PhotoImage(img.resize((tamano, tamano), LANCZOS))

    # dibuja un circulo verde con una "C" cuando no hay foto
    @staticmethod
    def avatar_por_defecto(grande):
        centro = grande // 2
        img = Image.new("RGB", (grande, grande), VERDE_CONALEP)
        dibujo = ImageDraw.Draw(img)
        # prueba varias fuentes hasta que una funcione
        for nombre in ("arialbd.ttf", "DejaVuSans-Bold.ttf"):
            try:
                fuente = ImageFont.truetype(nombre, grande // 2)
                dibujo.text((centro, centro), "C", fill="white",
                            font=fuente, anchor="mm")
                break
            except Exception:
                continue
        else:
            # ninguna fuente funciono: dibuja la letra con la de por defecto
            dibujo.text((centro - 10, centro - 10), "C", fill="white")
        return img

    # ---------- construcción de la ventana ----------
    # arma las 3 partes de la ventana (el orden importa por el pack)
    def crear_interfaz(self):
        self.crear_encabezado()
        self.crear_zona_entrada()
        self.crear_zona_chat()

    # barra verde de arriba con el avatar, el estado y el boton de historial
    def crear_encabezado(self):
        header = tk.Frame(self.root, bg=VERDE_CONALEP, height=70)
        header.pack(fill="x", side="top")
        tk.Label(header, image=self.avatar_grande,
                 bg=VERDE_CONALEP).pack(side="left", padx=12, pady=8)
        info = tk.Frame(header, bg=VERDE_CONALEP)
        info.pack(side="left", fill="y")
        tk.Label(info, text="Coni - CONALEP", bg=VERDE_CONALEP,
                 fg="white", font=(FUENTE, 13, "bold")
                 ).pack(anchor="w", pady=(12, 0))
        # este texto cambia a "Escribiendo..." mientras Coni responde
        self.lbl_estado = tk.Label(
            info, text="En línea · Asistente virtual", bg=VERDE_CONALEP,
            fg="#D6FFDF", font=(FUENTE, 9))
        self.lbl_estado.pack(anchor="w")
        tk.Button(header, text="Historial", bg="white", fg=VERDE_CONALEP,
                  relief="flat", font=(FUENTE, 9, "bold"),
                  command=self.ver_historial).pack(side="right", padx=12)

    # parte de abajo: caja de texto, boton enviar y botones de sugerencias
    def crear_zona_entrada(self):
        # Entrada abajo y sugerencias justo encima
        entrada_frame = tk.Frame(self.root, bg="#F0F0F0", padx=10, pady=10)
        entrada_frame.pack(fill="x", side="bottom")
        self.sug_frame = tk.Frame(self.root, bg=FONDO)
        self.sug_frame.pack(fill="x", side="bottom", padx=8, pady=(0, 4))

        self.entrada = tk.Entry(entrada_frame, font=(FUENTE, 11),
                                relief="flat")
        self.entrada.pack(side="left", fill="x", expand=True, padx=(0, 8),
                          ipady=8)
        self.entrada.bind("<Return>", self.enviar)  # Enter tambien envia
        self.entrada.focus_set()  # el cursor empieza en la caja de texto
        tk.Button(entrada_frame, text="Enviar", bg=VERDE_CONALEP,
                  fg="white", font=(FUENTE, 10, "bold"), relief="flat",
                  padx=14, pady=6, command=self.enviar).pack(side="right")

    # zona del medio donde salen los mensajes (con scroll)
    def crear_zona_chat(self):
        chat_frame = tk.Frame(self.root, bg=FONDO)
        chat_frame.pack(fill="both", expand=True)
        # el canvas es lo que permite hacer scroll con la barra
        self.canvas = tk.Canvas(chat_frame, bg=FONDO, highlightthickness=0)
        scrollbar = tk.Scrollbar(chat_frame, orient="vertical",
                                 command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        # frame donde se van poniendo las burbujas, dentro del canvas
        self.chat_interno = tk.Frame(self.canvas, bg=FONDO)
        self.ventana_canvas = self.canvas.create_window(
            (0, 0), window=self.chat_interno, anchor="nw")
        self.canvas.bind("<Configure>", self.ajustar_ancho)
        # Rueda del mouse: Windows/Mac (MouseWheel) y Linux (Button-4/5)
        for evento in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.canvas.bind_all(evento, self.mover_con_rueda)

    # hace que el chat siempre ocupe todo el ancho al cambiar el tamaño
    def ajustar_ancho(self, evento):
        """Mantiene el chat tan ancho como la ventana."""
        self.canvas.itemconfig(self.ventana_canvas, width=evento.width)

    # mueve el chat hacia arriba o abajo con la rueda del mouse
    def mover_con_rueda(self, evento):
        """Scroll con la rueda (solo en la ventana principal)."""
        try:
            if evento.widget.winfo_toplevel() is not self.root:
                return  # p. ej. la ventana de historial ya tiene su scroll
        except (AttributeError, tk.TclError):
            return
        # Linux manda botones 4/5, Windows y Mac mandan delta
        if evento.num == 4:
            direccion = -1
        elif evento.num == 5:
            direccion = 1
        else:
            direccion = -1 if evento.delta > 0 else 1
        self.canvas.yview_scroll(direccion, "units")

    # baja el chat hasta el ultimo mensaje
    def desplazar_al_final(self):
        """Actualiza el área de scroll y baja hasta el último mensaje."""
        self.chat_interno.update_idletasks()  # termina de dibujar primero
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        self.canvas.yview_moveto(1.0)  # 1.0 = hasta abajo

    # ---------- mensajes ----------
    # crea el cuadro vacio del mensaje (verde claro = Coni, verde = usuario)
    def crear_burbuja(self, es_bot):
        """Crea la fila del mensaje. Devuelve (fila, columna, etiqueta,
        lado) para llenarla después."""
        fila = tk.Frame(self.chat_interno, bg=FONDO)
        fila.pack(fill="x", padx=10, pady=4)

        if es_bot:
            # Coni: avatar y mensaje pegados a la izquierda
            tk.Label(fila, image=self.avatar_pequeno, bg=FONDO
                     ).pack(side="left", anchor="n", padx=(0, 6))
            columna = tk.Frame(fila, bg=FONDO)
            columna.pack(side="left", anchor="w")
            lado, fondo, color = "w", VERDE_CLARO, "black"
        else:
            # usuario: mensaje pegado a la derecha y sin avatar
            columna = tk.Frame(fila, bg=FONDO)
            columna.pack(side="right", anchor="e")
            lado, fondo, color = "e", VERDE_CONALEP, "white"

        # el texto empieza vacio y se llena despues (o letra por letra)
        etiqueta = tk.Label(columna, text="", bg=fondo, fg=color,
                            wraplength=self.ANCHO_TEXTO, justify="left",
                            padx=10, pady=8, font=(FUENTE, 10))
        etiqueta.pack(anchor=lado)
        return fila, columna, etiqueta, lado

    # pone un mensaje en el chat y lo guarda en el historial
    def agregar_mensaje(self, texto, es_bot=True, enlaces=None, fuente="",
                        animar=False, al_terminar=None):
        """Dibuja una burbuja. Con animar=True el texto va apareciendo."""
        hora = datetime.now().strftime("%H:%M")
        self.guardar_historial(hora, "Coni" if es_bot else "Tú", texto)
        _, columna, etiqueta, lado = self.crear_burbuja(es_bot)

        # se ejecuta cuando el texto ya esta completo
        def terminar():
            self.completar_mensaje(columna, lado, enlaces, fuente, hora)
            if al_terminar:
                al_terminar()

        if animar:
            self.escribir_poco_a_poco(etiqueta, texto, 0, terminar)
        else:
            etiqueta.config(text=texto)  # sin animacion: sale completo
            terminar()

    # efecto de maquina de escribir
    def escribir_poco_a_poco(self, etiqueta, texto, posicion, al_terminar):
        """ANIMACIÓN: muestra el texto como si Coni lo fuera tecleando."""
        try:
            if not etiqueta.winfo_exists():
                return  # la burbuja ya no existe, se detiene
            paso = max(2, len(texto) // 60)  # los textos largos van rápido
            posicion = min(len(texto), posicion + paso)
            etiqueta.config(text=texto[:posicion])  # muestra hasta aqui
            self.desplazar_al_final()
            if posicion < len(texto):
                # faltan letras: se vuelve a llamar en 15 milisegundos
                self.root.after(15, self.escribir_poco_a_poco, etiqueta,
                                texto, posicion, al_terminar)
            else:
                al_terminar()  # ya salio todo el texto
        except tk.TclError:
            pass  # la ventana se cerró a mitad de la animación

    # agrega enlaces, fuente y hora debajo de la burbuja
    def completar_mensaje(self, columna, lado, enlaces, fuente, hora):
        """Agrega enlaces, fuente y hora debajo de la burbuja."""
        for titulo, url in (enlaces or []):
            if url:  # si no tiene url no se muestra
                self.agregar_enlace(columna, titulo, url, lado)
        if fuente:  # dice de donde salio la informacion
            tk.Label(columna, text=f"Fuente: {fuente}", fg="#5F7F68",
                     bg=FONDO, font=(FUENTE, 8, "italic")
                     ).pack(anchor=lado)
        tk.Label(columna, text=hora, fg="#888888", bg=FONDO,
                 font=(FUENTE, 8)).pack(anchor=lado)
        self.desplazar_al_final()

    # crea un link azul que abre el navegador al darle clic
    def agregar_enlace(self, columna, titulo, url, lado):
        """Enlace en el que se puede hacer clic (abre el navegador)."""
        enlace = tk.Label(columna, text=f"→ {titulo}\n{url}",
                          fg=COLOR_ENLACE, bg=FONDO, cursor="hand2",
                          wraplength=self.ANCHO_TEXTO, justify="left",
                          font=(FUENTE, 8, "underline"))
        enlace.pack(anchor=lado, pady=(2, 0))
        enlace.bind("<Button-1>", lambda e: webbrowser.open(url))

    # muestra la respuesta de Coni y al final desbloquea el chat
    def mostrar_respuesta(self, respuesta):
        """Muestra la respuesta animada y, al final, libera el chat."""
        # se ejecuta cuando termina la animacion del texto
        def terminar():
            self.mostrar_sugerencias(respuesta.sugerencias)
            self.ocupado = False  # ya se puede escribir otra vez
            self.entrada.focus_set()

        # en la ventana de escritorio no hay boton "Leer más": sale todo junto
        texto = respuesta.texto
        if respuesta.detalle:
            texto += "\n\n" + respuesta.detalle
        self.agregar_mensaje(texto, True, respuesta.enlaces,
                             respuesta.fuente, animar=True,
                             al_terminar=terminar)

    # pone los botones de respuesta rapida arriba de la caja de texto
    def mostrar_sugerencias(self, opciones):
        """Botones de respuesta rápida (3 por fila)."""
        for widget in self.sug_frame.winfo_children():
            widget.destroy()  # borra los botones anteriores
        for i, texto in enumerate(opciones[:6]):  # maximo 6 botones
            boton = tk.Button(
                self.sug_frame, text=texto, bg=VERDE_CLARO,
                fg=VERDE_CONALEP, relief="flat", cursor="hand2",
                font=(FUENTE, 9, "bold"),
                command=lambda t=texto: self.enviar_texto(t))
            # i // 3 = fila y i % 3 = columna (3 botones por fila)
            boton.grid(row=i // 3, column=i % 3, padx=3, pady=2,
                       sticky="ew")
        for col in range(3):
            self.sug_frame.columnconfigure(col, weight=1)  # mismo ancho

    # ---------- indicador "escribiendo..." (animación) ----------
    # muestra la burbuja de "Coni esta escribiendo..."
    def mostrar_indicador(self):
        self.indicador, _, self.indicador_texto, _ = self.crear_burbuja(True)
        self.lbl_estado.config(text="Escribiendo...")  # cambia el encabezado
        self.animar_indicador(0)
        self.desplazar_al_final()

    # hace que los puntos suspensivos vayan cambiando
    def animar_indicador(self, paso):
        """ANIMACIÓN: los puntos suspensivos van y vienen."""
        if self.indicador is None:
            return  # ya se ocultó el indicador: se detiene
        try:
            puntos = "." * (paso % 3 + 1)  # alterna entre 1, 2 y 3 puntos
            self.indicador_texto.config(text=f"Coni está escribiendo{puntos}")
            # guarda el id para poder cancelarlo al ocultar el indicador
            self.id_animacion = self.root.after(350, self.animar_indicador,
                                                paso + 1)
        except tk.TclError:
            pass

    # quita la burbuja de "escribiendo..." y detiene su animacion
    def ocultar_indicador(self):
        if self.id_animacion is not None:
            # cancela la animacion pendiente para que no se dupliquen
            self.root.after_cancel(self.id_animacion)
            self.id_animacion = None
        if self.indicador is not None:
            self.indicador.destroy()
            self.indicador = None
            self.indicador_texto = None
        self.lbl_estado.config(text="En línea · Asistente virtual")

    # ---------- envío y respuesta (en hilo para no congelar) ----------
    # envia lo que esta escrito en la caja de texto (boton o Enter)
    def enviar(self, event=None):
        if self.ocupado:
            return  # el texto se conserva en la caja
        texto = self.entrada.get().strip()
        if texto:  # no envia mensajes vacios
            self.entrada.delete(0, tk.END)  # limpia la caja
            self.enviar_texto(texto)

    # muestra el mensaje del usuario y manda a pensar la respuesta
    def enviar_texto(self, texto):
        if self.ocupado:
            return
        self.ocupado = True  # bloquea el chat mientras Coni responde
        self.agregar_mensaje(texto, es_bot=False)
        self.mostrar_sugerencias([])  # quita los botones viejos
        self.mostrar_indicador()
        # la respuesta se busca en segundo plano para no congelar la ventana
        threading.Thread(target=self.responder_en_hilo, args=(texto,),
                         daemon=True).start()

    # esto corre en otro hilo: pide la respuesta al cerebro
    def responder_en_hilo(self, texto):
        inicio = time.time()
        try:
            respuesta = self.cerebro.responder(texto)
        except Exception:
            # si algo falla avisa en vez de cerrar el programa
            respuesta = Respuesta(
                "Tuve un problema al procesar tu mensaje. "
                "¿Puedes intentarlo de nuevo?", sugerencias=MENU)
        # Pausa mínima para que se vea la animación en respuestas rápidas
        restante = self.PAUSA_ESCRIBIENDO - (time.time() - inicio)
        if restante > 0:
            time.sleep(restante)
        self.cola.put(respuesta)  # deja la respuesta para la ventana

    # revisa cada 100 ms si ya llego una respuesta del hilo
    def revisar_cola(self):
        """Cada 100 ms revisa si el hilo ya dejó una respuesta lista."""
        try:
            while True:
                respuesta = self.cola.get_nowait()  # falla si esta vacia
                self.ocultar_indicador()
                self.mostrar_respuesta(respuesta)
        except queue.Empty:
            pass  # no hay nada nuevo todavia
        self.root.after(100, self.revisar_cola)  # se vuelve a programar

    # ---------- historial ----------
    # guarda cada mensaje en la lista y en el archivo de texto
    def guardar_historial(self, hora, quien, texto):
        self.historial.append((hora, quien, texto))
        try:
            # "a" = agrega al final sin borrar lo anterior
            with open(RUTA_HISTORIAL, "a", encoding="utf-8") as archivo:
                fecha = datetime.now().strftime("%Y-%m-%d %H:%M")
                archivo.write(f"[{fecha}] {quien}: {texto}\n")
        except OSError:
            pass  # si no se puede escribir, el chat sigue funcionando

    # abre una ventana con toda la conversacion
    def ver_historial(self):
        ventana = tk.Toplevel(self.root)
        ventana.title("Historial de la conversación")
        ventana.geometry("380x420")
        scroll = tk.Scrollbar(ventana)
        scroll.pack(side="right", fill="y")
        caja = tk.Text(ventana, wrap="word", font=(FUENTE, 10),
                       yscrollcommand=scroll.set)
        caja.pack(fill="both", expand=True)
        scroll.config(command=caja.yview)
        for hora, quien, texto in self.historial:
            caja.insert("end", f"[{hora}] {quien}: {texto}\n\n")
        caja.config(state="disabled")  # solo lectura


# =====================================================================
# EJECUTAR
# =====================================================================
# crea la ventana y la deja abierta hasta que se cierre
def main():
    ventana = tk.Tk()
    ChatbotCONALEP(ventana)
    ventana.mainloop()


# solo arranca si se ejecuta este archivo directamente
if __name__ == "__main__":
    main()
