from __future__ import annotations

import unittest

from agente.intenciones import clasificar, usa_tuteo


class TestIntenciones(unittest.TestCase):
    def test_enojo(self):
        for t in ("No me webeen", "esto es una estafa", "ctm", "los voy a denunciar"):
            self.assertEqual(clasificar(t), "enojo", t)

    def test_optout(self):
        for t in ("No me escriban más", "dejen de escribir", "sácame de la lista", "STOP"):
            self.assertEqual(clasificar(t), "optout", t)

    def test_precio_y_plazos(self):
        for t in ("¿Cuánto cuesta?", "¿qué valores tienen?", "¿cuánto demora?",
                  "¿tienen planes mensuales?", "cuanto sale"):
            self.assertEqual(clasificar(t), "precio", t)

    def test_reunion(self):
        for t in ("mejor llámame", "podemos agendar una reunión", "¿a qué hora pueden?"):
            self.assertEqual(clasificar(t), "reunion", t)

    def test_acepto_explicito(self):
        for t in ("Ya, agendemos", "mándame la hora", "llámame el lunes", "confirmo"):
            self.assertEqual(clasificar(t), "acepto", t)

    def test_si_seguido_de_contenido_no_es_afirmacion(self):
        self.assertEqual(clasificar("Si uso fudo"), "contenido")
        self.assertEqual(clasificar("Sí, pero dime más"), "contenido")
        self.assertEqual(clasificar("Sí, dale"), "afirmacion")
        self.assertEqual(clasificar("dale"), "afirmacion")

    def test_no_esta(self):
        for t in ("No está", "está ocupado", "no lo puedo pasar", "no usa whatsapp"):
            self.assertEqual(clasificar(t), "no_esta", t)

    def test_soy_encargado(self):
        for t in ("Soy el dueño", "soy la encargada", "yo administro el local",
                  "hable conmigo"):
            self.assertEqual(clasificar(t), "soy_encargado", t)

    def test_pasa(self):
        for t in ("Diga nomás", "cuénteme", "¿qué se trata?", "hable"):
            self.assertEqual(clasificar(t), "pasa", t)

    def test_tiempo(self):
        for t in ("No tengo tiempo", "estoy ocupado", "ahora no puedo", "más tarde"):
            self.assertEqual(clasificar(t), "tiempo", t)

    def test_duda(self):
        for t in ("No sé", "lo voy a pensar", "ya tengo sistema", "no me convence"):
            self.assertEqual(clasificar(t), "duda", t)

    def test_que_es(self):
        for t in ("¿Qué es DämYa?", "¿qué es eso?", "¿qué ofrecen?"):
            self.assertEqual(clasificar(t), "que_es", t)

    def test_quien_y_origen(self):
        self.assertEqual(clasificar("¿Quién habla?"), "quien")
        self.assertEqual(clasificar("¿De dónde sacaste mi número?"), "origen")

    def test_afirmacion_negacion(self):
        self.assertEqual(clasificar("Sí, dale"), "afirmacion")
        self.assertEqual(clasificar("Ahora no, después"), "tiempo")
        self.assertEqual(clasificar("no me interesa"), "negacion")

    def test_contenido(self):
        self.assertEqual(clasificar("Restaurante"), "contenido")
        self.assertEqual(clasificar("Puente Alto"), "contenido")

    def test_usa_tuteo(self):
        self.assertTrue(usa_tuteo("dale, cuéntame"))
        self.assertTrue(usa_tuteo("¿tú me puedes ayudar?"))
        self.assertFalse(usa_tuteo("¿Podría darme información?"))


if __name__ == "__main__":
    unittest.main()
