"""Fix 1 (8-dic): números del equipo no pasan por el flujo comercial."""
from __future__ import annotations

import unittest

from agente.equipo import NUMEROS_EQUIPO_BASE, combinar_numeros, es_del_equipo
from agente.servicio import Entrante

from tests.util import construir_agente, directorio_temporal


class TelegramEspia:
    def __init__(self):
        self.mensajes: list[str] = []
        self.configurado = True

    def enviar(self, texto: str) -> bool:
        self.mensajes.append(texto)
        return True


class TestListaEquipo(unittest.TestCase):
    def test_base_cubre_los_tres_del_brief(self):
        for n in ("56966807356", "56999011141", "56944277770"):
            self.assertTrue(es_del_equipo(n, NUMEROS_EQUIPO_BASE), n)
        self.assertTrue(es_del_equipo("+56 9 9901 1141", NUMEROS_EQUIPO_BASE))
        self.assertFalse(es_del_equipo("56900000001", NUMEROS_EQUIPO_BASE))

    def test_se_amplia_por_entorno_sin_duplicar(self):
        numeros = combinar_numeros("56911112222, +56 9 6680 7356")
        self.assertIn("56911112222", numeros)
        self.assertEqual(len([n for n in numeros if n.endswith("66807356")]), 1)


class TestGateEquipo(unittest.TestCase):
    def setUp(self):
        self.telegram = TelegramEspia()
        self.agente = construir_agente(directorio_temporal())
        self.agente.telegram = self.telegram

    def test_numero_interno_no_ejecuta_flujo_comercial(self):
        respuestas = self.agente.procesar_entrante(
            Entrante(telefono="56999011141", texto="Hola")
        )
        self.assertEqual(respuestas, [])
        # no se creó conversación comercial
        self.assertIsNone(self.agente.conversaciones.obtener("56999011141"))
        # no hubo escalada ni aviso a Telegram
        self.assertEqual(self.telegram.mensajes, [])

    def test_numero_interno_que_pide_precio_tampoco_escala(self):
        self.agente.procesar_entrante(
            Entrante(telefono="56966807356", texto="¿Cuánto cuesta?")
        )
        self.assertIsNone(self.agente.conversaciones.obtener("56966807356"))
        self.assertEqual(self.telegram.mensajes, [])

    def test_mensaje_con_gato_recibe_linea_de_equipo(self):
        respuestas = self.agente.procesar_entrante(
            Entrante(telefono="56999011141", texto="#estado", evolution_id="EQ-1")
        )
        self.assertEqual(len(respuestas), 1)
        self.assertIn("equipo", respuestas[0])
        self.assertIn("no aplico el flujo comercial", respuestas[0])

    def test_dedupe_por_evolution_id(self):
        e = Entrante(telefono="56999011141", texto="#hola", evolution_id="EQ-DUP")
        self.assertEqual(len(self.agente.procesar_entrante(e)), 1)
        self.assertEqual(self.agente.procesar_entrante(e), [])

    def test_mensaje_normal_de_prospecto_sigue_funcionando(self):
        respuestas = self.agente.procesar_entrante(
            Entrante(telefono="56900000001", texto="Hola")
        )
        self.assertEqual(len(respuestas), 1)
        self.assertIn("encargado o administrador", respuestas[0])


if __name__ == "__main__":
    unittest.main()
