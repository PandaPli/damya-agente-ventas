from __future__ import annotations

import re
import unittest

from agente.cerebro import Cerebro
from agente.guion import DEFAULTS, Guion


def conv(estado="inicio", datos=None, sin_avance=0, telefono="56944277770",
         nombre=None):
    return {
        "estado": estado,
        "datos": datos if datos is not None else {},
        "intercambios_sin_avance": sin_avance,
        "telefono": telefono,
        "nombre": nombre,
    }


NETAA = {"local": "NETAA"}


class TestApertura(unittest.TestCase):
    """Apertura fija del brief: saludar y pedir al encargado, nombrando el local."""

    def setUp(self):
        self.cerebro = Cerebro(Guion(dict(DEFAULTS), [], []))

    def test_saludo_pide_encargado_y_nombra_el_local(self):
        r = self.cerebro.responder(conv(datos=dict(NETAA)), "Hola")
        self.assertEqual(r.estado, "pide_encargado")
        self.assertIn("encargado o administrador de NETAA", r.respuestas[0])

    def test_saludo_sin_ficha_no_inventa_local(self):
        r = self.cerebro.responder(conv(), "Hola")
        self.assertIn("del local", r.respuestas[0])
        self.assertNotIn("None", r.respuestas[0])

    def test_si_pasan_al_encargado_presenta_con_analisis(self):
        r = self.cerebro.responder(conv("pide_encargado", dict(NETAA)), "Sí, soy el dueño")
        self.assertEqual(r.estado, "conversacion")
        self.assertEqual(r.datos["_fase"], "presentado")
        self.assertIn("análisis hecho de NETAA", r.respuestas[0])
        self.assertIn("agente de ventas de DämYa", r.respuestas[0])

    def test_si_dice_diga_sigue_en_el_mismo_whatsapp(self):
        r = self.cerebro.responder(conv("pide_encargado", dict(NETAA)), "Diga nomás")
        self.assertEqual(r.estado, "conversacion")

    def test_si_no_esta_pide_contacto(self):
        r = self.cerebro.responder(conv("pide_encargado", dict(NETAA)), "No está")
        self.assertEqual(r.estado, "pide_contacto")
        self.assertIn("contacto directo", r.respuestas[0])

    def test_pide_contacto_no_abandona(self):
        r = self.cerebro.responder(conv("pide_contacto", dict(NETAA)), "No, no lo tengo")
        self.assertEqual(r.estado, "conversacion")
        self.assertIn("análisis", r.respuestas[0])

    def test_pide_contacto_guarda_numero_si_lo_dan(self):
        r = self.cerebro.responder(
            conv("pide_contacto", dict(NETAA)), "Escríbele al +56 9 1234 5678"
        )
        self.assertEqual(r.datos["dato_contacto"], "Escríbele al +56 9 1234 5678")
        self.assertEqual(r.estado, "conversacion")

    def test_quedo_atento_y_despues_presenta(self):
        r1 = self.cerebro.responder(conv("pide_encargado", dict(NETAA)), "Sí, espere")
        self.assertEqual(r1.estado, "esperando_encargado")
        r2 = self.cerebro.responder(
            conv("esperando_encargado", dict(r1.datos)), "Hola, soy el administrador"
        )
        self.assertEqual(r2.estado, "conversacion")
        self.assertIn("análisis", r2.respuestas[0])

    def test_quedo_atento_no_repite_variante(self):
        r1 = self.cerebro.responder(conv("pide_encargado", dict(NETAA)), "Sí, espere")
        r2 = self.cerebro.responder(
            conv("esperando_encargado", dict(r1.datos)), "dale"
        )
        self.assertNotEqual(r1.respuestas[0], r2.respuestas[0])


class TestConversacion(unittest.TestCase):
    def setUp(self):
        self.cerebro = Cerebro(Guion(dict(DEFAULTS), [], []))

    def test_flujo_completo_hasta_escalar(self):
        c = conv("conversacion", dict(NETAA, _fase="presentado"))
        r = self.cerebro.responder(c, "Cuéntame")
        self.assertEqual(r.datos["_fase"], "analisis")
        self.assertIn("NETAA", r.respuestas[0])

        r = self.cerebro.responder(conv("conversacion", dict(r.datos)), "Usamos Excel y comandas en papel")
        self.assertEqual(r.datos["sistema_actual"], "Usamos Excel y comandas en papel")
        self.assertEqual(r.datos["_fase"], "propuesta")
        self.assertTrue(any("15 minutos" in x for x in r.respuestas))

        r = self.cerebro.responder(conv("conversacion", dict(r.datos)), "Ya, agendemos")
        self.assertEqual(r.estado, "derivado_humano")
        self.assertTrue(r.escalada)

    def test_analisis_usa_ficha_y_pregunta_solo_lo_que_falta(self):
        datos = dict(NETAA, tipo="pizzería", comuna="Providencia",
                     sistema_actual="Excel", _fase="presentado")
        r = self.cerebro.responder(conv("conversacion", datos), "Cuéntame")
        texto = r.respuestas[0]
        self.assertIn("pizzería", texto)
        self.assertIn("Providencia", texto)
        # sistema ya se sabe: no se pregunta; lo que falta es locales
        self.assertNotIn("a la antigua", texto)
        self.assertIn("local", texto.lower())

    def test_no_pregunta_dos_veces_lo_mismo(self):
        c = conv("conversacion", dict(NETAA, _fase="presentado"))
        r = self.cerebro.responder(c, "La caja la llevamos en Excel")
        self.assertIn("sistema_actual", r.datos)
        # la pregunta que sigue no puede ser de sistema (ya respondida)
        self.assertNotIn("comandas, en papel o con algo digital", r.respuestas[-1])
        self.assertNotIn("para la caja", r.respuestas[-1])

    def test_dos_conversaciones_no_reciben_el_mismo_mensaje(self):
        textos = set()
        for i in range(8):
            c = conv("conversacion", dict(NETAA, _fase="presentado"),
                     telefono=f"569000001{i:02d}")
            r = self.cerebro.responder(c, "Cuéntame")
            textos.add(r.respuestas[0])
        self.assertGreater(len(textos), 1)

    def test_tuteo_cuando_el_prospecto_tutea(self):
        c = conv("conversacion", dict(NETAA, _fase="presentado"))
        r = self.cerebro.responder(c, "dale, cuéntame")
        self.assertTrue(r.datos["_tuteo"])
        self.assertTrue(
            r.respuestas[0].startswith("Mira lo que encontré")
            or r.respuestas[0].startswith("Te cuento lo que vi")
        )


