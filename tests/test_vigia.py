"""Fix 4 (8-dic): vigía de silencio — avisa por Telegram si pasan 12 h sin
mensajes entrantes, sin repetir, y se puede apagar."""
from __future__ import annotations

import logging
import unittest
from datetime import datetime, timedelta

from agente.config import Config
from agente.db import BaseConversaciones
from agente.main import _armar_vigia
from agente.vigia_silencio import VigiaSilencio

from tests.util import construir_agente, directorio_temporal

MENSAJE_ESPERADO = "Sin mensajes entrantes desde hace 12 h — revisar webhook"


class TelegramFalso:
    def __init__(self, falla: bool = False):
        self.mensajes: list[str] = []
        self.falla = falla
        self.configurado = True

    def enviar(self, texto: str) -> bool:
        if self.falla:
            return False
        self.mensajes.append(texto)
        return True


class TestVigiaSilencio(unittest.TestCase):
    def setUp(self):
        self.dir = directorio_temporal()
        self.base = BaseConversaciones(str(self.dir / "conv.db"))
        self.telegram = TelegramFalso()
        self.vigia = VigiaSilencio(self.base, self.telegram, horas=12, intervalo_min=15)

    def tearDown(self):
        self.base.cerrar()

    def _entrante(self, hace_horas: float) -> None:
        conv = self.base.obtener_o_crear("56900000001")
        self.base.registrar_entrante(conv["id"], "hola", f"EVO-{hace_horas}")
        vieja = (datetime.now() - timedelta(hours=hace_horas)).isoformat(timespec="seconds")
        with self.base._lock, self.base._con:
            self.base._con.execute(
                "UPDATE mensajes SET creado_en = ? WHERE evolution_id = ?",
                (vieja, f"EVO-{hace_horas}"),
            )

    def test_base_vacia_dispara(self):
        self.assertTrue(self.vigia.revisar_ahora())
        self.assertEqual(self.telegram.mensajes, [MENSAJE_ESPERADO])

    def test_mensajes_recientes_no_dispara(self):
        self._entrante(hace_horas=1)
        self.assertFalse(self.vigia.revisar_ahora())
        self.assertEqual(self.telegram.mensajes, [])

    def test_mensaje_antiguo_dispara(self):
        self._entrante(hace_horas=13)
        self.assertTrue(self.vigia.revisar_ahora())
        self.assertEqual(self.telegram.mensajes, [MENSAJE_ESPERADO])

    def test_no_repite_dentro_del_periodo(self):
        self.assertTrue(self.vigia.revisar_ahora())
        self.assertFalse(self.vigia.revisar_ahora())  # misma pasada, 12 h después recién
        self.assertEqual(len(self.telegram.mensajes), 1)
        # pasado el período, vuelve a avisar
        despues = datetime.now() + timedelta(hours=13)
        self.assertTrue(self.vigia.revisar_ahora(ahora=despues))
        self.assertEqual(len(self.telegram.mensajes), 2)

    def test_si_telegram_falla_no_marca_y_reintenta(self):
        vigia = VigiaSilencio(self.base, TelegramFalso(falla=True))
        self.assertFalse(vigia.revisar_ahora())
        self.assertIsNone(self.base.ultimo_evento("alerta_silencio"))
        self.assertTrue(self.vigia.revisar_ahora())  # el siguiente sí sale


class TestVigiaCableado(unittest.TestCase):
    """La vigía solo se arma con MODO_ENVIO=real + Telegram + VIGIA_SILENCIO."""

    def _agente(self, **kwargs):
        agente = construir_agente(directorio_temporal())
        for clave, valor in kwargs.items():
            object.__setattr__(agente.config, clave, valor)
        return agente

    def test_modo_apagado_no_arma_vigia(self):
        agente = self._agente(modo_envio="apagado", vigia_activo=True)
        agente.telegram = TelegramFalso()
        self.assertIsNone(_armar_vigia(agente.config, agente, logging.getLogger("t")))

    def test_modo_real_sin_telegram_no_arma_vigia(self):
        agente = self._agente(modo_envio="real", vigia_activo=True)
        agente.telegram = None
        self.assertIsNone(_armar_vigia(agente.config, agente, logging.getLogger("t")))

    def test_vigia_apagada_por_configuracion(self):
        agente = self._agente(modo_envio="real", vigia_activo=False)
        agente.telegram = TelegramFalso()
        self.assertIsNone(_armar_vigia(agente.config, agente, logging.getLogger("t")))

    def test_modo_real_con_telegram_arma_vigia(self):
        agente = self._agente(modo_envio="real", vigia_activo=True)
        agente.telegram = TelegramFalso()
        vigia = _armar_vigia(agente.config, agente, logging.getLogger("t"))
        self.assertIsNotNone(vigia)
        vigia.detener()

    def test_config_lee_variables_de_entorno(self):
        import os
        viejo = {k: os.environ.get(k) for k in ("VIGIA_SILENCIO", "VIGIA_SILENCIO_HORAS", "NUMEROS_EQUIPO")}
        try:
            os.environ["VIGIA_SILENCIO"] = "false"
            os.environ["VIGIA_SILENCIO_HORAS"] = "6"
            os.environ["NUMEROS_EQUIPO"] = "56911112222"
            config = Config.desde_entorno()
            self.assertFalse(config.vigia_activo)
            self.assertEqual(config.vigia_horas, 6)
            self.assertIn("56911112222", config.numeros_equipo())
        finally:
            for k, v in viejo.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


if __name__ == "__main__":
    unittest.main()
