from __future__ import annotations

import unittest

from agente.despachador import Despachador
from agente.config import Config
from agente.evolution import ClienteEvolution

from tests.util import TransporteFalso


def cliente_con_transporte(transporte):
    config = Config(
        evolution_api_url="http://evo:8080",
        evolution_api_key="k",
        evolution_instance="damya-ventas",
    )
    return ClienteEvolution(config, transporte=transporte), config


class TestDespachador(unittest.TestCase):
    def test_apagado_jamas_llama_a_evolution(self):
        t = TransporteFalso()
        cliente, config = cliente_con_transporte(t)
        desp = Despachador(config.__class__(**{**config.__dict__, "modo_envio": "apagado"}), cliente)
        estado, evo_id = desp.enviar("56900000001", "hola")
        self.assertEqual(estado, "simulado")
        self.assertIsNone(evo_id)
        self.assertEqual(t.llamadas, [])

    def test_prueba_solo_numero_prueba(self):
        t = TransporteFalso()
        cliente, config = cliente_con_transporte(t)
        cfg = config.__class__(**{**config.__dict__, "modo_envio": "prueba",
                                  "numero_prueba": "+56 9 0000 0001"})
        desp = Despachador(cfg, cliente)
        estado, _ = desp.enviar("56900000001", "hola")  # sí es el número de prueba
        self.assertEqual(estado, "enviado")
        self.assertEqual(len(t.llamadas), 1)
        estado, _ = desp.enviar("56999999999", "hola")  # no es: simulado
        self.assertEqual(estado, "simulado")
        self.assertEqual(len(t.llamadas), 1)

    def test_real_envia_con_payload_documentado(self):
        t = TransporteFalso()
        cliente, config = cliente_con_transporte(t)
        cfg = config.__class__(**{**config.__dict__, "modo_envio": "real"})
        desp = Despachador(cfg, cliente)
        estado, evo_id = desp.enviar("9 0000 0001", "hola")
        self.assertEqual(estado, "enviado")
        self.assertEqual(evo_id, "FAKE-ID-1")
        metodo, path, payload = t.llamadas[0]
        self.assertEqual(metodo, "POST")
        self.assertEqual(path, "/message/sendText/damya-ventas")
        self.assertEqual(payload, {"number": "56900000001", "text": "hola"})

    def test_error_de_red_devuelve_error_sin_excepcion(self):
        def transporte_roto(metodo, path, payload):
            return False, 0, {"error": "sin conexión"}

        cliente, config = cliente_con_transporte(transporte_roto)
        cfg = config.__class__(**{**config.__dict__, "modo_envio": "real"})
        desp = Despachador(cfg, cliente)
        estado, evo_id = desp.enviar("56900000001", "hola")
        self.assertEqual(estado, "error")
        self.assertIsNone(evo_id)


if __name__ == "__main__":
    unittest.main()
