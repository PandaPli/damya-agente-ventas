"""Normalización de teléfonos chilenos y JIDs de WhatsApp."""
from __future__ import annotations

import re

_NO_DIGITOS = re.compile(r"\D+")


def solo_digitos(texto: str | None) -> str:
    return _NO_DIGITOS.sub("", texto or "")


def jid_a_numero(remote_jid: str | None) -> str:
    """'56912345678@s.whatsapp.net' -> '56912345678'. Otros JID -> ''."""
    if not remote_jid:
        return ""
    numero, _, dominio = remote_jid.partition("@")
    if dominio != "s.whatsapp.net":
        return ""
    return solo_digitos(numero)


def clave_comparacion(numero: str | None) -> str:
    """Clave estable para comparar números: últimos 9 dígitos (móvil Chile)."""
    d = solo_digitos(numero)
    return d[-9:] if len(d) >= 9 else d


def mismo_numero(a: str | None, b: str | None) -> bool:
    ka, kb = clave_comparacion(a), clave_comparacion(b)
    return bool(ka) and ka == kb


def numero_para_envio(numero: str | None) -> str:
    """Deja el número listo para Evolution: dígitos con prefijo 56 si es móvil CL."""
    d = solo_digitos(numero)
    if d.startswith("00"):
        d = d[2:]
    if d.startswith("56"):
        return d
    if len(d) == 9 and d.startswith("9"):
        return "56" + d
    return d


def es_numero_valido(numero: str | None) -> bool:
    d = solo_digitos(numero)
    return 8 <= len(d) <= 15
