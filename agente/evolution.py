"""Cliente HTTP para Evolution API v2 (solo stdlib).

Los payloads siguen la documentación pública de Evolution API v2
(POST /message/sendText/{instance}, /webhook/set|find/{instance},
/chat/findMessages|findChats/{instance}, GET /instance/connectionState/{instance}),
pero NO se pudieron verificar contra la instancia real desde esta máquina.
Por eso todo parseo de respuestas es tolerante y los errores nunca lanzan
excepción: devuelven (ok=False, detalle) y quedan en el log.
"""
from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

from .config import Config

log = logging.getLogger(__name__)


class ClienteEvolution:
    def __init__(self, config: Config, transporte=None) -> None:
        self.base = config.evolution_api_url
        self.clave = config.evolution_api_key
        self.instancia = config.evolution_instance
        self.timeout = config.timeout_http_seg
        self._transporte = transporte  # inyectable en tests

    # ---------- HTTP base ----------

    def _llamar(self, metodo: str, path: str, payload: dict | None = None) -> tuple[bool, int, dict | list | None]:
        if not self.base or not self.clave:
            return False, 0, {"error": "EVOLUTION_API_URL/EVOLUTION_API_KEY no configuradas"}
        if self._transporte is not None:
            return self._transporte(metodo, path, payload)
        url = f"{self.base}{path}"
        cuerpo = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = urllib.request.Request(
            url,
            data=cuerpo,
            method=metodo,
            headers={
                "Content-Type": "application/json",
                "apikey": self.clave,
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                datos = resp.read().decode("utf-8", errors="replace")
                return True, resp.status, _json_o_none(datos)
        except urllib.error.HTTPError as e:
            detalle = e.read().decode("utf-8", errors="replace")[:500]
            log.error("Evolution %s %s -> HTTP %s: %s", metodo, path, e.code, detalle)
            return False, e.code, {"error": detalle}
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            log.error("Evolution %s %s -> error de red: %s", metodo, path, e)
            return False, 0, {"error": str(e)}

    # ---------- envío ----------

    def enviar_texto(self, numero: str, texto: str) -> tuple[bool, str | None]:
        """Devuelve (ok, evolution_id)."""
        ok, status, datos = self._llamar(
            "POST",
            f"/message/sendText/{self.instancia}",
            {"number": numero, "text": texto},
        )
        if not ok or not (200 <= status < 300):
            return False, None
        evo_id = None
        if isinstance(datos, dict):
            key = datos.get("key")
            if isinstance(key, dict):
                evo_id = key.get("id")
            evo_id = evo_id or datos.get("id") or datos.get("messageId")
        return True, evo_id

    # ---------- sonda / verificación ----------

    def estado_conexion(self) -> tuple[bool, str]:
        ok, status, datos = self._llamar(
            "GET", f"/instance/connectionState/{self.instancia}"
        )
        if not ok:
            return False, f"sin respuesta ({status})"
        estado = "desconocido"
        if isinstance(datos, dict):
            inst = datos.get("instance")
            if isinstance(inst, dict):
                estado = str(inst.get("state") or inst.get("status") or estado)
            estado = str(datos.get("state") or datos.get("status") or estado)
        return True, estado

    def webhook_actual(self) -> tuple[bool, dict | None]:
        ok, status, datos = self._llamar("GET", f"/webhook/find/{self.instancia}")
        if not ok or not isinstance(datos, dict):
            return False, None
        return True, datos

    def configurar_webhook(self, url_publica: str) -> tuple[bool, str]:
        """Solo se llama si AUTO_CONFIGURAR_WEBHOOK=true (opt-in explícito)."""
        ok, status, _ = self._llamar(
            "POST",
            f"/webhook/set/{self.instancia}",
            {
                "enabled": True,
                "url": url_publica,
                "webhookByEvents": False,
                "webhookBase64": False,
                "events": ["MESSAGES_UPSERT"],
            },
        )
        return ok, f"HTTP {status}"

    # ---------- polling ----------

    def buscar_chats(self) -> tuple[bool, list[str]]:
        """Lista de remoteJid conocidos por la instancia."""
        ok, status, datos = self._llamar(
            "POST", f"/chat/findChats/{self.instancia}", {"where": {}}
        )
        if not ok:
            return False, []
        chats: list = []
        if isinstance(datos, list):
            chats = datos
        elif isinstance(datos, dict):
            for clave in ("chats", "records", "data"):
                if isinstance(datos.get(clave), list):
                    chats = datos[clave]
                    break
        jids: list[str] = []
        for c in chats:
            if not isinstance(c, dict):
                continue
            jid = c.get("remoteJid") or c.get("id") or ""
            if isinstance(jid, str) and jid.endswith("@s.whatsapp.net"):
                jids.append(jid)
        return True, jids

    def buscar_mensajes(self, remote_jid: str, limite: int = 50) -> tuple[bool, list[dict]]:
        """Mensajes de un chat; devuelve dicts con id/fromMe/texto/timestamp."""
        ok, status, datos = self._llamar(
            "POST",
            f"/chat/findMessages/{self.instancia}",
            {"where": {"key": {"remoteJid": remote_jid}}, "limit": limite},
        )
        if not ok:
            return False, []
        crudos: list = []
        if isinstance(datos, list):
            crudos = datos
        elif isinstance(datos, dict):
            msgs = datos.get("messages")
            if isinstance(msgs, dict):
                crudos = msgs.get("records") or msgs.get("messages") or []
            elif isinstance(msgs, list):
                crudos = msgs
            elif isinstance(datos.get("records"), list):
                crudos = datos["records"]
        salida: list[dict] = []
        for m in crudos:
            if not isinstance(m, dict):
                continue
            key = m.get("key") or {}
            salida.append(
                {
                    "id": key.get("id") or m.get("id"),
                    "fromMe": bool(key.get("fromMe")),
                    "remoteJid": key.get("remoteJid") or remote_jid,
                    "timestamp": _a_entero(m.get("messageTimestamp") or m.get("timestamp")),
                    "texto": extraer_texto(m.get("message") or {}),
                    "tipo": tipo_mensaje(m.get("message") or {}),
                }
            )
        return True, salida


def _json_o_none(texto: str):
    try:
        return json.loads(texto)
    except (json.JSONDecodeError, ValueError):
        return None


def _a_entero(valor) -> int:
    try:
        return int(valor)
    except (TypeError, ValueError):
        return 0


_TIPOS_NO_TEXTO = (
    "audioMessage", "imageMessage", "videoMessage", "documentMessage",
    "stickerMessage", "locationMessage", "contactMessage", "ptvMessage",
)


def tipo_mensaje(message: dict) -> str:
    if not isinstance(message, dict) or not message:
        return "desconocido"
    if extraer_texto(message):
        return "texto"
    for clave in message:
        if clave in _TIPOS_NO_TEXTO:
            return "no_texto"
    if any(k in message for k in ("ephemeralMessage", "viewOnceMessage", "viewOnceMessageV2")):
        return tipo_mensaje(_desenvolver(message))
    return "desconocido"


def _desenvolver(message: dict) -> dict:
    for clave in ("ephemeralMessage", "viewOnceMessage", "viewOnceMessageV2", "documentWithCaptionMessage"):
        sub = message.get(clave)
        if isinstance(sub, dict) and isinstance(sub.get("message"), dict):
            return sub["message"]
    return message


def extraer_texto(message: dict) -> str:
    """Saca el texto de un mensaje de Evolution/WhatsApp, tolerante a variantes."""
    if not isinstance(message, dict):
        return ""
    if isinstance(message.get("conversation"), str):
        return message["conversation"]
    ext = message.get("extendedTextMessage")
    if isinstance(ext, dict) and isinstance(ext.get("text"), str):
        return ext["text"]
    botones = message.get("buttonsResponseMessage")
    if isinstance(botones, dict):
        return botones.get("selectedDisplayText") or botones.get("selectedButtonId") or ""
    lista = message.get("listResponseMessage")
    if isinstance(lista, dict):
        return lista.get("title") or lista.get("selectedRowId") or ""
    plantilla = message.get("templateButtonReplyMessage")
    if isinstance(plantilla, dict):
        return plantilla.get("selectedDisplayText") or plantilla.get("selectedId") or ""
    interno = _desenvolver(message)
    if interno is not message:
        return extraer_texto(interno)
    return ""
