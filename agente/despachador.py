"""Despachador de mensajes salientes con seguro de tres posiciones.

- apagado: NUNCA se llama a Evolution. El mensaje queda registrado como
  'simulado' y se ve en el log. Es el default.
- prueba: solo se envía de verdad si el destinatario es NUMERO_PRUEBA.
- real: se envía a cualquier destinatario (requiere configuración explícita).
"""
from __future__ import annotations

import logging

from .config import Config
from .evolution import ClienteEvolution
from .telefonos import mismo_numero, numero_para_envio

log = logging.getLogger(__name__)


class Despachador:
    def __init__(self, config: Config, cliente: ClienteEvolution) -> None:
        self.modo = config.modo_envio
        self.numero_prueba = config.numero_prueba
        self.cliente = cliente

    def enviar(self, telefono: str, texto: str) -> tuple[str, str | None]:
        """Devuelve (estado_envio, evolution_id): enviado|simulado|error."""
        if self.modo == "apagado":
            log.info("[SIMULADO -> %s] %s", telefono, texto.replace("\n", " / "))
            return "simulado", None
        if not (self.cliente.base and self.cliente.clave):
            log.warning(
                "Sin EVOLUTION_API_URL/KEY: envío a %s queda solo simulado.",
                telefono,
            )
            return "simulado", None
        if self.modo == "prueba" and not mismo_numero(telefono, self.numero_prueba):
            log.warning(
                "MODO_ENVIO=prueba: %s no es NUMERO_PRUEBA; mensaje solo simulado.",
                telefono,
            )
            return "simulado", None
        numero = numero_para_envio(telefono)
        ok, evo_id = self.cliente.enviar_texto(numero, texto)
        if ok:
            log.info("[ENVIADO -> %s] %s", numero, texto.replace("\n", " / "))
            return "enviado", evo_id
        log.error("Falló envío a %s; queda registrado como error.", numero)
        return "error", None
