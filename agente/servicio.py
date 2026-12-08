"""Orquestador: une recepción, base de datos, cerebro y despachador."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .cerebro import Cerebro
from .config import Config
from .db import BaseConversaciones, BaseProspectos
from .despachador import Despachador
from .equipo import LINEA_MODO_EQUIPO, es_del_equipo
from .telefonos import es_numero_valido, numero_para_envio
from .telegram import ClienteTelegram, formatear_escalada

log = logging.getLogger(__name__)


@dataclass
class Entrante:
    telefono: str
    texto: str
    evolution_id: str | None = None
    nombre: str | None = None
    tipo: str = "texto"  # texto | no_texto


class AgenteVentas:
    def __init__(
        self,
        config: Config,
        prospectos: BaseProspectos,
        conversaciones: BaseConversaciones,
        cerebro: Cerebro,
        despachador: Despachador,
        telegram: ClienteTelegram | None = None,
    ) -> None:
        self.config = config
        self.prospectos = prospectos
        self.conversaciones = conversaciones
        self.cerebro = cerebro
        self.despachador = despachador
        self.telegram = telegram

    def procesar_entrante(self, entrante: Entrante) -> list[str]:
        """Procesa un mensaje entrante. Devuelve las respuestas generadas."""
        telefono = numero_para_envio(entrante.telefono)
        if not es_numero_valido(telefono):
            log.warning("Número inválido, se ignora: %r", entrante.telefono)
            return []

        # Números del equipo: NUNCA flujo comercial ni escalada a Telegram.
        if es_del_equipo(telefono, self.config.numeros_equipo()):
            return self._procesar_equipo(telefono, entrante)

        prospecto = self._buscar_prospecto(telefono)
        conv = self.conversaciones.obtener_o_crear(telefono, prospecto)
        self._precargar_ficha(conv, prospecto)

        if not self.conversaciones.registrar_entrante(
            conv["id"], entrante.texto, entrante.evolution_id
        ):
            log.info("Mensaje duplicado %s; se ignora.", entrante.evolution_id)
            return []

        if conv.get("no_contactar"):
            log.info("%s pidió no ser contactado; no se responde.", telefono)
            self.conversaciones.registrar_evento(conv["id"], "mensaje_de_no_contactar", entrante.texto[:200])
            return []

        log.info("[ENTRANTE %s] %s", telefono, entrante.texto.replace("\n", " / "))
        historial = self.conversaciones.historial(conv["id"])[-12:]
        resultado = self.cerebro.responder(conv, entrante.texto, entrante.tipo, historial)

        for respuesta in resultado.respuestas:
            estado_envio, evo_id = self.despachador.enviar(telefono, respuesta)
            self.conversaciones.registrar_saliente(conv["id"], respuesta, estado_envio, evo_id)

        self.conversaciones.guardar_resultado(
            conv["id"],
            estado=resultado.estado,
            datos=resultado.datos,
            intercambios_sin_avance=resultado.intercambios_sin_avance,
            escalada=resultado.escalada,
            motivo_escala=resultado.motivo_escala,
            no_contactar=resultado.no_contactar,
        )
        for evento in resultado.eventos:
            self.conversaciones.registrar_evento(conv["id"], evento)

        if resultado.escalada:
            self._alertar_don_ro(telefono, conv.get("nombre"), resultado)
        return resultado.respuestas

    def _procesar_equipo(self, telefono: str, entrante: Entrante) -> list[str]:
        """Mensaje de un número interno: se registra y se contesta solo si
        empieza con '#'. Jamás entra al flujo comercial ni escala."""
        log.info("[EQUIPO %s] %s", telefono, entrante.texto.replace("\n", " / "))
        if entrante.evolution_id:
            if self.conversaciones.ya_visto(entrante.evolution_id):
                return []
            self.conversaciones.marcar_visto(entrante.evolution_id)
        self.conversaciones.registrar_evento(None, "mensaje_equipo", entrante.texto[:200])
        if entrante.texto.strip().startswith("#"):
            estado_envio, _ = self.despachador.enviar(telefono, LINEA_MODO_EQUIPO)
            self.conversaciones.registrar_evento(
                None, "respuesta_equipo", f"{estado_envio}: {LINEA_MODO_EQUIPO}"
            )
            return [LINEA_MODO_EQUIPO]
        return []

    def _buscar_prospecto(self, telefono: str) -> dict | None:
        try:
            return self.prospectos.buscar_por_telefono(telefono)
        except Exception as e:  # la lectura nunca debe botar el servicio
            log.error("Error leyendo prospectos.db: %s", e)
            return None

    @staticmethod
    def _precargar_ficha(conv: dict, prospecto: dict | None) -> None:
        """Copia la ficha del prospecto a los datos de la conversación, sin
        pisar lo que ya se haya capturado. Así el agente reconoce a quién le
        habla (nombre del local, comuna, tipo, sistema actual) y no vuelve a
        preguntar lo que ya consta."""
        datos = conv.setdefault("datos", {})
        prospecto = prospecto or {}
        mapeo = {
            "local": prospecto.get("nombre") or conv.get("nombre"),
            "comuna": prospecto.get("comuna"),
            "tipo": prospecto.get("tipo"),
            "sistema_actual": prospecto.get("sistema"),
        }
        for clave, valor in mapeo.items():
            if valor and not datos.get(clave):
                datos[clave] = valor

    def _alertar_don_ro(self, telefono: str, nombre: str | None, resultado) -> None:
        datos = resultado.datos or {}
        resumen = (
            f"{datetime.now().isoformat(timespec='seconds')} | ESCALAR A DON RO | "
            f"{telefono} | {nombre or 'sin nombre'} | motivo: {resultado.motivo_escala} | "
            f"local={datos.get('local','?')} tipo={datos.get('tipo','?')} "
            f"comuna={datos.get('comuna','?')} locales={datos.get('locales','?')} "
            f"sistema={datos.get('sistema_actual','?')} boleta={datos.get('boleta','?')} "
            f"dato={datos.get('dato_contacto','-')}"
        )
        log.warning("*** %s", resumen)
        try:
            ruta = Path(self.config.alertas_path)
            ruta.parent.mkdir(parents=True, exist_ok=True)
            with ruta.open("a", encoding="utf-8") as f:
                f.write(resumen + "\n")
        except OSError as e:
            log.error("No pude escribir el archivo de alertas: %s", e)
        if (
            self.telegram is not None
            and self.config.telegram_alertas
            and self.config.modo_envio != "apagado"
        ):
            self.telegram.enviar(
                formatear_escalada(
                    telefono, nombre, resultado.motivo_escala, resultado.datos
                )
            )
