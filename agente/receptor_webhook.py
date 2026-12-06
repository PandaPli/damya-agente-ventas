"""Receptor webhook: recibe eventos de Evolution API por HTTP POST.

Evolution API v2 envía eventos MESSAGES_UPSERT con estructura
{"event": "messages.upsert", "instance": "...", "data": {...}} donde data
puede ser dict o lista. El parser es tolerante a variantes de mayúsculas,
listas y mensajes anidados (ephemeral/viewOnce). NO verificado contra la
instancia real: cualquier variante queda en el log para ajuste.
"""
from __future__ import annotations

import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .evolution import extraer_texto, tipo_mensaje
from .servicio import AgenteVentas, Entrante
from .telefonos import jid_a_numero

log = logging.getLogger(__name__)

_EVENTOS_MENSAJE = {"messages.upsert", "messages_upsert", "messages-upsert"}
_MAX_CUERPO = 1_000_000


def extraer_entrantes(payload: dict) -> list[Entrante]:
    """Convierte un payload de webhook en mensajes entrantes procesables."""
    if not isinstance(payload, dict):
        return []
    evento = str(payload.get("event") or "").lower()
    datos = payload.get("data")
    items = datos if isinstance(datos, list) else [datos]
    entrantes: list[Entrante] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        if evento and evento not in _EVENTOS_MENSAJE and "key" not in item:
            continue
        key = item.get("key")
        if not isinstance(key, dict):
            continue
        if key.get("fromMe"):
            continue
        numero = jid_a_numero(key.get("remoteJid"))
        if not numero:
            log.info("JID no soportado (grupo/broadcast/lid): %r", key.get("remoteJid"))
            continue
        message = item.get("message") or {}
        texto = extraer_texto(message)
        tipo = tipo_mensaje(message) if not texto else "texto"
        entrantes.append(
            Entrante(
                telefono=numero,
                texto=texto or f"[mensaje {tipo}]",
                evolution_id=key.get("id"),
                nombre=item.get("pushName"),
                tipo="no_texto" if tipo != "texto" else "texto",
            )
        )
    return entrantes


class _Handler(BaseHTTPRequestHandler):
    agente: AgenteVentas = None  # se inyecta al crear el servidor
    ruta: str = "/webhook"

    def do_POST(self) -> None:  # noqa: N802 (nombre impuesto por http.server)
        if not self.path.startswith(self.ruta):
            self._responder(404, {"ok": False, "error": "ruta desconocida"})
            return
        try:
            largo = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            largo = 0
        if largo <= 0 or largo > _MAX_CUERPO:
            self._responder(400, {"ok": False, "error": "cuerpo inválido"})
            return
        crudo = self.rfile.read(largo)
        try:
            payload = json.loads(crudo.decode("utf-8", errors="replace"))
        except json.JSONDecodeError:
            self._responder(400, {"ok": False, "error": "JSON inválido"})
            return
        try:
            entrantes = extraer_entrantes(payload)
            for e in entrantes:
                self.agente.procesar_entrante(e)
            self._responder(200, {"ok": True, "procesados": len(entrantes)})
        except Exception as e:  # nunca devolver 500: Evolution reintentaría en bucle
            log.exception("Error procesando webhook: %s", e)
            self._responder(200, {"ok": True, "procesados": 0, "error_interno": str(e)})

    def do_GET(self) -> None:  # noqa: N802
        if self.path.rstrip("/").endswith("salud"):
            self._responder(200, {"ok": True, "servicio": "agente-ventas-damya"})
        else:
            self._responder(404, {"ok": False})

    def _responder(self, codigo: int, cuerpo: dict) -> None:
        datos = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def log_message(self, fmt: str, *args) -> None:
        log.debug("HTTP %s - %s", self.address_string(), fmt % args)


def crear_servidor(agente: AgenteVentas, puerto: int, ruta: str = "/webhook") -> ThreadingHTTPServer:
    handler = type("HandlerAgente", (_Handler,), {"agente": agente, "ruta": ruta})
    servidor = ThreadingHTTPServer(("0.0.0.0", puerto), handler)
    log.info("Webhook escuchando en 0.0.0.0:%s%s", puerto, ruta)
    return servidor
