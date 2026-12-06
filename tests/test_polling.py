from __future__ import annotations

import unittest

from agente.receptor_polling import ReceptorPolling

from tests.util import TransporteFalso, construir_agente, directorio_temporal

JID = "56900000001@s.whatsapp.net"


def mensaje(mid, texto, from_me=False, ts=100):
    return {
        "key": {"remoteJid": JID, "fromMe": from_me, "id": mid},
        "message": {"conversation": texto},
        "messageTimestamp": ts,
    }


class TestPolling(unittest.TestCase):
    def setUp(self):
        self.dir = directorio_temporal()
        self.transporte = TransporteFalso(
            respuestas={
                "/chat/findChats": (True, 200, [{"remoteJid": JID}]),
                "/chat/findMessages": (True, 200, {"messages": {"records": []}}),
            }
        )
        self.agente = construir_agente(self.dir, transporte=self.transporte)
        from agente.config import Config
        from agente.evolution import ClienteEvolution

        config = Config(
            evolution_api_url="http://evo:8080",
            evolution_api_key="k",
            evolution_instance="damya-ventas",
        )
        self.cliente = ClienteEvolution(config, transporte=self.transporte)
        self.polling = ReceptorPolling(self.agente, self.cliente, intervalo_seg=5)

    def _poner_mensajes(self, mensajes):
        self.transporte.respuestas["/chat/findMessages"] = (
            True, 200, {"messages": {"records": mensajes}},
        )

    def test_linea_base_no_responde_historicos(self):
        self._poner_mensajes([mensaje("M1", "Hola antiguo"), mensaje("M2", "otro", ts=101)])
        self.polling._ciclo()  # primera pasada: línea base
        self.assertIsNone(self.agente.conversaciones.obtener("56900000001"))
        self.assertTrue(self.agente.conversaciones.ya_visto("M1"))

    def test_solo_responde_mensajes_nuevos(self):
        self._poner_mensajes([mensaje("M1", "Hola antiguo")])
        self.polling._ciclo()  # línea base
        self._poner_mensajes([mensaje("M1", "Hola antiguo"), mensaje("M2", "Hola", ts=200)])
        self.polling._ciclo()  # llega M2 nuevo
        conv = self.agente.conversaciones.obtener("56900000001")
        self.assertIsNotNone(conv)
        self.assertEqual(conv["estado"], "pide_encargado")
        # tercera pasada: nada nuevo, no se repite respuesta
        self.polling._ciclo()
        hist = self.agente.conversaciones.historial(conv["id"])
        entrantes = [m for m in hist if m["direccion"] == "entrante"]
        self.assertEqual(len(entrantes), 1)

    def test_ignora_from_me(self):
        self.polling._ciclo()  # línea base vacía
        self._poner_mensajes([mensaje("M9", "mensaje mío", from_me=True)])
        self.polling._ciclo()
        self.assertIsNone(self.agente.conversaciones.obtener("56900000001"))


if __name__ == "__main__":
    unittest.main()
