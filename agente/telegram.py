"""Alertas a Don Ro por Telegram (bot @sstteban_bot).

El servicio llama directo a api.telegram.org con urllib (stdlib), sin
librerías extra. Credenciales: TELEGRAM_BOT_TOKEN y TELEGRAM_OWNER_ID
(en producción viven en /opt/hermes/home/.env).

Nunca lanza excepción: si Telegram falla, la escalada igual queda en
data/alertas.log y en el log del servicio.
"""
from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

log = logging.getLogger(__name__)


class ClienteTelegram:
    def __init__(self, token: str, chat_id: str, timeout_seg: int = 10,
                 transporte=None) -> None:
        self.token = token
        self.chat_id = chat_id
        self.timeout = timeout_seg
        self._transporte = transporte  # inyectable en tests

    @property
    def configurado(self) -> bool:
        return bool(self.token and self.chat_id)

    def enviar(self, texto: str) -> bool:
        """Envía el mensaje. Devuelve True si salió; jamás lanza excepción."""
        if not self.configurado:
            log.info("Telegram no configurado; alerta solo en alertas.log.")
            return False
        if self._transporte is not None:
            ok, detalle = self._transporte(self.token, self.chat_id, texto)
        else:
            ok, detalle = self._enviar_real(texto)
        if not ok:
            log.error("Falló alerta Telegram (%s); queda en alertas.log.", detalle)
        return ok

    def _enviar_real(self, texto: str) -> tuple[bool, str]:
        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        cuerpo = json.dumps(
            {
                "chat_id": self.chat_id,
                "text": texto,
                "disable_web_page_preview": True,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            url, data=cuerpo, method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                datos = resp.read().decode("utf-8", errors="replace")
                ok = False
                try:
                    ok = bool(json.loads(datos).get("ok"))
                except (json.JSONDecodeError, AttributeError):
                    pass
                return ok, f"HTTP {resp.status}"
        except urllib.error.HTTPError as e:
            return False, f"HTTP {e.code}: {e.read().decode('utf-8', errors='replace')[:200]}"
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            return False, str(e)


def formatear_escalada(telefono: str, nombre: str | None, motivo: str | None,
                       datos: dict) -> str:
    """Texto de la alerta para Don Ro: resumen y número (regla 7 del brief)."""
    datos = datos or {}
    lineas = [
        "ESCALADA DämYa — contactar a este número:",
        f"Número: {telefono}" + (f" ({nombre})" if nombre else ""),
        f"Motivo: {motivo or 'sin motivo'}",
    ]
    ficha = []
    for etiqueta, clave in (
        ("local", "local"), ("tipo", "tipo"), ("comuna", "comuna"),
        ("locales", "locales"), ("sistema actual", "sistema_actual"),
        ("boleta", "boleta"),
    ):
        if datos.get(clave):
            ficha.append(f"{etiqueta}: {datos[clave]}")
    if ficha:
        lineas.append("Ficha: " + " · ".join(ficha))
    if datos.get("dato_contacto"):
        lineas.append(f"Dato de contacto: {datos['dato_contacto']}")
    lineas.append("La conversación quedó en silencio; continúa un humano.")
    return "\n".join(lineas)
