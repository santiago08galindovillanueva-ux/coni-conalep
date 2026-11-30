"use strict";

/* =====================================================================
   script.js: todo lo que pasa en el navegador (celular o computadora)
   1. Elementos y utilidades   5. Lectura en voz alta (Escuchar)
   2. Mensajes en pantalla     6. Audios y fotos
   3. Envío al servidor        7. Conversaciones (historial)
   4. Indicador "escribiendo"  8. App instalable (PWA) y arranque
   ===================================================================== */

/* ---------- 1. elementos y utilidades ---------- */
const $ = (id) => document.getElementById(id);
const el = {
    chat: $("chat"),
    estado: $("estado"),
    formulario: $("formulario"),
    pregunta: $("pregunta"),
    sugerencias: $("sugerencias"),
    btnEnviar: $("btn-enviar"),
    btnMic: $("btn-mic"),
    btnImagen: $("btn-imagen"),
    archivoImagen: $("archivo-imagen"),
    adjunto: $("adjunto"),
    adjuntoVista: $("adjunto-vista"),
    adjuntoQuitar: $("adjunto-quitar"),
    grabacion: $("grabacion"),
    tiempo: $("tiempo"),
    grabacionCancelar: $("grabacion-cancelar"),
    btnVozAuto: $("btn-voz-auto"),
    btnHistorial: $("btn-historial"),
    btnNueva: $("btn-nueva"),
    btnInstalar: $("btn-instalar"),
    velo: $("velo"),
    panel: $("panel-historial"),
    cerrarHistorial: $("cerrar-historial"),
    lista: $("lista-conversaciones"),
    avisoIos: $("aviso-ios"),
    cerrarAviso: $("cerrar-aviso"),
    toast: $("aviso"),
};

const TEXTO_ESTADO = "En línea · CONALEP Puebla";
const CLAVE_CONVERSACION = "coni.conversacion";
const CLAVE_VOZ_AUTO = "coni.leerAuto";
const MAX_GRABACION_MS = 60000;   // los audios duran 60 segundos como maximo
const SVG_NS = "http://www.w3.org/2000/svg";
const reducirMovimiento = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// lo que Coni recuerda mientras la pagina esta abierta
const estado = {
    conversacionId: null,
    ocupado: false,        // true mientras Coni piensa la respuesta
    grabando: false,
    imagen: null,          // foto elegida y todavia sin enviar {archivo, url}
    servidor: null,        // funciones disponibles en el servidor
    leerAuto: false,       // leer cada respuesta en voz alta
};

// crea un elemento HTML con clase y texto (textContent nunca ejecuta codigo)
function crear(etiqueta, clase, texto) {
    const nodo = document.createElement(etiqueta);
    if (clase) nodo.className = clase;
    if (texto !== undefined) nodo.textContent = texto;
    return nodo;
}

// dibuja uno de los iconos que estan en index.html
function icono(nombre) {
    const svg = document.createElementNS(SVG_NS, "svg");
    const uso = document.createElementNS(SVG_NS, "use");
    uso.setAttribute("href", "#i-" + nombre);
    svg.appendChild(uso);
    return svg;
}

// localStorage puede fallar (modo privado): estas funciones nunca rompen la app
function guardarLocal(clave, valor) {
    try { localStorage.setItem(clave, valor); } catch (e) { /* se ignora */ }
}
function leerLocal(clave) {
    try { return localStorage.getItem(clave); } catch (e) { return null; }
}

// solo deja pasar enlaces http/https (nunca "javascript:")
function urlSegura(texto) {
    try {
        const url = new URL(texto);
        return url.protocol === "http:" || url.protocol === "https:" ? url.href : null;
    } catch (e) {
        return null;
    }
}

function dominio(url) {
    try { return new URL(url).hostname.replace(/^www\./, ""); } catch (e) { return url; }
}

function formatoHora(iso) {
    const fecha = iso ? new Date(iso) : new Date();
    return isNaN(fecha) ? "" : fecha.toLocaleTimeString("es-MX", { hour: "2-digit", minute: "2-digit" });
}

const pausa = (ms) => new Promise((ok) => setTimeout(ok, ms));
const bajarChat = () => { el.chat.scrollTop = el.chat.scrollHeight; };

