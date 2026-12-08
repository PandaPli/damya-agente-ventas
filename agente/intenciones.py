"""Detección de intenciones por reglas (sin IA externa).

Determinista y auditable: cada intención es una lista de patrones regex en
español de Chile. Si el prospecto escribe algo que ninguna regla captura,
cae en "contenido" y el cerebro decide según el estado y la fase.

El ORDEN de la tabla importa: gana la primera intención que calza.
"""
from __future__ import annotations

import re
import unicodedata


def _norm(texto: str) -> str:
    t = unicodedata.normalize("NFD", texto.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", t).strip()


# Alias público para otros módulos (cerebro lo usa para capturar datos).
normalizar = _norm


def _compilar(patron: str) -> re.Pattern:
    return re.compile(patron, re.IGNORECASE)


# Ojo: los patrones se escriben ya normalizados (sin tildes).
_P_enojo = [
    r"\b(ctm|conchetumare|conchetumadre|weon|hueon|weona|mierda|callate)\b",
    r"\b(webear|webeo|webeen|webeando|webea)\b",
    r"\b(estafa|estafador|estafadores|ladron|ladrones|delincuente)\b",
    r"\b(imbecil|idiota|estupido|estupida|basura|asco|ridiculo|ridicula)\b",
    r"\b(denuncia|denunciar|demanda|demandar|fiscalia|abogado)\b",
    r"\b(dejen de webiar|deja de webiar|que wea|que mierda)\b",
]
_P_optout = [
    r"no me (escriban|escriba|hablen|hable|contacten|molesten)",
    r"(dejen|deja|paren|para) de (escribir|hablar|molestar|mandar)",
    r"(saquen|sacame|saquenme|borren|borrame|eliminen|eliminame|quiten|quiteme)\b.{0,20}(numero|lista|contacto|base|datos)?",
    r"\b(spam|stop|basta|ya no quiero|no quiero mas mensajes)\b",
    r"no (quiero|deseo) (recibir|mas)",
]
_P_origen = [
    r"como (sabes|supiste|obtuviste|sacaste|conseguiste).{0,20}(numero|contacto)",
    r"de donde (sacaste|obtuviste|salio|viene).{0,25}(numero|contacto|mi dato|datos)",
    r"de donde (me|nos) (conoces|sacaste)",
]
_P_quien = [
    r"quien (habla|es|eres|te escribe|me escribe|esta ahi)",
    r"de parte de quien|quien me habla",
]
_P_precio = [
    r"\b(precio|precios|valor|valores|tarifa|tarifas|costo|costos|plan|planes|cuota|cuotas|mensualidad)\b",
    r"cuanto (cuesta|cuestan|vale|valen|sale|salen|cobran|cobras|cobro|es|seria|saldria)",
    r"cuanta plata",
    r"cuanto (demora|tarda|demoraria|tardaria)",
    r"en cuanto tiempo|para cuando estaria|cuando estaria (listo|andando|funcionando)",
]
_P_reunion = [
    r"\b(reunion|reunirme|reunirnos|junta|juntarnos|visita|visitarme)\b",
    r"\b(agenda|agendemos|agendar|agendame|agendalo)\b",
    r"(llamame|llamenme|me llamas|me llaman|hablar por telefono|una llamada)",
    r"a que hora|que dia|cuando (podemos|pueden|se puede|te acomoda|le acomoda)",
]
# Aceptación EXPLÍCITA de la propuesta (escalada como "aceptó"; la mera
# mención de reunión escala como "pidió información", nunca como aceptada).
_P_acepto = [
    r"\b(agendemos|agendame|agendalo)\b",
    r"manda(me)? (la )?hora",
    r"\bconfirmo\b",
    r"\b(nos vemos|te espero|espero (la|tu|su) llamada)\b",
    r"llamame (manana|hoy|el (lunes|martes|miercoles|jueves|viernes|sabado|domingo))",
]
# En la apertura: quien contesta dice que el encargado no está / no lo pasa.
_P_no_esta = [
    r"\bno esta\b",
    r"no (lo|la) (puedo|voy a) pasar",
    r"esta (ocupado|ocupada|salio|fuera|ausente|atendiendo)",
    r"no (usa|tiene|atiende).{0,15}(whatsapp|este numero)",
    r"en este (numero|whatsapp) no",
    r"no (atiende|contesta) (el|la|por) ",
]
# Quien contesta ES el encargado / dueño.
_P_soy_encargado = [
    r"\bsoy (el |la )?(dueno|duena|encargado|encargada|administrador|administradora|gerente|gerenta|propietario|propietaria)\b",
    r"^(el |la )?(dueno|duena|encargado|encargada|administrador|administradora|gerente|propietario|propietaria)\b",
    r"^yo (soy|atiendo|administro|manejo|llevo)",
    r"(hable|habla|escriba|escribe|dime|dimele) conmigo",
    r"^conmigo\b",
    r"yo soy (el|la) que",
]
# Quien contesta no pasa al encargado pero deja seguir la conversación ahí mismo.
_P_pasa = [
    r"^diga( nomas)?\b",
    r"^cuenteme\b|^cuentanos\b",
    r"que se trata|en que consiste",
    r"que (necesita|quiere|ofrece)\b",
    r"^hable( nomas)?\b|^siga\b|al grano",
    r"en que (puedo|le puedo) ayudar",
]
# Objeción de tiempo.
_P_tiempo = [
    r"no (tengo|tenemos) tiempo",
    r"sin tiempo",
    r"estoy (ocupado|ocupada|en la cocina|atendiendo|con clientes|trabajando)",
    r"^ahora no\b",
    r"ahora no (puedo|es|me sirve)",
    r"no puedo ahora",
    r"^(despues|mas tarde|en un rato|otro dia|manana)\b",
]
# Duda / objeción comercial.
_P_duda = [
    r"^no se\b|no se,|no se si",
    r"lo (voy a )?(pensar|pienso)",
    r"ya tengo (sistema|algo|un sistema|software|programa)",
    r"ya tenemos (sistema|algo|uno)",
    r"estoy bien (asi|con lo que tengo)",
    r"me funciona (lo que tengo|bien|perfecto)",
    r"no me convence|no me tinca",
    r"no cacho|no entiendo",
    r"para que (quiero|necesito|sirve)",
]
_P_que_es = [
    r"que es (damya|eso|esto)",
    r"que (ofrecen|venden|hacen)\b",
    r"de que se trata|en que consiste",
]
_P_negacion = [
    r"^(no|nop|nope|nah)\b",
    r"no (me interesa|gracias|por ahora|por el momento|estoy interesado|necesito)",
    r"^(paso|gracias igual|gracias pero no)\b",
]

# Afirmación pura: el mensaje COMPLETO es una aceptación ("sí", "dale",
# "sí, dale", "me interesa"). Un "Sí" seguido de contenido ("Si uso fudo")
# NO es aceptación: se trata como contenido. Se evalúa por tokens, no regex.
_AFIRMACION_TOKENS = {
    "si", "dale", "ya", "bueno", "oka", "ok", "okay", "okey", "perfecto",
    "de", "acuerdo", "correcto", "exacto", "po", "demas", "una", "vamos",
    "claro", "obvio", "vale", "varto", "hagale", "por", "supuesto", "me",
    "tinca", "interesa", "gusta", "espere", "espera",
}
_AFIRMACION_FUERTES = {
    "si", "dale", "ya", "bueno", "oka", "ok", "okay", "okey", "perfecto",
    "correcto", "exacto", "vamos", "claro", "obvio", "vale", "varto",
    "hagale", "tinca", "interesa", "gusta", "demas",
}
_RE_LIMPIA_AFIRMACION = re.compile(r"[.,!¡¿?\"']")

TABLA: list[tuple[str, list[re.Pattern]]] = [
    ("enojo", [_compilar(p) for p in _P_enojo]),
    ("optout", [_compilar(p) for p in _P_optout]),
    ("origen", [_compilar(p) for p in _P_origen]),
    ("quien", [_compilar(p) for p in _P_quien]),
    ("precio", [_compilar(p) for p in _P_precio]),
    ("acepto", [_compilar(p) for p in _P_acepto]),
    ("reunion", [_compilar(p) for p in _P_reunion]),
    ("no_esta", [_compilar(p) for p in _P_no_esta]),
    ("soy_encargado", [_compilar(p) for p in _P_soy_encargado]),
    ("pasa", [_compilar(p) for p in _P_pasa]),
    ("que_es", [_compilar(p) for p in _P_que_es]),
    ("tiempo", [_compilar(p) for p in _P_tiempo]),
    ("duda", [_compilar(p) for p in _P_duda]),
    ("negacion", [_compilar(p) for p in _P_negacion]),
]

_TUTEO = _compilar(
    r"\b(tu|tuyo|tuya|contigo|cuentame|dale|oye|mira|piensa|prefieres|tienes)\b"
)


def _es_afirmacion(t: str) -> bool:
    """Afirmación pura: todos los tokens del mensaje son de acuerdo y al
    menos uno es fuerte. «Si uso fudo» NO califica (uso/fudo no son de
    acuerdo); «sí, dale» sí."""
    limpio = _RE_LIMPIA_AFIRMACION.sub(" ", t)
    tokens = [tok for tok in limpio.split() if tok]
    if not tokens:
        return False
    return (
        all(tok in _AFIRMACION_TOKENS for tok in tokens)
        and any(tok in _AFIRMACION_FUERTES for tok in tokens)
    )


def clasificar(texto: str) -> str:
    """Devuelve: enojo | optout | origen | quien | precio | acepto | reunion |
    no_esta | soy_encargado | pasa | que_es | tiempo | duda | negacion |
    afirmacion | contenido."""
    t = _norm(texto or "")
    if not t:
        return "contenido"
    for nombre, patrones in TABLA:
        for p in patrones:
            if p.search(t):
                return nombre
    if _es_afirmacion(t):
        return "afirmacion"
    return "contenido"


def usa_tuteo(texto: str) -> bool:
    """Heurística simple: si el prospecto tutea, el agente le sigue el tono."""
    return bool(_TUTEO.search(_norm(texto or "")))
