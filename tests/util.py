"""Utilidades de prueba: agente completo en memoria, modo apagado."""
from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agente.cerebro import Cerebro
from agente.config import Config
from agente.db import BaseConversaciones, BaseProspectos
from agente.despachador import Despachador
from agente.evolution import ClienteEvolution
from agente.guion import Guion
from agente.servicio import AgenteVentas

ESQUEMA_PROSPECTOS_PRUEBA = """
CREATE TABLE prospectos (
    id INTEGER PRIMARY KEY,
    nombre TEXT,
    telefono TEXT,
    comuna TEXT
);
"""

PROSPECTOS_PRUEBA = [
    (1, "Restaurant La Picá del Tata", "56900000001", "Puente Alto"),
    (2, "Cafetería Aroma Sureño", "+56 9 0000 0002", "Temuco"),
    (4, "NETAA", "+56 9 4427 7770", None),  # número de prueba del brief
]


def crear_prospectos_db(directorio: Path, esquema: str = ESQUEMA_PROSPECTOS_PRUEBA,
                        filas: list | None = None) -> str:
    ruta = directorio / "prospectos_test.db"
    con = sqlite3.connect(ruta)
    con.execute(esquema)
    if filas:
        con.executemany("INSERT INTO prospectos VALUES (?, ?, ?, ?)", filas)
    con.commit()
    con.close()
    return str(ruta)


class TransporteFalso:
    """Registra llamadas HTTP que habría hecho el cliente Evolution."""

    def __init__(self, respuestas: dict | None = None) -> None:
        self.llamadas: list[tuple[str, str, dict | None]] = []
        self.respuestas = respuestas or {}

    def __call__(self, metodo: str, path: str, payload: dict | None):
        self.llamadas.append((metodo, path, payload))
        for fragmento, respuesta in self.respuestas.items():
            if fragmento in path:
                return respuesta
        return True, 201, {"key": {"id": "FAKE-ID-1"}}


def construir_agente(directorio: Path, modo_envio: str = "apagado",
                     transporte: TransporteFalso | None = None,
                     numero_prueba: str = "") -> AgenteVentas:
    ruta_prospectos = crear_prospectos_db(directorio, filas=PROSPECTOS_PRUEBA)
    config = Config(
        modo_envio=modo_envio,
        numero_prueba=numero_prueba,
        evolution_api_url="http://evolution-falsa:8080",
        evolution_api_key="clave-falsa",
        prospectos_db=ruta_prospectos,
        conversaciones_db=str(directorio / "conversaciones_test.db"),
        alertas_path=str(directorio / "alertas_test.log"),
        guion_path=str(directorio / "GUION_no_existe.md"),  # fuerza defaults
    )
    return AgenteVentas(
        config,
        BaseProspectos(config.prospectos_db),
        BaseConversaciones(config.conversaciones_db),
        Cerebro(Guion.cargar(config.guion_path)),
        Despachador(config, ClienteEvolution(config, transporte=transporte)),
    )


def directorio_temporal() -> Path:
    return Path(tempfile.mkdtemp(prefix="agente_test_"))