// mensajito que aparece unos segundos abajo
let temporizadorAviso = null;
function avisar(texto) {
    el.toast.textContent = texto;
    el.toast.classList.add("visible");
    clearTimeout(temporizadorAviso);
    temporizadorAviso = setTimeout(() => el.toast.classList.remove("visible"), 4000);
}

// habla con el servidor y convierte los fallos en mensajes entendibles
async function api(ruta, opciones = {}) {
    let respuesta;
    try {
        respuesta = await fetch(ruta, { credentials: "same-origin", ...opciones });
    } catch (e) {
        throw new Error("Sin conexión. Revisa tu internet e inténtalo otra vez.");
    }
    let datos = {};
    try { datos = await respuesta.json(); } catch (e) { /* la respuesta no era JSON */ }
    if (!respuesta.ok) throw new Error(datos.error || "Ocurrió un problema (" + respuesta.status + ").");
    return datos;
}

/* ---------- 2. mensajes en pantalla ---------- */
function limpiarChat() {
    detenerVoz();
    el.chat.textContent = "";
    el.sugerencias.textContent = "";
}

// mensaje de la persona: texto, foto o audio. Devuelve el cuadro de la transcripcion
function pintarUsuario({ texto = "", imagenUrl = null, audioUrl = null, fecha = null }) {
    const fila = crear("div", "mensaje usuario");
    const columna = crear("div", "columna");
    let transcripcion = null;
    if (imagenUrl) {
        const foto = crear("img", "foto");
        foto.src = imagenUrl;
        foto.alt = "Foto que enviaste";
        columna.append(foto);
    }
    if (audioUrl) {
        const caja = crear("div", "audio-burbuja");
        const reproductor = document.createElement("audio");
        reproductor.controls = true;
        reproductor.preload = "metadata";
        reproductor.src = audioUrl;
        caja.append(reproductor);
        transcripcion = crear("div", "transcripcion", "Transcribiendo...");
        columna.append(caja, transcripcion);
    } else if (texto) {
        columna.append(crear("div", "burbuja", texto));
    }
    columna.append(crear("div", "meta", formatoHora(fecha)));
    fila.append(columna);
    el.chat.append(fila);
    bajarChat();
    return transcripcion;
}

// efecto de maquina de escribir (si tocas la burbuja sale todo de golpe)
function escribirPocoAPoco(nodo, texto, alTerminar) {
    const paso = Math.max(2, Math.floor(texto.length / 60));   // textos largos van rapido
    let posicion = 0;
    let listo = false;
    const terminar = () => {
        if (listo) return;
        listo = true;
        nodo.textContent = texto;
        alTerminar();
    };
    nodo.addEventListener("click", terminar, { once: true });
    (function tic() {
        if (listo) return;
        posicion = Math.min(texto.length, posicion + paso);
        nodo.textContent = texto.slice(0, posicion);
        bajarChat();
        if (posicion < texto.length) setTimeout(tic, 15);
        else terminar();
    })();
}

// avatar pequeño de Coni que va junto a sus mensajes
function avatarMini() {
    const avatar = crear("img", "avatar-mini");
    avatar.src = "/static/avatar_conalep.png";
    avatar.alt = "";
    avatar.width = 36;
    avatar.height = 36;
    return avatar;
}

