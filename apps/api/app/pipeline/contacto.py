"""Acciones de contacto de una sede: teléfonos listos para marcar, rutas (carro, transporte público, a pie,
bicicleta, Waze) y tarjeta de contacto (vCard). Todo determinista, sin llamadas externas ni llaves.

Teléfonos (plan de marcación de la CRC, vigente desde el 1-dic-2021): fijos de 10 dígitos 60X + 7, con X según
el departamento (el antiguo indicativo de un dígito es la X); celulares 3XX de 10 dígitos; líneas 01 8000.
Los datos vienen como texto libre ("(571)5941000, 383030", "3808331 EXT 67520/21/22"): se normalizan y lo que no
se puede interpretar con seguridad se descarta (el texto original sigue en `telefono`).

Rutas: enlaces universales de Google Maps (`/maps/dir/?api=1`) y Waze. No llevan el origen: la app de mapas usa la
ubicación del teléfono, así que la API nunca la conoce.
"""
from __future__ import annotations

import re
from urllib.parse import quote

from app.schemas.models import ComoLlegar, Office, Telefono

MAX_TELEFONOS = 3

# Departamento (2 primeros dígitos del código DANE) -> indicativo fijo nuevo (CRC).
_INDICATIVO = {
    **dict.fromkeys(["11", "25"], "601"),
    **dict.fromkeys(["19", "52", "76"], "602"),
    **dict.fromkeys(["05", "23", "27"], "604"),
    **dict.fromkeys(["08", "13", "20", "44", "47", "70"], "605"),
    **dict.fromkeys(["17", "63", "66"], "606"),
    **dict.fromkeys(["54", "68", "81"], "607"),
    **dict.fromkeys(["15", "18", "41", "50", "73", "85", "86", "88", "91", "94", "95", "97", "99"], "608"),
}

# Precisión de la matriz (data/geo) -> lo que el front necesita saber.
_PRECISION = {
    "sede_oficial": "exacta", "legalapp_sede": "exacta",
    "geocodificado_direccion": "cuadra", "misma_direccion": "cuadra", "geocodificado_nombre": "cuadra",
    "palacio_municipal": "cuadra",
    "cabecera_municipal": "aproximada", "centro_poblado": "aproximada", "centroide_municipio": "aproximada",
}
_NOTA_PRECISION = {
    "exacta": "",
    "cuadra": "La ubicación es de la cuadra o de un punto cercano: confirme la dirección al llegar.",
    "aproximada": "Solo conocemos el municipio: la ruta usa la dirección escrita. Confírmela antes de ir.",
    "direccion": "La ruta usa la dirección escrita: confírmela antes de ir.",
}

_SEP = re.compile(r"\s*(?:[,;/|]|\s-\s|\by\b|\bo\b)\s*", re.I)
_EXT = re.compile(r"\b(?:ext(?:ensi[oó]n)?\.?|ex\.?)\s*:?\s*", re.I)
_JUNTOS = re.compile(r"(?<=\d)\s+(?=\(?\d{7,})")  # "4232438 4232438": dos números separados solo por espacio
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def indicativo(codigo_dane: str | None) -> str | None:
    return _INDICATIVO.get((codigo_dane or "")[:2]) if codigo_dane and len(codigo_dane) >= 2 else None


def _formato(marcar: str, tipo: str, ext: str) -> str:
    n = marcar.removeprefix("+57")
    if tipo == "fijo":
        txt = f"({n[:3]}) {n[3:6]} {n[6:]}"
    elif tipo == "celular":
        txt = f"{n[:3]} {n[3:6]} {n[6:]}"
    elif tipo == "linea_gratuita":
        txt = f"{n[:2]} {n[2:6]} {n[6:9]} {n[9:]}".strip()
    else:
        txt = n
    return f"{txt} ext. {ext}" if ext else txt


