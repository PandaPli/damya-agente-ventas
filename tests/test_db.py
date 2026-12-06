from __future__ import annotations

import sqlite3
import unittest

from agente.db import BaseConversaciones, BaseProspectos, ErrorEsquemaProspectos

from tests.util import crear_prospectos_db, directorio_temporal


class TestBaseProspectos(unittest.TestCase):
    def setUp(self):
        self.dir = directorio_temporal()

    def test_busca_por_telefono_con_formatos_distintos(self):
        ruta = crear_prospectos_db(
            self.dir,
            filas=[(1, "La Picá", "56900000001", "Puente Alto"),
                   (2, "Aroma", "+56 9 0000 0002", "Temuco")],
        )
        base = BaseProspectos(ruta)
        self.assertEqual(base.buscar_por_telefono("56900000001")["nombre"], "La Picá")
        self.assertEqual(base.buscar_por_telefono("+56 9 0000 0002")["nombre"], "Aroma")
        self.assertEqual(base.buscar_por_telefono("900000002")["nombre"], "Aroma")
        self.assertIsNone(base.buscar_por_telefono("56999999999"))
        base.cerrar()

    def test_es_solo_lectura(self):
        ruta = crear_prospectos_db(self.dir, filas=[(1, "X", "56900000001", "Y")])
        base = BaseProspectos(ruta)
        with self.assertRaises(sqlite3.OperationalError):
            base._con.execute("INSERT INTO prospectos VALUES (9, 'Z', '1', 'W')")
        with self.assertRaises(sqlite3.OperationalError):
            base._con.execute("DROP TABLE prospectos")
        base.cerrar()

    def test_introspeccion_columnas_raras(self):
        esquema = """CREATE TABLE prospectos (
            uid TEXT, razon_social TEXT, whatsapp TEXT, extra TEXT)"""
        ruta = self.dir / "p.db"
        con = sqlite3.connect(ruta)
        con.execute(esquema)
        con.execute("INSERT INTO prospectos VALUES ('a1', 'Don Vito', '56900000003', 'x')")
        con.commit()
        con.close()
        base = BaseProspectos(str(ruta))
        encontrado = base.buscar_por_telefono("56900000003")
        self.assertEqual(encontrado["nombre"], "Don Vito")
        self.assertEqual(encontrado["id"], "a1")
        base.cerrar()

    def test_sin_columna_telefono_error_claro(self):
        ruta = self.dir / "p2.db"
        con = sqlite3.connect(ruta)
        con.execute("CREATE TABLE prospectos (id INTEGER, foo TEXT)")
        con.commit()
        con.close()
        with self.assertRaises(ErrorEsquemaProspectos) as ctx:
            BaseProspectos(str(ruta))
        self.assertIn("foo", str(ctx.exception))

    def test_archivo_inexistente(self):
        with self.assertRaises(FileNotFoundError):
            BaseProspectos(str(self.dir / "no_existe.db"))


class TestBaseConversaciones(unittest.TestCase):
    def setUp(self):
        self.dir = directorio_temporal()
        self.base = BaseConversaciones(str(self.dir / "conv.db"))

    def tearDown(self):
        self.base.cerrar()

    def test_crear_y_actualizar(self):
        conv = self.base.obtener_o_crear("56900000001", {"id": 1, "nombre": "La Picá"})
        self.assertEqual(conv["estado"], "inicio")
        self.base.guardar_resultado(
            conv["id"], estado="cierre", datos={"comuna": "Temuco"},
            intercambios_sin_avance=0, escalada=True,
            motivo_escala="pidió reunión", no_contactar=False,
        )
        conv2 = self.base.obtener("56900000001")
        self.assertEqual(conv2["estado"], "cierre")
        self.assertEqual(conv2["datos"], {"comuna": "Temuco"})
        self.assertTrue(conv2["escalada"])
        self.assertEqual(len(self.base.escaladas_pendientes()), 1)

    def test_dedupe_por_evolution_id(self):
        conv = self.base.obtener_o_crear("56900000001")
        self.assertTrue(self.base.registrar_entrante(conv["id"], "hola", "EVO-1"))
        self.assertFalse(self.base.registrar_entrante(conv["id"], "hola", "EVO-1"))
        self.assertTrue(self.base.registrar_entrante(conv["id"], "sin id"))
        self.assertTrue(self.base.registrar_entrante(conv["id"], "sin id 2"))

    def test_historial(self):
        conv = self.base.obtener_o_crear("56900000001")
        self.base.registrar_entrante(conv["id"], "hola", "E1")
        self.base.registrar_saliente(conv["id"], "respuesta", "simulado")
        hist = self.base.historial(conv["id"])
        self.assertEqual([m["direccion"] for m in hist], ["entrante", "saliente"])
        self.assertEqual(hist[1]["estado_envio"], "simulado")

    def test_marcar_visto(self):
        self.assertTrue(self.base.marcar_visto("M1"))
        self.assertFalse(self.base.marcar_visto("M1"))
        self.assertTrue(self.base.ya_visto("M1"))
        self.assertFalse(self.base.ya_visto("M2"))


if __name__ == "__main__":
    unittest.main()