// mensaje de Coni: texto, "Leer más", Escuchar, enlaces y fuente
function pintarConi(datos, { animar = false, ultimo = true } = {}) {
    const fila = crear("div", "mensaje coni");
    const columna = crear("div", "columna");
    const burbuja = crear("div", "burbuja");
    columna.append(burbuja);
    fila.append(avatarMini(), columna);
    el.chat.append(fila);

    // se ejecuta cuando el texto ya salio completo
    const completar = () => {
        const acciones = crear("div", "acciones-msg");
        let detalle = null;

        if (datos.detalle) {
            detalle = crear("div", "detalle", datos.detalle);
            detalle.hidden = true;                       // oculto hasta tocar "Leer más"
            const leerMas = crear("button", "mini", "Leer más");
            leerMas.type = "button";
            leerMas.setAttribute("aria-expanded", "false");
            leerMas.addEventListener("click", () => {
                const abrir = detalle.hidden;
                detalle.hidden = !abrir;
                leerMas.textContent = abrir ? "Leer menos" : "Leer más";
                leerMas.setAttribute("aria-expanded", String(abrir));
                if (abrir) detalle.scrollIntoView({ block: "nearest", behavior: "smooth" });
            });
            acciones.append(leerMas);
        }

        if (voz.soportada) {
            const escuchar = crear("button", "mini");
            escuchar.type = "button";
            marcarBoton(escuchar, false);
            // lee el texto y, si esta abierto, tambien el "Leer más"
            escuchar.addEventListener("click", () => alternarVoz(escuchar, () =>
                detalle && !detalle.hidden ? datos.texto + ". " + datos.detalle : datos.texto));
            acciones.append(escuchar);
        }
        columna.append(acciones);
        if (detalle) columna.append(detalle);

        // enlaces a las fuentes (se abren en otra pestaña)
        const enlaces = (datos.enlaces || [])
            .map(([titulo, url]) => [titulo, urlSegura(url)])
            .filter(([, url]) => url);
        if (enlaces.length) {
            const caja = crear("div", "enlaces");
            for (const [titulo, url] of enlaces) {
                const enlace = crear("a", "enlace");
                enlace.href = url;
                enlace.target = "_blank";
                enlace.rel = "noopener noreferrer";     // la otra pagina no controla esta
                const textos = crear("span");
                textos.append(crear("b", null, titulo), crear("small", null, "Leer más en " + dominio(url)));
                enlace.append(textos, icono("enlace"));
                caja.append(enlace);
            }
            columna.append(caja);
        }

        const hora = formatoHora(datos.fecha);
        columna.append(crear("div", "meta", datos.fuente ? "Fuente: " + datos.fuente + " · " + hora : hora));
        if (ultimo) mostrarSugerencias(datos.sugerencias);
        bajarChat();
        if (animar && estado.leerAuto) leerEnVoz(datos.texto, null);
    };

    if (animar && !reducirMovimiento) escribirPocoAPoco(burbuja, datos.texto, completar);
    else { burbuja.textContent = datos.texto; completar(); }
}

// botones de respuesta rapida (Carreras, Planteles...)
function mostrarSugerencias(lista) {
    el.sugerencias.textContent = "";
    for (const texto of (lista || []).slice(0, 6)) {
        const boton = crear("button", "chip", texto);
        boton.type = "button";
        boton.addEventListener("click", () => enviarMensaje(texto));
        el.sugerencias.append(boton);
    }
}

/* ---------- 4. indicador "Coni esta escribiendo..." ---------- */
let indicador = null;
function mostrarEscribiendo() {
    indicador = crear("div", "mensaje coni");
    const burbuja = crear("div", "burbuja escribiendo");
    burbuja.setAttribute("aria-label", "Coni está escribiendo");
    burbuja.append(crear("i"), crear("i"), crear("i"));
    indicador.append(avatarMini(), burbuja);
    el.chat.append(indicador);
    el.estado.textContent = "Escribiendo...";
    bajarChat();
}
function quitarEscribiendo() {
    if (indicador) indicador.remove();
    indicador = null;
    el.estado.textContent = TEXTO_ESTADO;
}

/* ---------- 3. envio al servidor ---------- */
// bloquea los botones mientras Coni responde
function ocupar(si) {
    estado.ocupado = si;
    el.btnEnviar.disabled = si;
    el.btnMic.disabled = si;
    el.btnImagen.disabled = si;
}

// recuerda la conversacion para volver a ella al abrir la app
function guardarConversacion(id) {
    if (!id) return;
    estado.conversacionId = id;
    guardarLocal(CLAVE_CONVERSACION, String(id));
}

// un turno completo: muestra lo que enviaste, espera a Coni y muestra su respuesta
async function turno(pintarEnvio, pedir) {
    ocupar(true);
    mostrarSugerencias([]);
    const inicio = Date.now();
    const extra = pintarEnvio();
    mostrarEscribiendo();
    try {
        const datos = await pedir(extra);
        await pausa(Math.max(0, 600 - (Date.now() - inicio)));   // que se alcance a ver la animacion
        guardarConversacion(datos.conversacion_id);
        quitarEscribiendo();
        pintarConi(datos, { animar: true });
    } catch (error) {
        quitarEscribiendo();
        pintarConi({ texto: error.message, sugerencias: [] });
    } finally {
        ocupar(false);
        // en computadora el cursor vuelve a la caja; en celular no (taparia la pantalla con el teclado)
        if (window.matchMedia("(pointer: fine)").matches) el.pregunta.focus();
    }
}