def _numero(digitos: str, ind: str | None) -> tuple[str, str] | None:
    """(marcar, tipo) o None si no se puede interpretar con seguridad."""
    d = digitos
    if d.startswith("57") and len(d) == 12:  # +57 y 10 dígitos
        d = d[2:]
    if re.fullmatch(r"0?18000\d{6}", d):
        return ("0" + d if not d.startswith("0") else d), "linea_gratuita"
    if re.fullmatch(r"3\d{9}", d):
        return "+57" + d, "celular"
    if re.fullmatch(r"60[1-8]\d{7}", d):
        return "+57" + d, "fijo"
    if re.fullmatch(r"57[1-8]3\d{9}", d):  # (575)3106020636: indicativo viejo delante de un celular
        return "+57" + d[3:], "celular"
    if re.fullmatch(r"57[1-8]\d{7}", d):  # (571)5941000: indicativo viejo con el 57 delante
        return f"+5760{d[2]}{d[3:]}", "fijo"
    if re.fullmatch(r"0?3[0-9]{2}\d{7}", d) and d.startswith("0"):
        return "+57" + d[1:], "celular"
    if re.fullmatch(r"0?[1-8]\d{7}", d):  # (1) 3808331 o 01 3808331: indicativo viejo de un dígito
        d = d.lstrip("0")
        return f"+5760{d[0]}{d[1:]}", "fijo"
    if len(d) == 7 and d[0] in "2345678" and ind:  # número local de 7 dígitos: indicativo del departamento
        return f"+57{ind}{d}", "fijo"
    if re.fullmatch(r"1\d{2}", d):  # líneas cortas: 123, 155, 106…
        return d, "corto"
    return None


def telefonos(texto: str | None, codigo_dane: str | None = None) -> list[Telefono]:
    """Del texto libre de la fuente a una lista de teléfonos listos para marcar (máximo 3, sin repetidos)."""
    if not texto or not re.search(r"\d", texto):
        return []
    ind = indicativo(codigo_dane)
    out: list[Telefono] = []
    ultimo_ind = ind
    partes = [p for trozo in _SEP.split(texto.strip()) for p in _JUNTOS.split(trozo)]
    for parte in partes:
        if not parte or not re.search(r"\d", parte):
            continue
        partes = _EXT.split(parte, maxsplit=1)
        base, ext_txt = (partes[0], partes[1]) if len(partes) == 2 else (parte, "")
        m_ext = re.search(r"\d{1,6}", ext_txt)  # "EXT. 1735 1736" o "67520/21/22": la primera extensión
        ext = m_ext.group(0) if m_ext else ""
        dig = re.sub(r"\D", "", base)
        if not dig:  # "ext 67520" suelto: extensión del número anterior si no tenía
            if out and ext and not out[-1].ext:
                prev = out[-1]
                out[-1] = prev.model_copy(update={"ext": ext, "tel_url": f"{prev.tel_url},{ext}",
                                                  "texto": _formato(prev.marcar, prev.tipo, ext)})
            continue
        if len(dig) <= 5 and out:  # "67520/21/22": más extensiones del mismo número; se ignoran
            continue
        hit = _numero(dig, ultimo_ind)
        if not hit:
            continue
        marcar, tipo = hit
        if tipo == "fijo":
            ultimo_ind = marcar[3:6]  # "5941000, 383030": el segundo número es de la misma ciudad
        if tipo in ("celular", "corto"):  # solo fijos y líneas 01 8000 tienen extensión
            ext = ""
        if any(t.marcar == marcar and t.ext == ext for t in out):
            continue
        out.append(Telefono(
            texto=_formato(marcar, tipo, ext), marcar=marcar, ext=ext, tipo=tipo,
            tel_url=f"tel:{marcar}" + (f",{ext}" if ext else ""),
            whatsapp_url=f"https://wa.me/{marcar.removeprefix('+')}" if tipo == "celular" else None,
        ))
        if len(out) >= MAX_TELEFONOS:
            break
    return out


def correo_url(correo: str | None) -> str:
    m = _EMAIL.search(correo or "")
    return f"mailto:{m.group(0).lower()}" if m else ""