class TestEscalaciones(unittest.TestCase):
    def setUp(self):
        self.cerebro = Cerebro(Guion(dict(DEFAULTS), [], []))

    def test_precio_no_esquiva_y_escala(self):
        r = self.cerebro.responder(conv("conversacion", dict(NETAA, _fase="analisis")),
                                   "¿Cuánto cuesta?")
        self.assertTrue(r.escalada)
        self.assertIn("precio", r.motivo_escala)
        self.assertIn("Depende del local", r.respuestas[0])
        self.assertIn("15 minutos", r.respuestas[0])

    def test_escala_por_plazos(self):
        r = self.cerebro.responder(conv("conversacion"), "¿Cuánto demora la implementación?")
        self.assertTrue(r.escalada)

    def test_escala_por_reunion(self):
        r = self.cerebro.responder(conv("conversacion"), "Mejor llámame")
        self.assertTrue(r.escalada)

    def test_enojo_escala_y_bloquea(self):
        r = self.cerebro.responder(conv("conversacion"), "No me webeen, estafa")
        self.assertTrue(r.escalada)
        self.assertTrue(r.no_contactar)

    def test_optout_bloquea_sin_escalar(self):
        r = self.cerebro.responder(conv("pide_encargado"), "No me escriban más")
        self.assertFalse(r.escalada)
        self.assertTrue(r.no_contactar)
        self.assertEqual(r.estado, "descartado")

    def test_duda_insiste_una_vez_con_argumento(self):
        c = conv("conversacion", dict(NETAA, _fase="analisis"))
        r = self.cerebro.responder(c, "No sé, lo voy a pensar")
        self.assertFalse(r.escalada)
        self.assertEqual(len(r.respuestas), 2)  # argumento + propuesta
        self.assertEqual(r.datos["_fase"], "propuesta")
        r2 = self.cerebro.responder(conv("conversacion", dict(r.datos)), "Es que no me convence")
        self.assertEqual(r2.estado, "descartado")
        self.assertTrue(r2.no_contactar)

    def test_sin_tiempo_ofrece_15_minutos(self):
        r = self.cerebro.responder(conv("conversacion"), "No tengo tiempo")
        self.assertFalse(r.escalada)
        self.assertIn("15 minutos", r.respuestas[0])

    def test_tres_sin_avance_escala(self):
        r1 = self.cerebro.responder(conv("conversacion"), "¿Qué es eso?")
        self.assertFalse(r1.escalada)
        r2 = self.cerebro.responder(conv("conversacion", dict(r1.datos), sin_avance=1), "¿Qué es DämYa?")
        r3 = self.cerebro.responder(conv("conversacion", dict(r2.datos), sin_avance=2), "¿Qué ofrecen?")
        self.assertTrue(r3.escalada)
        self.assertIn("sin avanzar", r3.motivo_escala)

    def test_dato_en_propuesta_escala_con_dato(self):
        c = conv("conversacion", dict(NETAA, _fase="propuesta"))
        r = self.cerebro.responder(c, "Soy Pedro, mi número es +56 9 5555 4444")
        self.assertTrue(r.escalada)
        self.assertEqual(r.datos["dato_contacto"], "Soy Pedro, mi número es +56 9 5555 4444")

    def test_silencio_tras_escalar_o_descartar(self):
        for estado in ("derivado_humano", "descartado"):
            r = self.cerebro.responder(conv(estado), "hola de nuevo")
            self.assertEqual(r.respuestas, [], estado)


class TestReglasDeContenido(unittest.TestCase):
    def test_guion_sin_precios_plazos_ni_menu_numerado(self):
        for clave, texto in DEFAULTS.items():
            self.assertNotIn("$", texto, clave)
            self.assertNotIn("UF", texto, clave)
            self.assertNotIn("gratis", texto.lower(), clave)
            for linea in texto.splitlines():
                self.assertIsNone(
                    re.match(r"^\s*\d+[\).]\s", linea),
                    f"menú numerado prohibido en {clave}: {linea}",
                )

    def test_mensaje_no_texto(self):
        cerebro = Cerebro(Guion(dict(DEFAULTS), [], []))
        r = cerebro.responder(conv("conversacion"), "[mensaje no_texto]", tipo="no_texto")
        self.assertIn("audios", r.respuestas[0])


if __name__ == "__main__":
    unittest.main()
