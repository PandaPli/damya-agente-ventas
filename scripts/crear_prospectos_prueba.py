"""Crea data/prospectos_prueba.db: base FALSA solo para desarrollo local.

El esquema (id, nombre, telefono, comuna, rubro) es inventado para probar el
agente; el agente NO asume este esquema: introspecciona la base real al
arrancar. Los números son de mentira (569000000xx), no corresponden a nadie.

Uso:  python scripts/crear_prospectos_prueba.py
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

RUTA = Path(__file__).resolve().parent.parent / "data" / "prospectos_prueba.db"

FILAS = [
    (1, "Restaurant La Picá del Tata", "56900000001", "Puente Alto", "restaurante"),
    (2, "Cafetería Aroma Sureño", "56900000002", "Temuco", "cafetería"),
    (3, "Pizzería Don Vito", "56900000003", "Providencia", "pizzería"),
    # NETAA: número de prueba real definido en el brief (comuna/rubro se
    # dejan en NULL porque no constan; el agente no los inventa).
    (4, "NETAA", "+56 9 4427 7770", None, None),
]


def main() -> None:
    RUTA.parent.mkdir(parents=True, exist_ok=True)
    if RUTA.exists():
        RUTA.unlink()
    con = sqlite3.connect(RUTA)
    con.execute(
        """CREATE TABLE prospectos (
               id INTEGER PRIMARY KEY,
               nombre TEXT,
               telefono TEXT,
               comuna TEXT,
               rubro TEXT
           )"""
    )
    con.executemany("INSERT INTO prospectos VALUES (?, ?, ?, ?, ?)", FILAS)
    con.commit()
    con.close()
    print(f"Creada {RUTA} con {len(FILAS)} prospectos FALSOS (solo pruebas locales).")


if __name__ == "__main__":
    main()
