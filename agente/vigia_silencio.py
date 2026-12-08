"""Vigía de silencio: avisa por Telegram si el agente se queda sordo.

Con MODO_ENVIO=real, si pasan VIGIA_SILENCIO_HORAS (default 12) sin mensajes
entrantes —o nunca ha llegado ninguno— manda UN aviso a Telegram:

    «Sin mensajes entrantes desde hace 12 h — revisar webhook»

Sin repetir: máximo un aviso por período (la marca queda en la tabla
eventos, así un reinicio del servicio no reenvía). Se apaga con
VIGIA_SILENCIO=false. Solo corre cuando main lo habilita (modo real +
Telegram configurado + vigía activa).
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime, timedelta

from .db import BaseConversaciones
from .telegram import ClienteTelegram

log = logging.getLogger(__name__)

EVENTO_ALERTA = "alerta_silencio"


def _mensaje(horas: int) -> str:
    return f"Sin mensajes entrantes desde hace {horas} h — revisar webhook"


class VigiaSilencio:
    def __init__(
        self,
        conversaciones: BaseConversaciones,
        telegram: ClienteTelegram,
        horas: int = 12,
        intervalo_min: int = 15,
    ) -> None:
        self.conversaciones = conversaciones
        self.telegram = telegram
        self.horas = horas
        self.intervalo_min = max(1, intervalo_min)
        self._detener = threading.Event()

    def detener(self) -> None:
        self._detener.set()

    def correr(self) -> None:
        log.info(
            "Vigía de silencio activa: avisa si pasan %s h sin entrantes "
            "(revisa cada %s min).",
            self.horas, self.intervalo_min,
        )
        while not self._detener.is_set():
            try:
                self.revisar_ahora()
            except Exception as e:
                log.exception("Error en vigía de silencio: %s", e)
            self._detener.wait(self.intervalo_min * 60)

    def correr_en_segundo_plano(self) -> threading.Thread:
        hilo = threading.Thread(target=self.correr, name="vigia-silencio", daemon=True)
        hilo.start()
        return hilo

    def revisar_ahora(self, ahora: datetime | None = None) -> bool:
        """Una pasada. Devuelve True si mandó la alerta."""
        ahora = ahora or datetime.now()
        ultimo = self.conversaciones.ultimo_entrante()
        if ultimo:
            try:
                ultimo_dt = datetime.fromisoformat(ultimo)
            except ValueError:
                log.error("Fecha de último entrante ilegible: %r", ultimo)
                return False
            if ahora - ultimo_dt < timedelta(hours=self.horas):
                return False  # hay actividad reciente: no está sordo
        # Sin entrantes nunca, o el último es más viejo que el umbral.
        ultima_alerta = self.conversaciones.ultimo_evento(EVENTO_ALERTA)
        if ultima_alerta:
            try:
                alerta_dt = datetime.fromisoformat(ultima_alerta)
                if ahora - alerta_dt < timedelta(hours=self.horas):
                    return False  # ya se avisó dentro del período
            except ValueError:
                pass
        texto = _mensaje(self.horas)
        if not self.telegram.enviar(texto):
            log.error("Vigía: no se pudo enviar la alerta de silencio.")
            return False
        self.conversaciones.registrar_evento(None, EVENTO_ALERTA, texto)
        log.warning("Vigía: %s", texto)
        return True