def precision(raw: str | None, tiene_coordenadas: bool) -> str:
    if raw and raw in _PRECISION:
        p = _PRECISION[raw]
        return p if (tiene_coordenadas or p == "aproximada") else "direccion"
    return "exacta" if tiene_coordenadas else "direccion"


def como_llegar(nombre: str, direccion: str, municipio: str, lat: float | None, lon: float | None,
                precision_raw: str | None = None) -> ComoLlegar | None:
    """Enlaces de ruta. Con coordenadas exactas o de cuadra, al punto; si no, a la dirección escrita."""
    p = precision(precision_raw, lat is not None and lon is not None)
    if p in ("exacta", "cuadra") and lat is not None and lon is not None:
        destino = f"{lat:.6f},{lon:.6f}"
        ver_mapa = f"https://www.google.com/maps/search/?api=1&query={quote(destino)}"
        waze = f"https://waze.com/ul?ll={destino}&navigate=yes"
    else:
        if not direccion.strip() and not (nombre.strip() and municipio.strip()):
            return None  # sin punto, sin dirección y sin nombre con municipio: no hay a dónde llevar
        destino = ", ".join(x for x in (nombre.strip(), direccion.strip(), municipio.strip(), "Colombia") if x)
        ver_mapa = f"https://www.google.com/maps/search/?api=1&query={quote(destino)}"
        waze = f"https://waze.com/ul?q={quote(destino)}&navigate=yes"
        if p == "exacta":
            p = "direccion"
    ruta = f"https://www.google.com/maps/dir/?api=1&destination={quote(destino)}&travelmode="
    return ComoLlegar(
        precision=p, nota=_NOTA_PRECISION[p], ver_mapa=ver_mapa,
        carro=ruta + "driving", transporte_publico=ruta + "transit", a_pie=ruta + "walking",
        bicicleta=ruta + "bicycling", waze=waze,
    )


def _v(s: str) -> str:
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", " ").strip()


def vcard(nombre: str, tels: list[Telefono], correo: str, direccion: str, municipio: str, horario: str) -> str:
    """vCard 3.0 para "Agregar a contactos" (el front la descarga como .vcf)."""
    lines = ["BEGIN:VCARD", "VERSION:3.0", f"FN:{_v(nombre)}", f"ORG:{_v(nombre)}"]
    for t in tels:
        tipo = "CELL" if t.tipo == "celular" else "WORK,VOICE"
        lines.append(f"TEL;TYPE={tipo}:{t.marcar}" + (f",{t.ext}" if t.ext else ""))
    if mail := correo_url(correo):
        lines.append(f"EMAIL;TYPE=WORK:{mail.removeprefix('mailto:')}")
    if direccion or municipio:
        lines.append(f"ADR;TYPE=WORK:;;{_v(direccion)};{_v(municipio)};;;Colombia")
    if horario:
        lines.append(f"NOTE:Horario: {_v(horario)}")
    lines.append("END:VCARD")
    return "\r\n".join(lines) + "\r\n"


def completar(office: Office, codigo_dane: str | None, precision_raw: str | None = None) -> Office:
    """Agrega a una sede sus acciones: teléfonos, correo, rutas y vCard. No cambia los campos de la fuente."""
    tels = telefonos(office.telefono, codigo_dane)
    ruta = como_llegar(office.nombre, office.direccion, office.municipio, office.lat, office.lon, precision_raw)
    return office.model_copy(update={
        "telefonos": tels,
        "correo_url": correo_url(office.correo),
        "como_llegar": ruta,
        "mapa_url": ruta.ver_mapa if ruta else office.mapa_url,
        "vcard": vcard(office.nombre, tels, office.correo, office.direccion, office.municipio, office.horario),
    })


def tel_url_corto(numero: str) -> str:
    """Líneas de emergencia ('155', '123', '01 8000 …'): enlace para llamar."""
    if found := telefonos(numero):
        return found[0].tel_url
    digitos = re.sub(r"\D", "", numero or "")
    return f"tel:{digitos}" if digitos else ""
