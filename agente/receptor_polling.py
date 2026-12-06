"""Receptor por polling: consulta periódicamente mensajes a Evolution API.

Salvaguarda crítica: la primera vez que se lee un chat se marcan todos sus
mensajes como "ya vistos" SIN responder (línea base). Así el agente jamás
responde mensajes antiguos ni inicia conversaciones: solo contesta lo que
llega después del arranque.
"""
from __future__ import annotations

import logging
import threading
import time

from .evolution import ClienteEvolution
from .servicio import AgenteVentas, Entrante
from .telefonos import jid_a_numero

log = logging.getLogger(__name__)


class ReceptorPolling:
    def __init__(
        self,
        agente: AgenteVentas,
        cliente: ClienteEvolution,
        intervalo_seg: int = 30,
    ) -> None:
        self.agente = agente
        self.cliente = cliente
        self.intervalo = max(5, intervalo_seg)
        self._detener = threading.Event()
        self._linea_base_lista = False

    def detener(self) -> None:
        self._detener.set()

    def correr(self) -> None:
        log.info("Polling activo: revisando cada %s s.", self.intervalo)
        while not self._detener.is_set():
            try:
                self._ciclo()
            except Exception as e:
                log.exception("Error en ciclo de polling: %s", e)
            self._detener.wait(self.intervalo)

    def correr_en_segundo_plano(self) -> threading.Thread:
        hilo = threading.Thread(target=self.correr, name="polling", daemon=True)
        hilo.start()
        return hilo

    def _ciclo(self) -> None:
        ok, jids = self.cliente.buscar_chats()
        if not ok:
            log.warning("No pude listar chats; reintento en %s s.", self.intervalo)
            return
        for jid in jids:
            if self._detener.is_set():
                return
            self._revisar_chat(jid)
        self._linea_base_lista = True

    def _revisar_chat(self, jid: str) -> None:
        ok, mensajes = self.cliente.buscar_mensajes(jid)
        if not ok:
            return
        nuevos: list[dict] = []
        for m in mensajes:
            mid = m.get("id")
            if not mid:
                continue
            if self.agente.conversaciones.ya_visto(mid):
                continue
            self.agente.conversaciones.marcar_visto(mid)
            if m.get("fromMe"):
                continue
            nuevos.append(m)
        if not self._linea_base_lista:
            # Primera pasada: todo queda como visto y no se responde nada.
            if nuevos:
                log.info(
                    "Línea base chat %s: %s mensajes históricos marcados sin responder.",
                    jid, len(nuevos),
                )
            return
        nuevos.sort(key=lambda m: m.get("timestamp") or 0)
        for m in nuevos:
            numero = jid_a_numero(m.get("remoteJid"))
            if not numero:
                continue
            tipo = m.get("tipo") or "texto"
            self.agente.procesar_entrante(
                Entrante(
                    telefono=numero,
                    texto=m.get("texto") or f"[mensaje {tipo}]",
                    evolution_id=m.get("id"),
                    tipo="texto" if tipo == "texto" else "no_texto",
                )
            )

    def sonda_inicial(self) -> str:
        """Verificación de arranque: conectividad y estado de la instancia."""
        ok, estado = self.cliente.estado_conexion()
        if not ok:
            return f"instancia NO responde ({estado})"
        return f"instancia responde; estado de conexión: {estado}"
