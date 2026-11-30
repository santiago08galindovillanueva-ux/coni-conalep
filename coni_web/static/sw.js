/* =====================================================================
   sw.js: el "service worker" de la app instalable.
   Guarda en el telefono lo basico (pagina, estilos, scripts, avatar) para
   que Coni abra al instante y se vea aunque no haya internet.
   Los chats y las fotos NUNCA se guardan aqui (siempre van al servidor).
   ===================================================================== */

// si cambias style.css o script.js, sube el numero para que todos se actualicen
const VERSION = "coni-v1";
const BASICOS = [
    "/",
    "/static/style.css",
    "/static/script.js",
    "/static/avatar_conalep.png",
    "/static/icons/icon-192.png",
    "/manifest.webmanifest",
];

// al instalarse: descarga y guarda los archivos basicos
self.addEventListener("install", (evento) => {
    evento.waitUntil(
        caches.open(VERSION)
            .then((cache) => cache.addAll(BASICOS))
            .then(() => self.skipWaiting())     // se activa sin esperar
    );
});

// al activarse: borra las versiones viejas guardadas
self.addEventListener("activate", (evento) => {
    evento.waitUntil(
        caches.keys()
            .then((claves) => Promise.all(
                claves.filter((c) => c !== VERSION).map((c) => caches.delete(c))))
            .then(() => self.clients.claim())
    );
});

function guardar(peticion, respuesta) {
    return caches.open(VERSION).then((cache) => cache.put(peticion, respuesta));
}

self.addEventListener("fetch", (evento) => {
    const peticion = evento.request;
    const url = new URL(peticion.url);
    if (peticion.method !== "GET" || url.origin !== self.location.origin) return;
    // la API y las fotos no se tocan: nunca se guardan chats en el telefono
    if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/media/")) return;

    // al abrir la pagina: primero internet; si no hay, la copia guardada
    if (peticion.mode === "navigate") {
        evento.respondWith(
            fetch(peticion)
                .then((respuesta) => { guardar("/", respuesta.clone()); return respuesta; })
                .catch(() => caches.match("/"))
        );
        return;
    }

    // archivos (css, js, imagenes): salen al instante de la copia guardada
    // y en segundo plano se actualizan para la proxima vez
    evento.respondWith(
        caches.match(peticion).then((guardada) => {
            const internet = fetch(peticion)
                .then((respuesta) => {
                    if (respuesta.ok) guardar(peticion, respuesta.clone());
                    return respuesta;
                })
                .catch(() => guardada);
            return guardada || internet;
        })
    );
});
