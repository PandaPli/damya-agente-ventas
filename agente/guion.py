"""Carga del guion de ventas desde GUION.md.

Don Ro edita GUION.md sin tocar código: cada mensaje del agente es una
sección `## clave` en minúsculas y el texto bajo el título es lo que se
envía. Dentro de una sección, las líneas con `---` separan VARIANTES del
mismo mensaje: el agente elige una distinta en cada conversación y nunca
repite variante dentro de la misma conversación (regla "no sonar a plantilla").

Las claves terminadas en `_tu` son la versión en tuteo; si no existen, se usa
la versión en usted. Si falta el archivo o una sección, se usa DEFAULTS y
queda aviso en el log.

Placeholders disponibles (según la sección): {{local}}, {{local_de}},
{{tipo}}, {{comuna}}, {{sistema}}, {{nombre}}, {{carta_url}},
{{pregunta_slot}}.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path

log = logging.getLogger(__name__)

SEPARADOR_VARIANTES = "---"

# Textos por defecto. GUION.md los sobrescribe sección por sección.
# Variantes separadas por líneas con ---.
DEFAULTS: dict[str, str] = {
    # --- apertura fija (brief) ---
    "saludo_encargado": (
        "Hola, buenas. ¿Podría comunicarme con el encargado o administrador "
        "{{local_de}}?"
    ),
    "pide_contacto": (
        "Entiendo. ¿Me podría dar el contacto directo de quien administra?"
    ),
    "quedo_atento": (
        "Perfecto, quedo atento.\n"
        "---\n"
        "Ya, muchas gracias. Quedo atento entonces."
    ),
    "presentacion": (
        "Le cuento: soy agente de ventas de DämYa y vengo con un análisis "
        "hecho de {{local}}. ¿Le parece si le muestro en dos minutos qué "
        "encontré y usted me dice si le sirve?"
    ),
    # --- conversación libre ---
    "analisis": (
        "Lo que encontré de {{local}}: es {{tipo}} en {{comuna}}, y como la "
        "mayoría de los locales así, la caja va por un lado, la cocina por "
        "otro y el inventario a mano. DämYa junta todo eso en un solo "
        "sistema, con boleta electrónica incluida.\n"
        "{{pregunta_slot}}\n"
        "---\n"
        "Mire lo que vi de {{local}}: {{tipo}} en {{comuna}}. Lo típico en "
        "ese rubro: comandas en papel, la carta desactualizada y el "
        "inventario a ojo. DämYa ordena eso en un solo sistema que corre en "
        "celular, tablet y computador.\n"
        "{{pregunta_slot}}\n"
        "---\n"
        "Le resumo lo que encontré de {{local}}, {{tipo}} en {{comuna}}: la "
        "operación se pierde entre la caja, la cocina y una carta que no "
        "siempre está al día. DämYa lo junta todo en un sistema, con boleta "
        "electrónica.\n"
        "{{pregunta_slot}}"
    ),
    "analisis_tu": (
        "Mira lo que encontré de {{local}}: es {{tipo}} en {{comuna}}, y "
        "como la mayoría, la caja por un lado, la cocina por otro y el "
        "inventario a mano. DämYa junta todo eso en un solo sistema, con "
        "boleta electrónica.\n"
        "{{pregunta_slot}}\n"
        "---\n"
        "Te cuento lo que vi de {{local}}: {{tipo}} en {{comuna}}. Lo "
        "típico: comandas en papel, carta desactualizada e inventario a "
        "ojo. DämYa ordena eso en un solo sistema.\n"
        "{{pregunta_slot}}"
    ),
    "propuesta": (
        "Le propongo algo concreto: 15 minutos con Don Ro, que conoce el "
        "sistema a fondo, y le muestra cómo quedaría para {{local}}. "
        "¿Le agendo o prefiere que lo llamen y lo coordinan?\n"
        "---\n"
        "Mi propuesta es simple: 15 minutos con Don Ro y ve cómo quedaría "
        "DämYa en {{local}}, con sus números. ¿Le parece que lo agende o "
        "prefiere que lo llamen?"
    ),
    "propuesta_tu": (
        "Te propongo algo concreto: 15 minutos con Don Ro, que conoce el "
        "sistema a fondo, y te muestra cómo quedaría para {{local}}. "
        "¿Te lo agendo o prefieres que te llamen?\n"
        "---\n"
        "Mi propuesta: 15 minutos con Don Ro y ves cómo quedaría DämYa en "
        "{{local}}, con tus números. ¿Te agendo o prefieres que te llamen?"
    ),
    "duda": (
        "Le entiendo. Piense que hoy cada comanda en papel es tiempo y "
        "errores: la cocina se equivoca, la caja no calza y el inventario "
        "se descuadra. Con DämYa eso queda en un solo lugar.\n"
        "---\n"
        "Es normal dudar. La diferencia es que esto no es solo caja: es "
        "cocina, mesas, inventario y boleta en el mismo sistema, y se nota "
        "la primera semana."
    ),
    "duda_tu": (
        "Te entiendo. Piensa que cada comanda en papel es tiempo y errores: "
        "la cocina se equivoca, la caja no calza y el inventario se "
        "descuadra. Con DämYa eso queda en un solo lugar.\n"
        "---\n"
        "Es normal dudar. La diferencia: no es solo caja, es cocina, mesas, "
        "inventario y boleta en el mismo sistema, y se nota la primera "
        "semana."
    ),
    "sin_tiempo": (
        "Se entiende, en un restaurante nadie tiene tiempo. Justo por eso "
        "son solo 15 minutos, y si prefiere, me deja el dato y Don Ro lo "
        "llama cuando a usted le acomode."
    ),
    "sin_tiempo_tu": (
        "Se entiende, en un local nadie tiene tiempo. Justo por eso son "
        "solo 15 minutos, y si prefieres, me dejas el dato y Don Ro te "
        "llama cuando te acomode."
    ),
    "ack": (
        "Ya, perfecto.\n"
        "---\n"
        "Anotado, gracias.\n"
        "---\n"
        "Ya, entendido."
    ),
    "pregunta_sistema": (
        "¿Cómo llevan hoy las comandas, en papel o con algo digital?\n"
        "---\n"
        "¿Qué usan hoy para la caja?"
    ),
    "pregunta_locales": (
        "¿Cuántos locales son?\n"
        "---\n"
        "Otra cosa: ¿es un solo local o tienen varios?"
    ),
    "pregunta_boleta": (
        "¿Y emiten boleta electrónica?\n"
        "---\n"
        "¿Cobran con boleta electrónica o todavía a mano?"
    ),
    "que_es": (
        "DämYa es un sistema para restaurantes: caja, cocina, mesas, "
        "inventario, delivery y boleta electrónica en un solo lugar. Corre "
        "en celular, tablet y computador. Y le escribo porque vengo con un "
        "análisis hecho de {{local}}."
    ),
    "que_es_tu": (
        "DämYa es un sistema para restaurantes: caja, cocina, mesas, "
        "inventario, delivery y boleta electrónica en un solo lugar. Y te "
        "escribo porque vengo con un análisis hecho de {{local}}."
    ),
    # --- escalaciones y cierres ---
    "respuesta_precio": (
        "Depende del local: no es lo mismo uno solo que varios, y por eso "
        "no le quiero tirar un número al aire. Lo concreto lo ve en 15 "
        "minutos con Don Ro, que le muestra cómo quedaría para {{local}} y "
        "ahí sí le da el valor exacto. Le paso su caso ahora."
    ),
    "respuesta_reunion": (
        "Perfecto. Le paso con Don Ro para coordinar; él le confirma la "
        "hora por este mismo WhatsApp."
    ),
    "respuesta_enojo": (
        "Perdón por la molestia. No le escribo más por este medio."
    ),
    "despedida_optout": (
        "Listo, no le escribimos más. Gracias por su tiempo."
    ),
    "cierre_descartado": (
        "Entendido, gracias por su tiempo. Si algún día lo necesita, aquí "
        "estamos. Que le vaya bien."
    ),
    "respuesta_no_texto": (
        "Por ahora no puedo escuchar audios ni ver fotos. ¿Me lo escribe "
        "en texto? Así le ayudo mejor."
    ),
    "aclaracion": "Perdón, no capté bien.",
    "escala_sin_avance": (
        "Mejor lo vemos directo con una persona. Le paso su caso a Don Ro "
        "para que le contacte él."
    ),
    "quien_habla": (
        "Soy agente de ventas de DämYa, un sistema para restaurantes que "
        "junta caja, cocina, inventario y carta. Le escribo porque vengo "
        "con un análisis hecho de {{local}}."
    ),
    "respuesta_origen": (
        "Buscamos restaurantes de la zona en internet y ahí apareció el "
        "contacto público de su local. Si prefiere no recibir mensajes, me "
        "dice y lo quito de la lista altiro.\n"
        "---\n"
        "Su local apareció en una búsqueda de restaurantes de la zona que "
        "hicimos por internet, con el contacto público. Si no quiere recibir "
        "mensajes, me lo dice y lo saco de la lista ahora mismo."
    ),
}

_RE_TITULO = re.compile(r"^##\s+([a-z_]+)\s*$")
_PLACEHOLDER = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")


def _parsear_md(texto: str) -> dict[str, str]:
    secciones: dict[str, str] = {}
    clave_actual: str | None = None
    lineas: list[str] = []

    def cerrar() -> None:
        if clave_actual:
            secciones[clave_actual] = "\n".join(lineas).strip()

    for linea in texto.splitlines():
        m = _RE_TITULO.match(linea.strip())
        if m:
            cerrar()
            clave_actual = m.group(1)
            lineas = []
        elif linea.strip().startswith("#"):
            # Otro nivel de título (#, ###): cierra la sección actual y se ignora.
            cerrar()
            clave_actual = None
            lineas = []
        elif clave_actual:
            lineas.append(linea)
    cerrar()
    return {k: v for k, v in secciones.items() if v}


def _separar_variantes(texto: str) -> list[str]:
    partes = re.split(r"(?m)^\s*---\s*$", texto)
    return [p.strip() for p in partes if p.strip()]


def _render_texto(texto: str, valores: dict[str, str]) -> str:
    """Reemplaza {{placeholders}}; las líneas que quedan vacías se caen."""
    salida: list[str] = []
    for linea in texto.splitlines():
        renderizada = _PLACEHOLDER.sub(lambda m: valores.get(m.group(1), ""), linea).rstrip()
        if renderizada or not _PLACEHOLDER.search(linea):
            salida.append(renderizada)
    return "\n".join(salida).strip()


class Guion:
    def __init__(self, textos: dict[str, str], faltantes: list[str], desconocidas: list[str]) -> None:
        self._textos = textos
        self.faltantes = faltantes
        self.desconocidas = desconocidas

    @classmethod
    def cargar(cls, path: str) -> "Guion":
        textos = dict(DEFAULTS)
        faltantes: list[str] = []
        desconocidas: list[str] = []
        p = Path(path)
        if not p.exists():
            log.warning("No existe %s; usando guion por defecto completo.", path)
            faltantes = list(DEFAULTS)
        else:
            secciones = _parsear_md(p.read_text(encoding="utf-8"))
            desconocidas = sorted(set(secciones) - set(DEFAULTS))
            for clave in DEFAULTS:
                if clave in secciones:
                    textos[clave] = secciones[clave]
                else:
                    faltantes.append(clave)
            if faltantes:
                log.warning(
                    "GUION.md no trae estas secciones; uso el texto por defecto: %s",
                    ", ".join(faltantes),
                )
            if desconocidas:
                log.warning(
                    "GUION.md trae secciones que el agente no usa (revisa títulos): %s",
                    ", ".join(desconocidas),
                )
        return cls(textos, faltantes, desconocidas)

    def existe(self, clave: str) -> bool:
        return clave in self._textos

    def texto(self, clave: str) -> str:
        return self._textos[clave]

    def variantes(self, clave: str, tuteo: bool = False) -> list[str]:
        """Variantes de una clave; si hay versión _tu y tuteo activo, manda esa."""
        if tuteo and f"{clave}_tu" in self._textos:
            clave = f"{clave}_tu"
        return _separar_variantes(self._textos[clave])

    def elegir(self, clave: str, valores: dict[str, str], indice: int = 0,
               tuteo: bool = False) -> str:
        """Renderiza la variante `indice` (módulo total) con placeholders."""
        variantes = self.variantes(clave, tuteo=tuteo)
        texto = variantes[indice % len(variantes)]
        return _render_texto(texto, valores)

    def render(self, clave: str, **valores: str) -> str:
        """Compatibilidad: renderiza la primera variante."""
        return self.elegir(clave, valores, 0)
