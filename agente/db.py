"""Acceso a datos.

- prospectos.db: SOLO LECTURA (se abre con mode=ro; cualquier escritura falla).
  El esquema real no se asume: se introspecciona al arrancar y las columnas
  se pueden forzar por variables de entorno.
- conversaciones.db: base PROPIA del agente (archivo separado). Ahí van todas
  las escrituras: conversaciones, mensajes, eventos y mensajes ya vistos.
"""
from __future__ import annotations

import json
import logging
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from .telefonos import clave_comparacion

log = logging.getLogger(__name__)

CANDIDATAS_TELEFONO = (
    "telefono", "teléfono", "phone", "celular", "whatsapp", "fono",
    "movil", "móvil", "numero", "número", "numero_telefono", "telefono1",
)
CANDIDATAS_NOMBRE = (
    "nombre", "name", "razon_social", "razón_social", "fantasia",
    "negocio", "local", "restaurante", "comercio",
)
CANDIDATAS_ID = ("id", "prospecto_id", "uid", "uuid", "rut")
CANDIDATAS_COMUNA = ("comuna", "ciudad", "city", "distrito", "sector")
CANDIDATAS_TIPO = ("tipo_negocio", "tipo", "rubro", "giro", "categoria", "categoría")
CANDIDATAS_SISTEMA = ("sistema_actual", "sistema", "software", "pos", "caja_actual")


def _ahora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _uri_ro(path: str) -> str:
    posix = Path(path).resolve().as_posix()
    return f"file:{quote(posix)}?mode=ro"


class ErrorEsquemaProspectos(Exception):
    pass


class BaseProspectos:
    """Lectura de la tabla prospectos sin asumir nombres de columnas."""

    def __init__(
        self,
        path: str,
        columna_id: str = "",
        columna_telefono: str = "",
        columna_nombre: str = "",
    ) -> None:
        if not Path(path).exists():
            raise FileNotFoundError(
                f"No existe la base de prospectos: {path}. "
                "Configura PROSPECTOS_DB o crea una de prueba con "
                "scripts/crear_prospectos_prueba.py"
            )
        self._con = sqlite3.connect(_uri_ro(path), uri=True, check_same_thread=False)
        self._lock = threading.Lock()
        self._resolver_columnas(columna_id, columna_telefono, columna_nombre)

    def _resolver_columnas(self, c_id: str, c_tel: str, c_nom: str) -> None:
        tablas = [
            r[0]
            for r in self._con.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        ]
        if "prospectos" not in tablas:
            raise ErrorEsquemaProspectos(
                f"La base no tiene tabla 'prospectos'. Tablas encontradas: {tablas}"
            )
        info = list(self._con.execute("PRAGMA table_info(prospectos)"))
        columnas = [r[1] for r in info]
        lower = {c.lower(): c for c in columnas}

        def elegir(forzada: str, candidatas: tuple[str, ...]) -> str | None:
            if forzada:
                if forzada in columnas:
                    return forzada
                raise ErrorEsquemaProspectos(
                    f"Columna forzada '{forzada}' no existe. Columnas: {columnas}"
                )
            for cand in candidatas:
                if cand in lower:
                    return lower[cand]
            return None

        self.col_id = elegir(c_id, CANDIDATAS_ID)
        self.col_telefono = elegir(c_tel, CANDIDATAS_TELEFONO)
        self.col_nombre = elegir(c_nom, CANDIDATAS_NOMBRE)
        self.col_comuna = elegir("", CANDIDATAS_COMUNA)
        self.col_tipo = elegir("", CANDIDATAS_TIPO)
        self.col_sistema = elegir("", CANDIDATAS_SISTEMA)
        if not self.col_telefono:
            raise ErrorEsquemaProspectos(
                "No encontré columna de teléfono en 'prospectos'. "
                f"Columnas reales: {columnas}. "
                "Define PROSPECTOS_COLUMNA_TELEFONO con el nombre correcto."
            )
        log.info(
            "prospectos: teléfono=%s nombre=%s id=%s comuna=%s tipo=%s sistema=%s "
            "(columnas reales: %s)",
            self.col_telefono, self.col_nombre, self.col_id,
            self.col_comuna, self.col_tipo, self.col_sistema, columnas,
        )

    def buscar_por_telefono(self, telefono: str) -> dict | None:
        """Devuelve la ficha {'id','nombre','telefono','comuna','tipo','sistema'}
        del prospecto o None. Las claves sin columna vienen en None."""
        clave = clave_comparacion(telefono)
        if not clave:
            return None
        pares = [
            ("id", self.col_id), ("nombre", self.col_nombre),
            ("telefono", self.col_telefono), ("comuna", self.col_comuna),
            ("tipo", self.col_tipo), ("sistema", self.col_sistema),
        ]
        cols = [c for _, c in pares if c]
        sel = ", ".join(f'"{c}"' for c in dict.fromkeys(cols))
        with self._lock:
            filas = list(self._con.execute(f"SELECT {sel} FROM prospectos"))
        for fila in filas:
            datos = dict(zip(dict.fromkeys(cols), fila))
            if clave_comparacion(str(datos.get(self.col_telefono) or "")) == clave:
                return {
                    clave_logica: (datos.get(col) if col else None)
                    for clave_logica, col in pares
                }
        return None

    def cerrar(self) -> None:
        self._con.close()