// envia lo escrito (con la foto si hay una elegida)
function enviarMensaje(texto) {
    if (estado.ocupado || estado.grabando) return;
    desbloquearVoz();
    detenerVoz();
    texto = texto.trim();
    if (estado.imagen) return enviarImagen(texto);
    if (!texto) return;
    return turno(
        () => pintarUsuario({ texto }),
        () => api("/api/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ mensaje: texto, conversacion_id: estado.conversacionId }),
        }));
}

el.formulario.addEventListener("submit", (evento) => {
    evento.preventDefault();
    const texto = el.pregunta.value;
    if (!texto.trim() && !estado.imagen) return;
    el.pregunta.value = "";
    enviarMensaje(texto);
});

/* ---------- 5. lectura en voz alta ---------- */
const voz = { soportada: "speechSynthesis" in window, voces: [], ticket: 0, boton: null, lista: false };

if (voz.soportada) {
    const cargar = () => { voz.voces = speechSynthesis.getVoices(); };
    cargar();
    // algunos navegadores cargan las voces despues
    speechSynthesis.addEventListener("voiceschanged", cargar);
}

// prefiere español de Mexico, luego de Estados Unidos, luego cualquier español
function elegirVoz() {
    const espanol = voz.voces.filter((v) => v.lang.toLowerCase().startsWith("es"));
    return espanol.find((v) => /es[-_]mx/i.test(v.lang))
        || espanol.find((v) => /es[-_]us/i.test(v.lang))
        || espanol[0] || null;
}

