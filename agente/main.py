"""Punto de entrada del agente de ventas DämYa.

Uso:
    python -m agente.main            # levanta el servicio
    python -m agente.main --sonda    # solo verifica conexión con Evolution API

Modo de envío por defecto: APAGADO (no sale ningún WhatsApp real).
"""
from __future__ import annotations

import logging
import sys

from .cerebro import Cerebro
from .config import Config
from .db import BaseConversaciones, BaseProspectos, ErrorEsquemaProspectos
from .despachador import Despachador
from .evolution import ClienteEvolution
from .guion import Guion
from .receptor_polling import ReceptorPolling
from .receptor_webhook import crear_servidor
from .servicio import AgenteVentas
from .telegram import ClienteTelegram
from .vigia_silencio import VigiaSilencio

BANNER = "AGENTE DE VENTAS DÄMYA — fase 1 (contesta WhatsApp, no inicia)"


def _configurar_logging(nivel: str) -> None:
    logging.basicConfig(
        level=getattr(logging, nivel, logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def _armar(config: Config) -> AgenteVentas:
    prospectos = BaseProspectos(
        config.prospectos_db,
        columna_id=config.prospectos_columna_id,
        columna_telefono=config.prospectos_columna_telefono,
        columna_nombre=config.prospectos_columna_nombre,
    )
    conversaciones = BaseConversaciones(config.conversaciones_db)
    guion = Guion.cargar(config.guion_path)
    cerebro = Cerebro(guion, muestra_carta_url=config.muestra_carta_url)
    cliente = ClienteEvolution(config)
    despachador = Despachador(config, cliente)
    telegram = ClienteTelegram(config.telegram_bot_token, config.telegram_owner_id)
    return AgenteVentas(
        config, prospectos, conversaciones, cerebro, despachador, telegram
    )


def _armar_vigia(config: Config, agente: AgenteVentas, log) -> VigiaSilencio | None:
    """La vigía de silencio solo corre con MODO_ENVIO=real, Telegram
    configurado y VIGIA_SILENCIO activo (brief de correcciones, punto 4)."""
    if config.modo_envio != "real":
        log.info("Vigía de silencio inactiva: MODO_ENVIO=%s (solo corre en real).",
                 config.modo_envio)
        return None
    if not config.vigia_activo:
        log.info("Vigía de silencio apagada por configuración (VIGIA_SILENCIO=false).")
        return None
    if not (agente.telegram and agente.telegram.configurado):
        log.warning("Vigía de silencio sin Telegram configurado: no puede avisar.")
        return None
    vigia = VigiaSilencio(
        agente.conversaciones,
        agente.telegram,
        horas=config.vigia_horas,
        intervalo_min=config.vigia_intervalo_min,
    )
    vigia.correr_en_segundo_plano()
    return vigia


def sonda(config: Config) -> int:
    """Verificación contra la instancia real (la corre Zeus en el VPS)."""
    cliente = ClienteEvolution(config)
    print("== Sonda Evolution API ==")
    print(f"  URL: {config.evolution_api_url or '(falta EVOLUTION_API_URL)'}")
    print(f"  instancia: {config.evolution_instance}")
    ok, estado = cliente.estado_conexion()
    print(f"  connectionState: {'OK' if ok else 'FALLÓ'} -> {estado}")
    ok_wh, webhook = cliente.webhook_actual()
    if ok_wh:
        print(f"  webhook configurado: {webhook}")
    else:
        print("  webhook actual: no se pudo leer (puede no existir el endpoint o falta configurar)")
    print()
    print("Interpretación:")
    print("  - Si connectionState responde 'open', la instancia está conectada.")
    print("  - Para recibir por webhook hace falta URL pública (WEBHOOK_PUBLIC_URL)")
    print("    y activar AUTO_CONFIGURAR_WEBHOOK=true una sola vez, o configurarlo a mano.")
    print("  - Si no hay URL pública, usa MODO_RECEPCION=polling.")
    return 0 if ok else 1


def main() -> int:
    config = Config.desde_entorno()
    _configurar_logging(config.log_nivel)
    log = logging.getLogger("main")

    if "--sonda" in sys.argv:
        return sonda(config)

    problemas = config.validar()
    if problemas:
        for p in problemas:
            print(f"ERROR de configuración: {p}", file=sys.stderr)
        return 2

    print("=" * 60)
    print(BANNER)
    print(config.resumen())
    print("=" * 60)

    try:
        agente = _armar(config)
    except FileNotFoundError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    except ErrorEsquemaProspectos as e:
        print(f"ERROR de esquema en prospectos.db: {e}", file=sys.stderr)
        return 2

    _armar_vigia(config, agente, log)

    modo = config.modo_recepcion
    if modo == "auto":
        modo = "webhook" if config.webhook_public_url else (
            "polling" if config.evolution_api_url and config.evolution_api_key else "webhook"
        )
        log.info("Modo de recepción auto resuelto a: %s", modo)

    if modo == "webhook":
        if config.webhook_public_url and config.auto_configurar_webhook:
            cliente = ClienteEvolution(config)
            ok, detalle = cliente.configurar_webhook(config.webhook_public_url)
            log.info("Configuración de webhook en instancia: %s (%s)", "OK" if ok else "FALLÓ", detalle)
        servidor = crear_servidor(agente, config.puerto_webhook, config.ruta_webhook)
        if not config.webhook_public_url:
            log.warning(
                "Sin WEBHOOK_PUBLIC_URL: el servidor local está listo, pero Evolution "
                "no podrá alcanzarlo desde internet hasta que se exponga la URL."
            )
        try:
            servidor.serve_forever()
        except KeyboardInterrupt:
            print("\nDetenido por el usuario.")
        finally:
            servidor.server_close()
        return 0

    # polling
    polling = ReceptorPolling(agente, ClienteEvolution(config), config.polling_intervalo_seg)
    log.info("Sonda inicial: %s", polling.sonda_inicial())
    try:
        polling.correr()
    except KeyboardInterrupt:
        print("\nDetenido por el usuario.")
    finally:
        polling.detener()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