_ESQUEMA_CONVERSACIONES = """
CREATE TABLE IF NOT EXISTS conversaciones (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telefono TEXT NOT NULL UNIQUE,
    prospecto_id TEXT,
    nombre TEXT,
    estado TEXT NOT NULL DEFAULT 'inicio',
    datos_json TEXT NOT NULL DEFAULT '{}',
    intercambios_sin_avance INTEGER NOT NULL DEFAULT 0,
    escalada INTEGER NOT NULL DEFAULT 0,
    motivo_escala TEXT,
    no_contactar INTEGER NOT NULL DEFAULT 0,
    creado_en TEXT NOT NULL,
    actualizado_en TEXT NOT NULL,
    ultimo_mensaje_en TEXT,
    ultimo_mensaje_de TEXT
);
CREATE TABLE IF NOT EXISTS mensajes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversacion_id INTEGER NOT NULL REFERENCES conversaciones(id),
    direccion TEXT NOT NULL,
    texto TEXT NOT NULL,
    evolution_id TEXT UNIQUE,
    estado_envio TEXT,
    creado_en TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS eventos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversacion_id INTEGER,
    tipo TEXT NOT NULL,
    detalle TEXT,
    creado_en TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS mensajes_vistos (
    evolution_id TEXT PRIMARY KEY,
    creado_en TEXT NOT NULL
);
"""