// quita lo que suena raro al leer: enlaces, viñetas y saltos de linea
function limpiarParaVoz(texto) {
    return texto
        .replace(/https?:\/\/\S+/g, "enlace")
        .replace(/[•▪●·«»"]/g, " ")
        .replace(/([.!?:;])?[ \t]*\n+[ \t]*/g, (_, p) => (p || ".") + " ")
        .replace(/\s{2,}/g, " ")
        .trim();
}

// parte el texto en trozos cortos (los navegadores se cortan con textos largos)
function partirParaVoz(texto) {
    const trozos = [];
    for (const frase of texto.match(/[^.!?]+[.!?]*\s*/g) || []) {
        if (frase.length <= 180) trozos.push(frase);
        else trozos.push(...(frase.match(/.{1,170}(\s|$)/g) || [frase]));
    }
    return trozos.filter((t) => t.trim());
}

// iPhone solo deja hablar si antes hubo un toque: "desbloquea" la voz con uno silencioso
function desbloquearVoz() {
    if (!voz.soportada || voz.lista) return;
    const silencio = new SpeechSynthesisUtterance(" ");
    silencio.volume = 0;
    speechSynthesis.speak(silencio);
    voz.lista = true;
}

// cambia el aspecto del boton "Escuchar" / "Detener"
function marcarBoton(boton, activo) {
    if (!boton) return;
    boton.setAttribute("aria-pressed", String(activo));
    boton.textContent = "";
    boton.append(icono(activo ? "detener" : "bocina"), document.createTextNode(activo ? "Detener" : "Escuchar"));
}

function detenerVoz() {
    if (!voz.soportada) return;
    voz.ticket++;                       // invalida los avisos de lo que se estaba leyendo
    speechSynthesis.cancel();
    marcarBoton(voz.boton, false);
    voz.boton = null;
}

function leerEnVoz(texto, boton) {
    if (!voz.soportada) { avisar("Tu navegador no puede leer en voz alta."); return; }
    detenerVoz();
    const trozos = partirParaVoz(limpiarParaVoz(texto));
    if (!trozos.length) return;
    const ticket = voz.ticket;
    voz.boton = boton;
    marcarBoton(boton, true);
    const elegida = elegirVoz();
    trozos.forEach((trozo, i) => {
        const frase = new SpeechSynthesisUtterance(trozo);
        frase.lang = elegida ? elegida.lang : "es-MX";
        if (elegida) frase.voice = elegida;
        if (i === trozos.length - 1) {
            // al terminar el ultimo trozo el boton vuelve a decir "Escuchar"
            frase.onend = frase.onerror = () => {
                if (ticket === voz.ticket) { marcarBoton(boton, false); voz.boton = null; }
            };
        }
        speechSynthesis.speak(frase);
    });
}

// el mismo boton empieza y detiene la lectura
function alternarVoz(boton, obtenerTexto) {
    if (voz.boton === boton) detenerVoz();
    else leerEnVoz(obtenerTexto(), boton);
}

// boton del encabezado: leer todas las respuestas automaticamente
function actualizarVozAuto() {
    el.btnVozAuto.setAttribute("aria-pressed", String(estado.leerAuto));
    el.btnVozAuto.textContent = "";
    el.btnVozAuto.append(icono(estado.leerAuto ? "bocina" : "silencio"));
}

if (!voz.soportada) {
    el.btnVozAuto.classList.add("oculto");
} else {
    estado.leerAuto = leerLocal(CLAVE_VOZ_AUTO) === "1";
    actualizarVozAuto();
    el.btnVozAuto.addEventListener("click", () => {
        estado.leerAuto = !estado.leerAuto;
        guardarLocal(CLAVE_VOZ_AUTO, estado.leerAuto ? "1" : "0");
        actualizarVozAuto();
        if (estado.leerAuto) { desbloquearVoz(); avisar("Coni leerá sus respuestas en voz alta."); }
        else { detenerVoz(); avisar("Lectura en voz alta desactivada."); }
    });
}

/* ---------- 6. audios y fotos ---------- */
const grabacion = { grabador: null, flujo: null, trozos: [], inicio: 0, reloj: null, tope: null, cancelado: false };

async function empezarGrabacion() {
    if (estado.ocupado || estado.grabando) return;
    if (estado.servidor && estado.servidor.audio === false) {
        avisar("Los mensajes de voz no están disponibles en este servidor.");
        return;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || !window.MediaRecorder) {
        avisar("Este navegador no permite grabar audio.");
        return;
    }
    if (!window.isSecureContext) {
        avisar("Para usar el micrófono abre la página con https:// (o localhost).");
        return;
    }
    detenerVoz();       // Coni se calla para no grabarse a si misma
    desbloquearVoz();
    let flujo;
    try {
        flujo = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
    } catch (e) {
        avisar(e.name === "NotAllowedError"
            ? "Permite el micrófono en tu navegador para mandar audios."
            : "No encontré un micrófono disponible.");
        return;
    }
    // cada navegador graba en un formato distinto: se elige el que acepte
    const tipo = ["audio/webm;codecs=opus", "audio/mp4", "audio/ogg;codecs=opus", "audio/webm"]
        .find((t) => MediaRecorder.isTypeSupported(t));
    const grabador = tipo ? new MediaRecorder(flujo, { mimeType: tipo }) : new MediaRecorder(flujo);
    Object.assign(grabacion, { grabador, flujo, trozos: [], inicio: Date.now(), cancelado: false });
    grabador.ondataavailable = (e) => { if (e.data && e.data.size) grabacion.trozos.push(e.data); };
    grabador.onstop = alTerminarGrabacion;
    grabador.start();

    estado.grabando = true;
    el.btnMic.classList.add("grabando");
    el.btnMic.setAttribute("aria-label", "Enviar el mensaje de voz");
    el.grabacion.classList.remove("oculto");
    actualizarTiempo();
    grabacion.reloj = setInterval(actualizarTiempo, 250);
    grabacion.tope = setTimeout(() => detenerGrabacion(false), MAX_GRABACION_MS);   // se envia solo a los 60 s
}

function actualizarTiempo() {
    const segundos = Math.floor((Date.now() - grabacion.inicio) / 1000);
    el.tiempo.textContent = Math.floor(segundos / 60) + ":" + String(segundos % 60).padStart(2, "0");
}

function detenerGrabacion(cancelar) {
    if (!estado.grabando || !grabacion.grabador) return;
    grabacion.cancelado = cancelar;
    if (grabacion.grabador.state !== "inactive") grabacion.grabador.stop();   // dispara alTerminarGrabacion
}

// se ejecuta cuando la grabacion ya se cerro
function alTerminarGrabacion() {
    clearInterval(grabacion.reloj);
    clearTimeout(grabacion.tope);
    grabacion.flujo.getTracks().forEach((pista) => pista.stop());   // apaga el micrófono
    estado.grabando = false;
    el.btnMic.classList.remove("grabando");
    el.btnMic.setAttribute("aria-label", "Grabar un mensaje de voz");
    el.grabacion.classList.add("oculto");
    const duracion = Date.now() - grabacion.inicio;
    if (grabacion.cancelado) return;
    if (duracion < 700) { avisar("El audio quedó muy corto. Mantén la grabación un poco más."); return; }
    const blob = new Blob(grabacion.trozos, { type: grabacion.grabador.mimeType || "audio/webm" });
    enviarAudio(blob);
}

// convierte el audio a WAV de 16 000 Hz y un solo canal (lo que entiende el reconocedor de voz)
async function aWav16k(blob) {
    const Contexto = window.AudioContext || window.webkitAudioContext;
    const Fuera = window.OfflineAudioContext || window.webkitOfflineAudioContext;
    const contexto = new Contexto();
    let audio;
    try {
        const datos = await blob.arrayBuffer();
        audio = await new Promise((ok, mal) => contexto.decodeAudioData(datos, ok, mal));
    } finally {
        if (contexto.close) contexto.close();
    }
    const tasa = 16000;
    const fuera = new Fuera(1, Math.max(1, Math.ceil(audio.duration * tasa)), tasa);
    const origen = fuera.createBufferSource();
    origen.buffer = audio;
    origen.connect(fuera.destination);
    origen.start();
    const resultado = await fuera.startRendering();
    return codificarWav(resultado.getChannelData(0), tasa);
}

// arma un archivo .wav: 44 bytes de encabezado + las muestras de 16 bits
function codificarWav(muestras, tasa) {
    const buffer = new ArrayBuffer(44 + muestras.length * 2);
    const vista = new DataView(buffer);
    const texto = (posicion, cadena) => {
        for (let i = 0; i < cadena.length; i++) vista.setUint8(posicion + i, cadena.charCodeAt(i));
    };
    texto(0, "RIFF");
    vista.setUint32(4, 36 + muestras.length * 2, true);
    texto(8, "WAVE");
    texto(12, "fmt ");
    vista.setUint32(16, 16, true);          // tamaño del bloque fmt
    vista.setUint16(20, 1, true);           // 1 = sin compresion (PCM)
    vista.setUint16(22, 1, true);           // 1 canal (mono)
    vista.setUint32(24, tasa, true);
    vista.setUint32(28, tasa * 2, true);    // bytes por segundo
    vista.setUint16(32, 2, true);           // bytes por muestra
    vista.setUint16(34, 16, true);          // bits por muestra
    texto(36, "data");
    vista.setUint32(40, muestras.length * 2, true);
    let posicion = 44;
    for (const muestra of muestras) {
        const m = Math.max(-1, Math.min(1, muestra));
        vista.setInt16(posicion, m < 0 ? m * 0x8000 : m * 0x7fff, true);
        posicion += 2;
    }
    return new Blob([buffer], { type: "audio/wav" });
}

function enviarAudio(blob) {
    const urlAudio = URL.createObjectURL(blob);    // para poder volver a escuchar tu audio
    return turno(
        () => pintarUsuario({ audioUrl: urlAudio }),
        async (transcripcion) => {
            try {
                let wav;
                try { wav = await aWav16k(blob); }
                catch (e) { throw new Error("Este dispositivo no pudo procesar el audio."); }
                const formulario = new FormData();
                formulario.append("audio", wav, "voz.wav");
                if (estado.conversacionId) formulario.append("conversacion_id", estado.conversacionId);
                const datos = await api("/api/audio", { method: "POST", body: formulario });
                transcripcion.textContent = "«" + datos.transcripcion + "»";
                return datos;
            } catch (error) {
                transcripcion.textContent = "No se pudo enviar el audio.";
                throw error;
            }
        });
}

el.btnMic.addEventListener("click", () => {
    if (estado.grabando) detenerGrabacion(false);   // segundo toque: enviar
    else empezarGrabacion();
});
el.grabacionCancelar.addEventListener("click", () => detenerGrabacion(true));

// ----- fotos -----
function ponerImagen(archivo) {
    quitarImagen();
    estado.imagen = { archivo, url: URL.createObjectURL(archivo) };
    el.adjuntoVista.src = estado.imagen.url;
    el.adjunto.classList.remove("oculto");
    el.pregunta.focus();
}

function quitarImagen() {
    el.adjunto.classList.add("oculto");
    el.adjuntoVista.removeAttribute("src");
    estado.imagen = null;   // la direccion temporal sigue viva si ya esta en el chat
}

// reduce la foto antes de subirla: ahorra datos moviles y llega mas rapido
async function reducirImagen(archivo, maximo = 1280) {
    try {
        const url = URL.createObjectURL(archivo);
        const imagen = new Image();
        imagen.src = url;
        await imagen.decode();
        URL.revokeObjectURL(url);
        const escala = Math.min(1, maximo / Math.max(imagen.naturalWidth, imagen.naturalHeight));
        const lienzo = document.createElement("canvas");
        lienzo.width = Math.round(imagen.naturalWidth * escala);
        lienzo.height = Math.round(imagen.naturalHeight * escala);
        lienzo.getContext("2d").drawImage(imagen, 0, 0, lienzo.width, lienzo.height);
        return await new Promise((ok) => lienzo.toBlob((b) => ok(b || archivo), "image/jpeg", 0.85));
    } catch (e) {
        return archivo;   // si algo falla se manda la foto original
    }
}

function enviarImagen(texto) {
    const foto = estado.imagen;
    quitarImagen();
    return turno(
        () => pintarUsuario({ texto, imagenUrl: foto.url }),
        async () => {
            const blob = await reducirImagen(foto.archivo);
            const formulario = new FormData();
            formulario.append("imagen", blob, "foto.jpg");
            formulario.append("pie", texto);
            if (estado.conversacionId) formulario.append("conversacion_id", estado.conversacionId);
            return api("/api/imagen", { method: "POST", body: formulario });
        });
}

el.btnImagen.addEventListener("click", () => {
    if (!estado.ocupado && !estado.grabando) el.archivoImagen.click();
});
el.archivoImagen.addEventListener("change", () => {
    const archivo = el.archivoImagen.files[0];
    el.archivoImagen.value = "";            // permite elegir la misma foto otra vez
    if (!archivo) return;
    if (!archivo.type.startsWith("image/")) { avisar("Elige un archivo de imagen."); return; }
    ponerImagen(archivo);
});
el.adjuntoQuitar.addEventListener("click", quitarImagen);

/* ---------- 7. conversaciones ---------- */
// dibuja los mensajes guardados de una conversacion
function pintarMensajes(mensajes) {
    mensajes.forEach((m, i) => {
        const ultimo = i === mensajes.length - 1;
        if (m.emisor === "usuario") {
            const tipo = (m.extra || {}).tipo;
            pintarUsuario({
                texto: tipo === "audio" ? "🎤 " + m.contenido : m.contenido,
                imagenUrl: tipo === "imagen" ? urlSegura(location.origin + (m.extra.imagen || "")) : null,
                fecha: m.fecha,
            });
        } else {
            pintarConi({ ...m.extra, texto: m.contenido, fecha: m.fecha }, { ultimo });
        }
    });
    bajarChat();
}

async function cargarConversacion(id) {
    const datos = await api("/api/conversaciones/" + id + "/mensajes");
    guardarConversacion(datos.id);
    limpiarChat();
    pintarMensajes(datos.mensajes);
}

async function nuevaConversacion() {
    const datos = await api("/api/conversaciones", { method: "POST" });
    guardarConversacion(datos.id);
    limpiarChat();
    pintarMensajes(datos.mensajes);
}

function abrirPanel() {
    el.velo.classList.remove("oculto");
    el.panel.classList.remove("oculto");
    el.cerrarHistorial.focus();
}
function cerrarPanel() {
    el.velo.classList.add("oculto");
    el.panel.classList.add("oculto");
}

async function mostrarHistorial() {
    abrirPanel();
    el.lista.textContent = "";
    let conversaciones;
    try {
        conversaciones = await api("/api/conversaciones");
    } catch (error) {
        el.lista.append(crear("li", "vacio", error.message));
        return;
    }
    if (!conversaciones.length) {
        el.lista.append(crear("li", "vacio", "Todavía no tienes conversaciones guardadas."));
        return;
    }
    for (const conv of conversaciones) {
        const item = crear("li");
        const abrir = crear("button", "conv" + (conv.id === estado.conversacionId ? " actual" : ""));
        abrir.type = "button";
        const fecha = new Date(conv.fecha_creacion);
        abrir.append(crear("b", null, conv.titulo),
            crear("small", null, isNaN(fecha) ? "" : fecha.toLocaleString("es-MX", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })));
        abrir.addEventListener("click", async () => {
            try { await cargarConversacion(conv.id); cerrarPanel(); }
            catch (error) { avisar(error.message); }
        });
        const borrar = crear("button", "icono oscuro chico");
        borrar.type = "button";
        borrar.setAttribute("aria-label", "Borrar la conversación " + conv.titulo);
        borrar.append(icono("basura"));
        borrar.addEventListener("click", async () => {
            if (!confirm("¿Borrar esta conversación?")) return;
            try {
                await api("/api/conversaciones/" + conv.id, { method: "DELETE" });
                item.remove();
                if (conv.id === estado.conversacionId) { await nuevaConversacion(); cerrarPanel(); }
            } catch (error) { avisar(error.message); }
        });
        item.append(abrir, borrar);
        el.lista.append(item);
    }
}

el.btnHistorial.addEventListener("click", mostrarHistorial);
el.cerrarHistorial.addEventListener("click", cerrarPanel);
el.velo.addEventListener("click", cerrarPanel);
document.addEventListener("keydown", (e) => { if (e.key === "Escape") cerrarPanel(); });
el.btnNueva.addEventListener("click", async () => {
    if (estado.ocupado || estado.grabando) return;
    try { await nuevaConversacion(); } catch (error) { avisar(error.message); }
});

/* ---------- 8. app instalable (PWA) y arranque ---------- */
// el service worker permite abrir la app aunque no haya internet
if ("serviceWorker" in navigator) {
    window.addEventListener("load", () => {
        navigator.serviceWorker.register("/sw.js").catch(() => { /* sin SW sigue funcionando como pagina */ });
    });
}

// Android y Chrome/Edge de computadora avisan cuando se puede instalar
let eventoInstalar = null;
window.addEventListener("beforeinstallprompt", (evento) => {
    evento.preventDefault();             // guardamos el aviso para usarlo con nuestro boton
    eventoInstalar = evento;
    el.btnInstalar.classList.remove("oculto");
});
window.addEventListener("appinstalled", () => {
    eventoInstalar = null;
    el.btnInstalar.classList.add("oculto");
    avisar("¡Coni quedó instalada!");
});

const esIOS = /iphone|ipad|ipod/i.test(navigator.userAgent)
    || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);   // iPad con Safari de escritorio
