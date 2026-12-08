"""Máquina conversacional del agente.

Apertura fija (brief):
  inicio -> pide_encargado -> (esperando_encargado | pide_contacto)
  -> presentacion -> conversacion libre.

Conversación libre: sin menús numerados, con variantes de frases (nunca la
misma dos veces en una conversación), tuteo/usted según el prospecto, y
calificación "sin interrogar": los datos (sistema actual, locales, boleta)
se capturan del texto cuando aparecen y nunca se pregunta dos veces lo que
ya se sabe (la ficha del prospecto precarga esos datos).

Reglas duras:
- Escala a humano cuando pide precio exacto, pide reunión, se enoja, o junta
  3 intercambios sin avanzar. Precio/plazos NUNCA los da el agente.
- Antes de escalar por precio, responde "depende del local" y ofrece 15 min.
- Ante la duda insiste una vez con argumento concreto; a la segunda, cierra
  cortés y no vuelve a escribir.
- "No me escriban" marca no_contactar y silencia al agente para siempre.
- Tras escalar o descartar: silencio total.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field

from .guion import Guion
from .intenciones import clasificar, normalizar, usa_tuteo

ESTADOS_APERTURA = ("inicio", "pide_encargado", "esperando_encargado", "pide_contacto")
ESTADOS_CERRADOS = ("derivado_humano", "descartado")

MAX_SIN_AVANCE = 3

_RE_TELEFONO = re.compile(r"\d[\d\s+()-]{6,}\d")
_RE_SISTEMA = re.compile(
    r"\b(excel|papel|cuaderno|a mano|a la antigua|punto de venta|pos|toteat|"
    r"fudo|maxirest|software|programa|sistema|comanda|comandas)\b"
)
_RE_LOCALES = re.compile(
    r"\b(un|uno|una|dos|tres|cuatro|cinco|seis|varios|varias|\d+)\s+"
    r"(local|locales|sucursal|sucursales)\b"
    r"|^(uno|una|un solo|una sola|dos|tres|varios|varias)\b|\bcadena\b"
)
_RE_BOLETA = re.compile(r"\b(boleta|factura|facturacion|sii)\b")


@dataclass
class Resultado:
    respuestas: list[str] = field(default_factory=list)
    estado: str = "inicio"
    datos: dict = field(default_factory=dict)
    intercambios_sin_avance: int = 0
    escalada: bool = False
    motivo_escala: str | None = None
    no_contactar: bool = False
    eventos: list[str] = field(default_factory=list)


class Cerebro:
    def __init__(self, guion: Guion, muestra_carta_url: str = "") -> None:
        self.guion = guion
        self.muestra_carta_url = muestra_carta_url

    # ---------- entrada principal ----------

    def responder(self, conv: dict, texto: str, tipo: str = "texto",
                  historial: list[dict] | None = None) -> Resultado:
        estado = conv.get("estado") or "inicio"
        datos = dict(conv.get("datos") or {})
        r = Resultado(
            estado=estado,
            datos=datos,
            intercambios_sin_avance=int(conv.get("intercambios_sin_avance") or 0),
        )
        if estado in ESTADOS_CERRADOS:
            r.eventos.append("mensaje_en_estado_cerrado")
            return r

        if usa_tuteo(texto):
            datos["_tuteo"] = True

        if tipo == "no_texto":
            r.respuestas = [self._elegir(r, conv, "respuesta_no_texto", historial)]
            return self._sin_avance(r, conv, historial)

        intencion = clasificar(texto)

        # --- reglas globales (cualquier estado abierto) ---
        if intencion == "enojo":
            r.respuestas = [self._elegir(r, conv, "respuesta_enojo", historial)]
            r.no_contactar = True
            return self._escalar(r, "se enojó / malas palabras")
        if intencion == "optout":
            r.respuestas = [self._elegir(r, conv, "despedida_optout", historial)]
            r.no_contactar = True
            r.estado = "descartado"
            r.eventos.append("optout")
            return r
        if intencion == "precio":
            r.respuestas = [self._elegir(r, conv, "respuesta_precio", historial)]
            return self._escalar(r, "pidió precio, valores o plazos")
        if intencion == "acepto":
            r.respuestas = [self._elegir(r, conv, "respuesta_reunion", historial)]
            return self._escalar(r, "aceptó reunión/llamada con Don Ro")
        if intencion == "reunion":
            r.respuestas = [self._elegir(r, conv, "respuesta_reunion", historial)]
            return self._escalar(r, "pidió información de reunión")
        if intencion in ("quien", "origen"):
            clave = "quien_habla" if intencion == "quien" else "respuesta_origen"
            respuesta = self._elegir(r, conv, clave, historial)
            continuacion = self._continuacion(r, conv, historial)
            r.respuestas = [respuesta + ("\n" + continuacion if continuacion else "")]
            if estado == "inicio":
                r.estado = "pide_encargado"
            return self._sin_avance(r, conv, historial)
        if intencion == "tiempo":
            r.respuestas = [self._elegir(r, conv, "sin_tiempo", historial)]
            if estado == "conversacion":
                datos["_fase"] = "propuesta"
            return self._avance(r)

        # --- apertura fija ---
        if estado == "inicio":
            r.respuestas = [self._elegir(r, conv, "saludo_encargado", historial)]
            r.estado = "pide_encargado"
            return self._avance(r)

        if estado == "pide_encargado":
            if intencion in ("soy_encargado", "pasa"):
                return self._a_presentacion(r, conv, historial)
            if intencion in ("no_esta", "negacion"):
                r.respuestas = [self._elegir(r, conv, "pide_contacto", historial)]
                r.estado = "pide_contacto"
                return self._avance(r)
            if intencion == "afirmacion":
                r.respuestas = [self._elegir(r, conv, "quedo_atento", historial)]
                r.estado = "esperando_encargado"
                return self._avance(r)
            if intencion == "que_es":
                r.respuestas = [self._elegir(r, conv, "que_es", historial)]
                return self._sin_avance(r, conv, historial)
            # duda o contenido: no se abandona, se presenta igual
            return self._a_presentacion(r, conv, historial)

        if estado == "esperando_encargado":
            if intencion in ("no_esta", "negacion"):
                r.respuestas = [self._elegir(r, conv, "pide_contacto", historial)]
                r.estado = "pide_contacto"
                return self._avance(r)
            if intencion == "afirmacion":
                r.respuestas = [self._elegir(r, conv, "quedo_atento", historial)]
                return self._sin_avance(r, conv, historial)
            return self._a_presentacion(r, conv, historial)

        if estado == "pide_contacto":
            if _RE_TELEFONO.search(texto):
                datos["dato_contacto"] = texto.strip()
                r.eventos.append("dejo_contacto_directo")
            # se consiga o no el contacto, la conversación sigue aquí mismo
            return self._a_presentacion(r, conv, historial)

        # --- conversación libre ---
        if estado == "conversacion":
            return self._conversar(r, conv, texto, intencion, historial)

        r.respuestas = [self._elegir(r, conv, "respuesta_reunion", historial)]
        return self._escalar(r, f"estado desconocido '{estado}'")

    # ---------- conversación libre ----------

    def _conversar(self, r: Resultado, conv: dict, texto: str, intencion: str,
                   historial: list[dict] | None) -> Resultado:
        datos = r.datos
        fase = datos.get("_fase") or "presentado"
        capturado = (
            self._capturar_slots(datos, texto)
            if intencion in ("contenido", "duda")
            else None
        )
        if capturado:
            r.eventos.append(f"dato_capturado:{capturado}")

        if intencion == "que_es":
            r.respuestas = [self._elegir(r, conv, "que_es", historial)]
            return self._sin_avance(r, conv, historial)

        if intencion in ("afirmacion", "soy_encargado", "pasa"):
            if fase == "presentado":
                r.respuestas = [self._elegir(r, conv, "analisis", historial)]
                datos["_fase"] = "analisis"
                return self._avance(r)
            if fase == "analisis":
                r.respuestas = [self._elegir(r, conv, "propuesta", historial)]
                datos["_fase"] = "propuesta"
                return self._avance(r)
            r.respuestas = [self._elegir(r, conv, "respuesta_reunion", historial)]
            return self._escalar(r, "aceptó reunión/llamada con Don Ro")

        if intencion in ("duda", "negacion"):
            dudas = int(datos.get("_dudas") or 0) + 1
            datos["_dudas"] = dudas
            if dudas == 1:
                r.respuestas = [
                    self._elegir(r, conv, "duda", historial),
                    self._elegir(r, conv, "propuesta", historial),
                ]
                datos["_fase"] = "propuesta"
                return self._avance(r)
            r.respuestas = [self._elegir(r, conv, "cierre_descartado", historial)]
            r.no_contactar = True
            r.estado = "descartado"
            r.eventos.append("descartado_tras_dudas")
            return r

        # contenido
        if _RE_TELEFONO.search(texto) and not datos.get("dato_contacto"):
            datos["dato_contacto"] = texto.strip()
            r.eventos.append("dejo_dato_contacto")

        if fase == "presentado":
            r.respuestas = [self._elegir(r, conv, "analisis", historial)]
            datos["_fase"] = "analisis"
            return self._avance(r)
        if fase == "analisis":
            respuestas = []
            if capturado:
                respuestas.append(self._elegir(r, conv, "ack", historial))
            respuestas.append(self._elegir(r, conv, "propuesta", historial))
            r.respuestas = respuestas
            datos["_fase"] = "propuesta"
            return self._avance(r)
        # fase propuesta: lo que escriba se toma como dato y pasa a humano
        if capturado:
            r.respuestas = [self._elegir(r, conv, "ack", historial)]
            return self._avance(r)
        datos.setdefault("dato_contacto", texto.strip())
        r.respuestas = [self._elegir(r, conv, "respuesta_reunion", historial)]
        return self._escalar(r, "dejó dato para que lo llame Don Ro")

    # ---------- helpers ----------

    def _a_presentacion(self, r: Resultado, conv: dict,
                        historial: list[dict] | None) -> Resultado:
        r.respuestas = [self._elegir(r, conv, "presentacion", historial)]
        r.estado = "conversacion"
        r.datos["_fase"] = "presentado"
        return self._avance(r)

    def _capturar_slots(self, datos: dict, texto: str) -> str | None:
        """Guarda el primer dato de calificación que aparezca en el texto.
        Nunca pisa un dato ya conocido (regla: no preguntar dos veces)."""
        t = normalizar(texto)
        if not datos.get("sistema_actual") and _RE_SISTEMA.search(t):
            datos["sistema_actual"] = texto.strip()
            return "sistema_actual"
        if not datos.get("locales") and _RE_LOCALES.search(t):
            datos["locales"] = texto.strip()
            return "locales"
        if not datos.get("boleta") and _RE_BOLETA.search(t):
            datos["boleta"] = texto.strip()
            return "boleta"
        return None

    def _pregunta_slot(self, datos: dict, historial: list[dict] | None,
                       r: Resultado, conv: dict) -> str:
        """Una sola pregunta, solo si falta el dato (calificar sin interrogar)."""
        for slot, clave in (
            ("sistema_actual", "pregunta_sistema"),
            ("locales", "pregunta_locales"),
            ("boleta", "pregunta_boleta"),
        ):
            if not datos.get(slot):
                return self._elegir(r, conv, clave, historial)
        return ""

    def _continuacion(self, r: Resultado, conv: dict,
                      historial: list[dict] | None) -> str:
        estado = r.estado
        if estado in ("inicio", "pide_encargado", "esperando_encargado"):
            return self._elegir(r, conv, "saludo_encargado", historial)
        if estado == "pide_contacto":
            return self._elegir(r, conv, "pide_contacto", historial)
        if estado == "conversacion":
            fase = r.datos.get("_fase") or "presentado"
            if fase in ("presentado", "analisis"):
                return self._pregunta_slot(r.datos, historial, r, conv)
            return self._elegir(r, conv, "propuesta", historial)
        return ""

    def _valores(self, conv: dict) -> dict[str, str]:
        datos = conv.get("datos") or {}
        local = (datos.get("local") or conv.get("nombre") or "").strip()
        return {
            "local": local or "su local",
            "local_de": f"de {local}" if local else "del local",
            "tipo": (datos.get("tipo") or "").strip() or "un negocio de comida",
            "comuna": (datos.get("comuna") or "").strip() or "la zona",
            "sistema": (datos.get("sistema_actual") or "").strip(),
            "nombre": (conv.get("nombre") or "").strip(),
            "carta_url": self.muestra_carta_url,
        }

    def _elegir(self, r: Resultado, conv: dict, clave: str,
                historial: list[dict] | None) -> str:
        """Elige una variante no usada en esta conversación y no enviada ya
        (regla: nunca sonar a plantilla). La semilla es el teléfono, así dos
        conversaciones distintas parten con variantes distintas."""
        tuteo = bool(r.datos.get("_tuteo"))
        variantes = self.guion.variantes(clave, tuteo=tuteo)
        usados = r.datos.setdefault("_usados", {}).setdefault(clave, [])
        dichos = {
            (m.get("texto") or "").strip()
            for m in (historial or [])
            if m.get("direccion") == "saliente"
        }
        semilla_digest = hashlib.sha1(
            str(conv.get("telefono") or "").encode("utf-8")
        ).digest()
        semilla = (
            int.from_bytes(semilla_digest[0:8], "big")
            ^ int.from_bytes(semilla_digest[8:16], "big")
            ^ int.from_bytes(semilla_digest[16:24], "big")
        )
        valores = self._valores({**conv, "datos": r.datos})
        if any("{{pregunta_slot}}" in v or "{{ pregunta_slot }}" in v for v in variantes):
            valores["pregunta_slot"] = self._pregunta_slot(r.datos, historial, r, conv)
        n = len(variantes)
        for paso in range(n):
            idx = (semilla + len(usados) + paso) % n
            if idx in usados:
                continue
            texto = self.guion.elegir(clave, valores, idx, tuteo=tuteo)
            if texto.strip() in dichos:
                continue
            usados.append(idx)
            return texto
        idx = (semilla + len(usados)) % n
        usados.append(idx)
        return self.guion.elegir(clave, valores, idx, tuteo=tuteo)

    def _avance(self, r: Resultado) -> Resultado:
        r.intercambios_sin_avance = 0
        return r

    def _sin_avance(self, r: Resultado, conv: dict,
                    historial: list[dict] | None = None) -> Resultado:
        r.intercambios_sin_avance += 1
        if r.intercambios_sin_avance >= MAX_SIN_AVANCE:
            r.respuestas = [self._elegir(r, conv, "escala_sin_avance", historial)]
            return self._escalar(r, f"{MAX_SIN_AVANCE} intercambios sin avanzar")
        return r

    def _escalar(self, r: Resultado, motivo: str) -> Resultado:
        r.estado = "derivado_humano"
        r.escalada = True
        r.motivo_escala = motivo
        r.eventos.append(f"escalado:{motivo}")
        return r
