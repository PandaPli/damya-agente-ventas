"""Configuración del agente, todo por variables de entorno.

Nada sensible va en el código. El modo de envío por defecto es APAGADO:
sin configuración extra, el agente jamás manda un mensaje real.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

VERDADEROS = {"1", "true", "si", "sí", "yes", "on"}
MODO_ENVIO_VALIDOS = ("apagado", "prueba", "real")
MODO_RECEPCION_VALIDOS = ("auto", "webhook", "polling")


def _bool(valor: str | None, defecto: bool = False) -> bool:
    if valor is None:
        return defecto
    return valor.strip().lower() in VERDADEROS


def _int(valor: str | None, defecto: int) -> int:
    try:
        return int(str(valor).strip())
    except (TypeError, ValueError):
        return defecto


@dataclass(frozen=True)
class Config:
    # Conexión Evolution API
    evolution_api_url: str = ""
    evolution_api_key: str = ""
    evolution_instance: str = "damya-ventas"
    timeout_http_seg: int = 15

    # Seguridad de envío: apagado | prueba (default, solo NUMERO_PRUEBA) | real
    modo_envio: str = "prueba"
    numero_prueba: str = "56944277770"  # NETAA, número de prueba del brief

    # Recepción de mensajes: auto | webhook | polling
    modo_recepcion: str = "auto"
    puerto_webhook: int = 8000
    ruta_webhook: str = "/webhook"
    webhook_public_url: str = ""
    auto_configurar_webhook: bool = False
    polling_intervalo_seg: int = 30

    # Datos
    prospectos_db: str = "data/prospectos.db"
    conversaciones_db: str = "data/conversaciones.db"
    prospectos_columna_id: str = ""
    prospectos_columna_telefono: str = ""
    prospectos_columna_nombre: str = ""
    prospectos_columna_comuna: str = ""
    prospectos_columna_tipo: str = ""
    prospectos_columna_sistema: str = ""

    # Contenido
    guion_path: str = "GUION.md"
    muestra_carta_url: str = ""

    # Alertas a Don Ro
    alertas_path: str = "data/alertas.log"

    # Equipo (números internos: no flujo comercial ni escaladas)
    numeros_equipo_extra: str = ""  # NUMEROS_EQUIPO, separados por coma

    # Telegram (escaladas y vigía de silencio; en producción vive en
    # /opt/hermes/home/.env). Chat destino por defecto: 6793340479.
    telegram_bot_token: str = ""
    telegram_owner_id: str = "6793340479"
    telegram_alertas: bool = True

    # Vigía de silencio: con MODO_ENVIO=real avisa por Telegram si pasan
    # demasiadas horas sin mensajes entrantes (máx. un aviso por período).
    vigia_activo: bool = True
    vigia_horas: int = 12
    vigia_intervalo_min: int = 15

    log_nivel: str = "INFO"

    def numeros_equipo(self) -> tuple[str, ...]:
        from .equipo import combinar_numeros

        return combinar_numeros(self.numeros_equipo_extra)

    @classmethod
    def desde_entorno(cls) -> "Config":
        e = os.environ.get
        return cls(
            evolution_api_url=e("EVOLUTION_API_URL", "").rstrip("/"),
            evolution_api_key=e("EVOLUTION_API_KEY", ""),
            evolution_instance=e("EVOLUTION_INSTANCE", "damya-ventas"),
            timeout_http_seg=_int(e("TIMEOUT_HTTP_SEG"), 15),
            modo_envio=e("MODO_ENVIO", "prueba").strip().lower(),
            numero_prueba=e("NUMERO_PRUEBA", "56944277770"),
            modo_recepcion=e("MODO_RECEPCION", "auto").strip().lower(),
            puerto_webhook=_int(e("PUERTO_WEBHOOK"), 8000),
            ruta_webhook=e("RUTA_WEBHOOK", "/webhook"),
            webhook_public_url=e("WEBHOOK_PUBLIC_URL", "").rstrip("/"),
            auto_configurar_webhook=_bool(e("AUTO_CONFIGURAR_WEBHOOK")),
            polling_intervalo_seg=_int(e("POLLING_INTERVALO_SEG"), 30),
            prospectos_db=e("PROSPECTOS_DB", "data/prospectos.db"),
            conversaciones_db=e("CONVERSACIONES_DB", "data/conversaciones.db"),
            prospectos_columna_id=e("PROSPECTOS_COLUMNA_ID", ""),
            prospectos_columna_telefono=e("PROSPECTOS_COLUMNA_TELEFONO", ""),
            prospectos_columna_nombre=e("PROSPECTOS_COLUMNA_NOMBRE", ""),
            prospectos_columna_comuna=e("PROSPECTOS_COLUMNA_COMUNA", ""),
            prospectos_columna_tipo=e("PROSPECTOS_COLUMNA_TIPO", ""),
            prospectos_columna_sistema=e("PROSPECTOS_COLUMNA_SISTEMA", ""),
            guion_path=e("GUION_PATH", "GUION.md"),
            muestra_carta_url=e("MUESTRA_CARTA_URL", ""),
            alertas_path=e("ALERTAS_PATH", "data/alertas.log"),
            numeros_equipo_extra=e("NUMEROS_EQUIPO", ""),
            telegram_bot_token=e("TELEGRAM_BOT_TOKEN", ""),
            telegram_owner_id=e("TELEGRAM_OWNER_ID", "6793340479"),
            telegram_alertas=_bool(e("TELEGRAM_ALERTAS"), True),
            vigia_activo=_bool(e("VIGIA_SILENCIO"), True),
            vigia_horas=_int(e("VIGIA_SILENCIO_HORAS"), 12),
            vigia_intervalo_min=_int(e("VIGIA_INTERVALO_MIN"), 15),
            log_nivel=e("LOG_NIVEL", "INFO").upper(),
        )

    def validar(self) -> list[str]:
        """Devuelve lista de problemas de configuración (vacía = todo bien)."""
        problemas: list[str] = []
        if self.modo_envio not in MODO_ENVIO_VALIDOS:
            problemas.append(
                f"MODO_ENVIO '{self.modo_envio}' inválido; usa {MODO_ENVIO_VALIDOS}"
            )
        if self.modo_recepcion not in MODO_RECEPCION_VALIDOS:
            problemas.append(
                f"MODO_RECEPCION '{self.modo_recepcion}' inválido; usa {MODO_RECEPCION_VALIDOS}"
            )
        if self.modo_envio == "prueba" and not self.numero_prueba.strip():
            problemas.append("MODO_ENVIO=prueba requiere NUMERO_PRUEBA")
        if self.modo_envio == "real" and (
            not self.evolution_api_url or not self.evolution_api_key
        ):
            problemas.append(
                "MODO_ENVIO=real requiere EVOLUTION_API_URL y EVOLUTION_API_KEY"
            )
        if self.modo_recepcion == "polling" and (
            not self.evolution_api_url or not self.evolution_api_key
        ):
            problemas.append(
                "MODO_RECEPCION=polling requiere EVOLUTION_API_URL y EVOLUTION_API_KEY"
            )
        return problemas

    def resumen(self) -> str:
        clave = "(configurada)" if self.evolution_api_key else "(falta)"
        lineas = [
            f"  modo envío:        {self.modo_envio.upper()}"
            + ("  <-- NADA sale de verdad" if self.modo_envio == "apagado" else ""),
            f"  modo recepción:    {self.modo_recepcion}",
            f"  instancia:         {self.evolution_instance}",
            f"  evolution api:     {self.evolution_api_url or '(no configurada)'}  clave {clave}",
            f"  prospectos (RO):   {self.prospectos_db}",
            f"  conversaciones:    {self.conversaciones_db}",
            f"  guion:             {self.guion_path}",
            f"  número de prueba:  {self.numero_prueba} (NETAA)",
        ]
        if self.modo_envio == "prueba" and not (self.evolution_api_url and self.evolution_api_key):
            lineas.append("  nota: sin EVOLUTION_API_URL/KEY; hasta los envíos de prueba se simulan")
        if self.modo_envio == "real":
            lineas.append("  *** MODO REAL: se enviarán WhatsApp de verdad ***")
        return "\n".join(lineas)