const yaInstalada = window.matchMedia("(display-mode: standalone)").matches || navigator.standalone === true;
if (esIOS && !yaInstalada) el.btnInstalar.classList.remove("oculto");   // iPhone no avisa solo

el.btnInstalar.addEventListener("click", async () => {
    if (eventoInstalar) {
        eventoInstalar.prompt();
        await eventoInstalar.userChoice;
        eventoInstalar = null;
        el.btnInstalar.classList.add("oculto");
    } else {
        el.avisoIos.classList.remove("oculto");
    }
});
el.cerrarAviso.addEventListener("click", () => el.avisoIos.classList.add("oculto"));

window.addEventListener("offline", () => avisar("Sin conexión. Cuando vuelva tu internet podrás seguir."));

// iPhone: cuando sale el teclado la pantalla visible se hace mas chica; se ajusta el alto
if (window.visualViewport) {
    const ajustar = () => {
        if (visualViewport.scale > 1.01) return;         // si hizo zoom con los dedos no se toca
        document.documentElement.style.setProperty("--alto", visualViewport.height + "px");
        window.scrollTo(0, 0);
        bajarChat();
    };
    visualViewport.addEventListener("resize", ajustar);
    ajustar();
}

// arranque: vuelve a la ultima conversacion o crea una nueva
async function iniciar() {
    api("/api/estado").then((datos) => { estado.servidor = datos; }).catch(() => { /* sin conexion */ });
    const guardada = Number(leerLocal(CLAVE_CONVERSACION)) || null;
    if (guardada) {
        try { await cargarConversacion(guardada); return; }
        catch (e) { /* ya no existe o no hay internet: se intenta crear una nueva */ }
    }
    try {
        await nuevaConversacion();
    } catch (e) {
        pintarConi({ texto: "¡Hola! Soy Coni. Ahora mismo no tengo conexión, pero en cuanto vuelvas a estar en línea podremos platicar." });
    }
}
iniciar();
