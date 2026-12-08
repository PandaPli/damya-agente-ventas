from __future__ import annotations

import json
import threading
import unittest
import urllib.request

from agente.receptor_webhook import crear_servidor, extraer_entrantes

from tests.util import construir_agente, directorio_temporal


def payload_upsert(texto="Hola", jid="56900000001@s.whatsapp.net",
                   from_me=False, msg_id="EVO-1", evento="messages.upsert",
                   nombre="Tata"):
    return {
        "event": evento,
        "instance": "damya-ventas",
        "data": {
            "key": {"remoteJid": jid, "fromMe": from_me, "id": msg_id},
            "pushName": nombre,
            "message": {"conversation": texto},
            "messageTimestamp": 1733500000,
        },
    }


class TestExtraerEntrantes(unittest.TestCase):
    def test_payload_basico(self):
        entrantes = extraer_entrantes(payload_upsert())
        self.assertEqual(len(entrantes), 1)
        e = entrantes[0]
        self.assertEqual(e.telefono, "56900000001")
        self.assertEqual(e.texto, "Hola")
        self.assertEqual(e.evolution_id, "EVO-1")
        self.assertEqual(e.tipo, "texto")

    def test_evento_en_mayusculas_y_data_lista(self):
        p = payload_upsert(evento="MESSAGES_UPSERT")
        p["data"] = [p["data"], p["data"] | {"key": {"remoteJid": "56900000002@s.whatsapp.net", "fromMe": False, "id": "EVO-2"}}]
        entrantes = extraer_entrantes(p)
        self.assertEqual([e.evolution_id for e in entrantes], ["EVO-1", "EVO-2"])

    def test_ignora_from_me_y_grupos(self):
        self.assertEqual(extraer_entrantes(payload_upsert(from_me=True)), [])
        self.assertEqual(extraer_entrantes(payload_upsert(jid="120363@g.us")), [])

    def test_extended_text_y_ephemeral(self):
        p = payload_upsert()
        p["data"]["message"] = {"extendedTextMessage": {"text": "texto extendido"}}
        self.assertEqual(extraer_entrantes(p)[0].texto, "texto extendido")
        p["data"]["message"] = {
            "ephemeralMessage": {"message": {"conversation": "efímero"}}
        }
        self.assertEqual(extraer_entrantes(p)[0].texto, "efímero")

    def test_audio_queda_como_no_texto(self):
        p = payload_upsert()
        p["data"]["message"] = {"audioMessage": {"url": "..."}}
        e = extraer_entrantes(p)[0]
        self.assertEqual(e.tipo, "no_texto")


class TestServidorWebhook(unittest.TestCase):
    def setUp(self):
        self.agente = construir_agente(directorio_temporal())
        self.servidor = crear_servidor(self.agente, 0, "/webhook")
        self.puerto = self.servidor.server_address[1]
        self.hilo = threading.Thread(target=self.servidor.serve_forever, daemon=True)
        self.hilo.start()

    def tearDown(self):
        self.servidor.shutdown()
        self.servidor.server_close()

    def _post(self, payload: dict, ruta: str = "/webhook") -> tuple[int, dict]:
        datos = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.puerto}{ruta}",
            data=datos,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_ciclo_completo_responde_y_registra(self):
        status, cuerpo = self._post(payload_upsert("Hola"))
        self.assertEqual(status, 200)
        self.assertEqual(cuerpo["procesados"], 1)
        conv = self.agente.conversaciones.obtener("56900000001")
        self.assertEqual(conv["estado"], "pide_encargado")
        hist = self.agente.conversaciones.historial(conv["id"])
        self.assertEqual([m["direccion"] for m in hist], ["entrante", "saliente"])
        self.assertEqual(hist[1]["estado_envio"], "simulado")  # modo apagado
        self.assertIn("encargado o administrador", hist[1]["texto"])
        self.assertIn("La Picá", hist[1]["texto"])  # nombra el local de la ficha

    def test_netaa_es_numero_de_equipo_no_flujo_comercial(self):
        # NETAA (+56 9 4427 7770) es número interno desde el 8-dic: no flujo.
        status, cuerpo = self._post(payload_upsert("Hola", jid="56944277770@s.whatsapp.net", msg_id="EVO-NETAA"))
        self.assertEqual(status, 200)
        conv = self.agente.conversaciones.obtener("56944277770")
        self.assertIsNone(conv)  # no se creó conversación comercial
        eventos = [e for e in self._eventos() if e[1] == "mensaje_equipo"]
        self.assertEqual(len(eventos), 1)

    def _eventos(self):
        with self.agente.conversaciones._lock:
            return list(
                self.agente.conversaciones._con.execute(
                    "SELECT conversacion_id, tipo, detalle FROM eventos"
                )
            )

    def test_duplicado_no_reenvia(self):
        self._post(payload_upsert("Hola", msg_id="EVO-DUP"))
        status, cuerpo = self._post(payload_upsert("Hola", msg_id="EVO-DUP"))
        self.assertEqual(cuerpo["procesados"], 1)
        conv = self.agente.conversaciones.obtener("56900000001")
        entrantes = [m for m in self.agente.conversaciones.historial(conv["id"])
                     if m["direccion"] == "entrante"]
        self.assertEqual(len(entrantes), 1)

    def test_ruta_desconocida_404_y_json_malo_400(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self._post(payload_upsert(), ruta="/otra")
        self.assertEqual(ctx.exception.code, 404)
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.puerto}/webhook",
            data=b"no-json",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req, timeout=5)
        self.assertEqual(ctx.exception.code, 400)

    def test_salud(self):
        with urllib.request.urlopen(
            f"http://127.0.0.1:{self.puerto}/salud", timeout=5
        ) as resp:
            self.assertEqual(resp.status, 200)


if __name__ == "__main__":
    unittest.main()
