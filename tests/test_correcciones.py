"""Fixes 2 y 3 (8-dic): pregunta de vendedor, saludo correcto y escalada
de reunión solo con aceptación explícita."""
from __future__ import annotations

import unicodedata
import unittest
from pathlib import Path

from agente.cerebro import Cerebro
from agente.guion import DEFAULTS, Guion
from agente.intenciones import clasificar

RAIZ = Path(__file__).resolve().parent.parent


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def conv(estado="inicio", datos=None, sin_avance=0, telefono="56900000001"):
    return {
        "estado": estado,
        "datos": datos if datos is not None else {},
        "intercambios_sin_avance": sin_avance,
        "telefono": telefono,
        "nombre": None,
    }


class TestPreguntaDeVendedor(unittest.TestCase):
    """Fix 2: prohibida la pregunta de cliente («qué le gustaría ordenar»)."""

    def test_frase_prohibida_no_existe_en_codigo_ni_guion(self):
        archivos = list((RAIZ / "agente").glob("*.py"))
        archivos += list((RAIZ / "scripts").glob("*.py"))
        archivos.append(RAIZ / "GUION.md")
        self.assertGreater(len(archivos), 5)
        for ruta in archivos:
            contenido = _norm(ruta.read_text(encoding="utf-8"))
            self.assertNotIn("que le gustaria ordenar", contenido, ruta.name)
            self.assertNotIn("le gustaria ordenar", contenido, ruta.name)

    def test_saludo_dice_agente_de_ventas_no_el_agente(self):
        textos = list(DEFAULTS.values())
        textos.append((RAIZ / "GUION.md").read_text(encoding="utf-8"))
        for texto in textos:
            self.assertNotIn("soy el agente", _norm(texto))
        self.assertIn("agente de ventas de damya", _norm(DEFAULTS["presentacion"]))

    def test_preguntas_de_calificacion_son_de_vendedor(self):
        sistema = _norm(DEFAULTS["pregunta_sistema"])
        self.assertIn("como llevan hoy las comandas", sistema)
        self.assertIn("que usan hoy para la caja", sistema)
        self.assertIn("cuantos locales son", _norm(DEFAULTS["pregunta_locales"]))


class TestEscaladaReunion(unittest.TestCase):
    """Fix 3: «Si uso fudo» no es aceptación de reunión."""

    def setUp(self):
        self.cerebro = Cerebro(Guion(dict(DEFAULTS), [], []))

    def test_si_uso_fudo_no_es_reunion_aceptada(self):
        self.assertNotEqual(clasificar("Si uso fudo"), "acepto")
        self.assertNotEqual(clasificar("Si uso fudo"), "afirmacion")
        for fase in ("presentado", "analisis", "propuesta"):
            r = self.cerebro.responder(
                conv("conversacion", {"local": "NETAA", "_fase": fase}),
                "Si uso fudo",
            )
            self.assertFalse(r.escalada, f"escaló en fase {fase}")
            self.assertNotEqual(r.motivo_escala, "aceptó reunión/llamada con Don Ro")
            # y de paso captura el dato: fudo es el sistema actual
            self.assertEqual(r.datos.get("sistema_actual"), "Si uso fudo")

    def test_aceptacion_explicita_si_escala_como_aceptada(self):
        for texto in ("Ya, agendemos", "mándame la hora", "llámame el lunes",
                      "confirmo", "nos vemos"):
            r = self.cerebro.responder(conv("conversacion", {"_fase": "propuesta"}), texto)
            self.assertTrue(r.escalada, texto)
            self.assertEqual(r.motivo_escala, "aceptó reunión/llamada con Don Ro", texto)

    def test_mera_mencion_escala_como_informacion_no_aceptada(self):
        r = self.cerebro.responder(conv("conversacion"), "¿Podemos tener una reunión?")
        self.assertTrue(r.escalada)
        self.assertEqual(r.motivo_escala, "pidió información de reunión")

    def test_afirmacion_pura_sigue_escalando_en_propuesta(self):
        r = self.cerebro.responder(conv("conversacion", {"_fase": "propuesta"}), "dale")
        self.assertTrue(r.escalada)
        self.assertEqual(r.motivo_escala, "aceptó reunión/llamada con Don Ro")


if __name__ == "__main__":
    unittest.main()
