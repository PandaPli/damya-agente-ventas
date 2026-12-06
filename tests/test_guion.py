from __future__ import annotations

import unittest
from pathlib import Path

from agente.guion import DEFAULTS, Guion, _parsear_md, _separar_variantes

from tests.util import directorio_temporal

GUION_MINIMO = """# Título que se ignora

Texto suelto que se ignora.

## saludo_encargado

Hola {{local_de}}, prueba.

## quedo_atento

Variante uno.
---
Variante dos.

### Nota interna que se ignora

## seccion_inventada

Esto no lo usa el agente.
"""


class TestGuion(unittest.TestCase):
    def test_parsear_md(self):
        secciones = _parsear_md(GUION_MINIMO)
        self.assertEqual(secciones["saludo_encargado"], "Hola {{local_de}}, prueba.")
        self.assertIn("quedo_atento", secciones)
        self.assertIn("seccion_inventada", secciones)

    def test_separar_variantes(self):
        self.assertEqual(_separar_variantes("una\n---\ndos\n---\ntres"), ["una", "dos", "tres"])
        self.assertEqual(_separar_variantes("sola"), ["sola"])
        self.assertEqual(_separar_variantes("una\n---\n"), ["una"])

    def test_cargar_archivo_real(self):
        guion = Guion.cargar(str(Path(__file__).resolve().parent.parent / "GUION.md"))
        self.assertEqual(guion.faltantes, [])
        self.assertEqual(guion.desconocidas, [])
        self.assertIn("encargado o administrador", guion.texto("saludo_encargado"))
        self.assertGreaterEqual(len(guion.variantes("analisis")), 2)

    def test_archivo_inexistente_usa_defaults(self):
        guion = Guion.cargar("no_existe_este_archivo.md")
        self.assertEqual(sorted(guion.faltantes), sorted(DEFAULTS.keys()))
        self.assertEqual(guion.texto("saludo_encargado"), DEFAULTS["saludo_encargado"])

    def test_seccion_faltante_y_desconocida(self):
        d = directorio_temporal()
        p = d / "G.md"
        p.write_text(GUION_MINIMO, encoding="utf-8")
        guion = Guion.cargar(str(p))
        self.assertIn("presentacion", guion.faltantes)
        self.assertEqual(guion.desconocidas, ["seccion_inventada"])
        self.assertEqual(guion.texto("presentacion"), DEFAULTS["presentacion"])

    def test_render_placeholder_y_linea_vacia_se_omite(self):
        guion = Guion(dict(DEFAULTS), [], [])
        texto = guion.elegir("saludo_encargado", {"local_de": "de NETAA"})
        self.assertIn("de NETAA", texto)
        analisis = guion.elegir(
            "analisis",
            {"local": "NETAA", "tipo": "bar", "comuna": "Ñuñoa", "pregunta_slot": ""},
            0,
        )
        self.assertNotIn("{{", analisis)
        self.assertNotIn("pregunta_slot", analisis)
        self.assertIn("Ñuñoa", analisis)

    def test_variante_tu_cae_a_usted_si_no_existe(self):
        guion = Guion(dict(DEFAULTS), [], [])
        self.assertEqual(
            guion.variantes("saludo_encargado", tuteo=True),
            guion.variantes("saludo_encargado", tuteo=False),
        )
        self.assertNotEqual(
            guion.variantes("analisis", tuteo=True)[0],
            guion.variantes("analisis", tuteo=False)[0],
        )


if __name__ == "__main__":
    unittest.main()
