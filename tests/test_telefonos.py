from __future__ import annotations

import unittest

from agente.telefonos import (
    clave_comparacion,
    es_numero_valido,
    jid_a_numero,
    mismo_numero,
    numero_para_envio,
    solo_digitos,
)


class TestTelefonos(unittest.TestCase):
    def test_solo_digitos(self):
        self.assertEqual(solo_digitos("+56 9 6680 7356"), "56966807356")
        self.assertEqual(solo_digitos(None), "")
        self.assertEqual(solo_digitos("abc"), "")

    def test_jid_a_numero(self):
        self.assertEqual(jid_a_numero("56966807356@s.whatsapp.net"), "56966807356")
        self.assertEqual(jid_a_numero("120363@g.us"), "")  # grupo
        self.assertEqual(jid_a_numero("status@broadcast"), "")
        self.assertEqual(jid_a_numero(None), "")

    def test_clave_comparacion_ultimos_9(self):
        self.assertEqual(clave_comparacion("+56 9 6680 7356"), "966807356")
        self.assertEqual(clave_comparacion("966807356"), "966807356")

    def test_mismo_numero_formatos_distintos(self):
        self.assertTrue(mismo_numero("+56 9 6680 7356", "56966807356"))
        self.assertTrue(mismo_numero("966807356", "56966807356"))
        self.assertFalse(mismo_numero("56911111111", "56922222222"))
        self.assertFalse(mismo_numero("", "56922222222"))

    def test_numero_para_envio(self):
        self.assertEqual(numero_para_envio("9 6680 7356"), "56966807356")
        self.assertEqual(numero_para_envio("+56 9 6680 7356"), "56966807356")
        self.assertEqual(numero_para_envio("0056 9 6680 7356"), "56966807356")

    def test_es_numero_valido(self):
        self.assertTrue(es_numero_valido("56966807356"))
        self.assertFalse(es_numero_valido("123"))
        self.assertFalse(es_numero_valido(""))


if __name__ == "__main__":
    unittest.main()