class BaseConversaciones:
    """Base propia del agente: todas las escrituras van aquí."""

    def __init__(self, path: str) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._con = sqlite3.connect(path, check_same_thread=False)
        self._con.row_factory = sqlite3.Row
        self._con.execute("PRAGMA journal_mode=WAL")
        self._lock = threading.Lock()
        with self._lock, self._con:
            self._con.executescript(_ESQUEMA_CONVERSACIONES)

    # ---------- conversaciones ----------

    def obtener_o_crear(self, telefono: str, prospecto: dict | None = None) -> dict:
        with self._lock, self._con:
            fila = self._con.execute(
                "SELECT * FROM conversaciones WHERE telefono = ?", (telefono,)
            ).fetchone()
            if fila:
                return self._a_dict(fila)
            ahora = _ahora()
            cur = self._con.execute(
                """INSERT INTO conversaciones
                   (telefono, prospecto_id, nombre, estado, creado_en, actualizado_en)
                   VALUES (?, ?, ?, 'inicio', ?, ?)""",
                (
                    telefono,
                    str(prospecto["id"]) if prospecto and prospecto.get("id") is not None else None,
                    prospecto.get("nombre") if prospecto else None,
                    ahora,
                    ahora,
                ),
            )
            fila = self._con.execute(
                "SELECT * FROM conversaciones WHERE id = ?", (cur.lastrowid,)
            ).fetchone()
            return self._a_dict(fila)

    def obtener(self, telefono: str) -> dict | None:
        with self._lock:
            fila = self._con.execute(
                "SELECT * FROM conversaciones WHERE telefono = ?", (telefono,)
            ).fetchone()
            return self._a_dict(fila) if fila else None

    def guardar_resultado(
        self,
        conversacion_id: int,
        estado: str,
        datos: dict,
        intercambios_sin_avance: int,
        escalada: bool,
        motivo_escala: str | None,
        no_contactar: bool,
    ) -> None:
        with self._lock, self._con:
            self._con.execute(
                """UPDATE conversaciones SET
                       estado = ?, datos_json = ?, intercambios_sin_avance = ?,
                       escalada = ?, motivo_escala = ?, no_contactar = ?,
                       actualizado_en = ?, ultimo_mensaje_en = ?, ultimo_mensaje_de = 'agente'
                   WHERE id = ?""",
                (
                    estado,
                    json.dumps(datos, ensure_ascii=False),
                    intercambios_sin_avance,
                    1 if escalada else 0,
                    motivo_escala,
                    1 if no_contactar else 0,
                    _ahora(),
                    _ahora(),
                    conversacion_id,
                ),
            )

    # ---------- mensajes ----------

    def registrar_entrante(
        self, conversacion_id: int, texto: str, evolution_id: str | None = None
    ) -> bool:
        """False si era duplicado (mismo evolution_id ya registrado)."""
        with self._lock, self._con:
            cur = self._con.execute(
                """INSERT OR IGNORE INTO mensajes
                   (conversacion_id, direccion, texto, evolution_id, estado_envio, creado_en)
                   VALUES (?, 'entrante', ?, ?, 'recibido', ?)""",
                (conversacion_id, texto, evolution_id, _ahora()),
            )
            if cur.rowcount == 0:
                return False
            self._con.execute(
                """UPDATE conversaciones SET ultimo_mensaje_en = ?, ultimo_mensaje_de = 'prospecto'
                   WHERE id = ?""",
                (_ahora(), conversacion_id),
            )
            return True

    def registrar_saliente(
        self,
        conversacion_id: int,
        texto: str,
        estado_envio: str,
        evolution_id: str | None = None,
    ) -> None:
        with self._lock, self._con:
            self._con.execute(
                """INSERT INTO mensajes
                   (conversacion_id, direccion, texto, evolution_id, estado_envio, creado_en)
                   VALUES (?, 'saliente', ?, ?, ?, ?)""",
                (conversacion_id, texto, evolution_id, estado_envio, _ahora()),
            )

    def historial(self, conversacion_id: int) -> list[dict]:
        with self._lock:
            filas = self._con.execute(
                """SELECT direccion, texto, estado_envio, creado_en FROM mensajes
                   WHERE conversacion_id = ? ORDER BY id""",
                (conversacion_id,),
            ).fetchall()
            return [dict(f) for f in filas]

    # ---------- dedupe de polling ----------

    def marcar_visto(self, evolution_id: str) -> bool:
        """True si era nuevo; False si ya estaba visto."""
        with self._lock, self._con:
            cur = self._con.execute(
                "INSERT OR IGNORE INTO mensajes_vistos (evolution_id, creado_en) VALUES (?, ?)",
                (evolution_id, _ahora()),
            )
            return cur.rowcount > 0

    def ya_visto(self, evolution_id: str) -> bool:
        with self._lock:
            fila = self._con.execute(
                "SELECT 1 FROM mensajes_vistos WHERE evolution_id = ?", (evolution_id,)
            ).fetchone()
            return fila is not None

    # ---------- eventos y escalaciones ----------

    def registrar_evento(self, conversacion_id: int | None, tipo: str, detalle: str = "") -> None:
        with self._lock, self._con:
            self._con.execute(
                "INSERT INTO eventos (conversacion_id, tipo, detalle, creado_en) VALUES (?, ?, ?, ?)",
                (conversacion_id, tipo, detalle, _ahora()),
            )

    def ultimo_entrante(self) -> str | None:
        """Fecha ISO del último mensaje entrante registrado, o None si nunca
        ha llegado ninguno (base sorda)."""
        with self._lock:
            fila = self._con.execute(
                "SELECT MAX(creado_en) FROM mensajes WHERE direccion = 'entrante'"
            ).fetchone()
            return fila[0] if fila and fila[0] else None

    def ultimo_evento(self, tipo: str) -> str | None:
        """Fecha ISO del evento más reciente de ese tipo, o None."""
        with self._lock:
            fila = self._con.execute(
                "SELECT MAX(creado_en) FROM eventos WHERE tipo = ?", (tipo,)
            ).fetchone()
            return fila[0] if fila and fila[0] else None

    def escaladas_pendientes(self) -> list[dict]:
        with self._lock:
            filas = self._con.execute(
                """SELECT telefono, nombre, estado, motivo_escala, datos_json, actualizado_en
                   FROM conversaciones WHERE escalada = 1 ORDER BY actualizado_en DESC"""
            ).fetchall()
            return [dict(f) for f in filas]

    @staticmethod
    def _a_dict(fila: sqlite3.Row) -> dict:
        d = dict(fila)
        try:
            d["datos"] = json.loads(d.pop("datos_json") or "{}")
        except json.JSONDecodeError:
            d["datos"] = {}
        d["escalada"] = bool(d.get("escalada"))
        d["no_contactar"] = bool(d.get("no_contactar"))
        return d

    def cerrar(self) -> None:
        self._con.close()
