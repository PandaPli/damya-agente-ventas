"""Números internos del equipo DämYa.

Si el remitente es del equipo, el agente NO ejecuta el flujo comercial ni
escala a Telegram: sería venderle a su propio dueño y ruido en las alertas.

La lista base cubre los números conocidos (brief de correcciones 8-dic):
el del propio agente (66807356), 999011141 (Don Ro) y 44277770 (NETAA /
Francisco). Se amplía por variable de entorno NUMEROS_EQUIPO (separados por
coma) sin tocar código.
"""
from __future__ import annotations

from .telefonos import mismo_numero

NUMEROS_EQUIPO_BASE: tuple[str, ...] = (
    "56966807356",  # el número del propio agente
    "56999011141",  # Don Ro
    "56944277770",  # NETAA / Francisco (número de prueba del brief original)
)

LINEA_MODO_EQUIPO = (
    "Recibido. Este número es del equipo: no aplico el flujo comercial."
)


def es_del_equipo(numero: str, numeros: tuple[str, ...] | list[str]) -> bool:
    return any(mismo_numero(numero, n) for n in numeros)


def combinar_numeros(extra: str) -> tuple[str, ...]:
    """Base + extras de la variable de entorno (sin duplicados)."""
    salida = list(NUMEROS_EQUIPO_BASE)
    for crudo in (extra or "").split(","):
        n = crudo.strip()
        if n and not any(mismo_numero(n, existente) for existente in salida):
            salida.append(n)
    return tuple(salida)
