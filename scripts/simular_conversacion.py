"""Simulador de conversación por terminal. NADA sale por WhatsApp.

Levanta el agente completo en MODO_ENVIO=apagado con la base de prueba y
permite conversar como si fueras el prospecto.

Uso:
    python scripts/simular_conversacion.py              # interactivo
    python scripts/simular_conversacion.py --demo       # conversación guionizada

Comandos interactivos: /estado, /historial, /reiniciar, /salir
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agente.cerebro import Cerebro
from agente.config import Config
from agente.db import BaseConversaciones, BaseProspectos
from agente.despachador import Despachador
from agente.evolution import ClienteEvolution
from agente.guion import Guion
from agente.servicio import AgenteVentas, Entrante

TELEFONO_DEMO = "56900000001"  # La Picá del Tata (NETAA ahora es número de equipo)
DB_PRUEBA = Path(__file__).resolve().parent.parent / "data" / "prospectos_prueba.db"
DB_CONV = Path(__file__).resolve().parent.parent / "data" / "conversaciones_simulacion.db"

DEMO = [
    "Hola",
    "Sí, soy el encargado",
    "Cuéntame",
    "Usamos Excel y comandas en papel",
    "Un solo local",
    "Ya, agendemos",
]


def armar() -> AgenteVentas:
    if not DB_PRUEBA.exists():
        import crear_prospectos_prueba

        crear_prospectos_prueba.main()
    if DB_CONV.exists():
        DB_CONV.unlink()
    config = Config(
        modo_envio="apagado",
        prospectos_db=str(DB_PRUEBA),
        conversaciones_db=str(DB_CONV),
        alertas_path=str(DB_CONV.parent / "alertas_simulacion.log"),
    )
    agente = AgenteVentas(
        config,
        BaseProspectos(config.prospectos_db),
        BaseConversaciones(config.conversaciones_db),
        Cerebro(Guion.cargar(config.guion_path)),
        Despachador(config, ClienteEvolution(config)),
    )
    return agente


def turno(agente: AgenteVentas, texto: str) -> None:
    respuestas = agente.procesar_entrante(Entrante(telefono=TELEFONO_DEMO, texto=texto))
    for r in respuestas:
        print(f"\nAGENTE > {r}")
    conv = agente.conversaciones.obtener(TELEFONO_DEMO)
    if conv:
        print(
            f"\n[estado={conv['estado']} | escalada={conv['escalada']} "
            f"({conv.get('motivo_escala') or '-'}) | datos={conv['datos']}]"
        )


def main() -> None:
    agente = armar()
    print("=== Simulación de conversación (MODO APAGADO: nada sale por WhatsApp) ===")
    print("Escribe como si fueras el prospecto. Comandos: /estado /historial /reiniciar /salir\n")

    if "--demo" in sys.argv:
        for texto in DEMO:
            print(f"\nPROSPECTO > {texto}")
            turno(agente, texto)
        return

    while True:
        try:
            texto = input("\nPROSPECTO > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nChao.")
            return
        if not texto:
            continue
        if texto == "/salir":
            return
        if texto == "/reiniciar":
            agente = armar()
            print("(conversación reiniciada)")
            continue
        if texto == "/estado":
            conv = agente.conversaciones.obtener(TELEFONO_DEMO)
            print(conv)
            continue
        if texto == "/historial":
            conv = agente.conversaciones.obtener(TELEFONO_DEMO)
            if conv:
                for m in agente.conversaciones.historial(conv["id"]):
                    print(f"  [{m['creado_en']}] {m['direccion']}: {m['texto']}")
            continue
        turno(agente, texto)


if __name__ == "__main__":
    main()
