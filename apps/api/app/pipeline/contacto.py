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

import json
import re
from pathlib import Path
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
_NUM = re.compile(r"\+?\(?\d[\d\s().-]*\d|\d")
# "+57 " o "57 " delante de un número ya convertido (que ya no lo necesita), o un "(" que la fuente no cerró.
_PREFIJO_SUELTO = re.compile(r"(?<![\d)])(?:\+?57\s*(?=\(60\d\) \d{3} \d{4}|3\d{2} \d{3} \d{4})|\((?=3\d{2} \d{3} \d{4}))")
_SEP_CAP = re.compile(f"({_SEP.pattern})", re.I)
_JUNTOS_CAP = re.compile(f"({_JUNTOS.pattern})")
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


def _cargar_sin_indicativo() -> dict[str, str | None]:
    path = Path(__file__).with_name(SIN_INDICATIVO_FILE)
    return json.loads(path.read_text(encoding="utf-8"))["numeros"] if path.exists() else {}


# Números de 7 dígitos que la fuente escribe sin indicativo en varias regiones (líneas nacionales): el indicativo
# del departamento no sirve. Valor: el indicativo que los datos prueban (aparece explícito en otro registro), o null
# si no hay prueba (entonces no se convierte ni se ofrece para marcar). Lo genera scripts/normalizar_telefonos.py.
SIN_INDICATIVO_FILE = "telefonos_sin_indicativo.json"
SIN_INDICATIVO: dict[str, str | None] = _cargar_sin_indicativo()


def _ind_para(digitos: str, ind: str | None, heredado: bool) -> str | None:
    """Indicativo para un número de 7 dígitos: el del número anterior del mismo texto; si no, el que prueban los
    datos para las líneas nacionales; si no, el del departamento."""
    if len(digitos) != 7 or heredado:
        return ind
    return SIN_INDICATIVO[digitos] if digitos in SIN_INDICATIVO else ind


def _trozos(texto: str) -> list[str]:
    """El texto partido en números y separadores (los separadores en las posiciones impares)."""
    out: list[str] = []
    for i, trozo in enumerate(_SEP_CAP.split(texto)):
        if i % 2:
            out.append(trozo)
        else:
            out.extend(_JUNTOS_CAP.split(trozo))  # [número, espacio, número…]: sigue alternando
    return out


def _leer(parte: str, ultimo_ind: str | None, heredado: bool):
    """(tramo del número, extensión, dígitos, (marcar, tipo) o None) de un trozo."""
    cortes = _EXT.split(parte, maxsplit=1)
    base, ext_txt = (cortes[0], cortes[1]) if len(cortes) == 2 else (parte, "")
    m_ext = re.search(r"\d{1,6}", ext_txt)  # "EXT. 1735 1736" o "67520/21/22": la primera extensión
    num = _NUM.search(base)  # solo el tramo del número: "Conmutador: 3808331 opción 2" -> "3808331"
    dig = re.sub(r"\D", "", num.group(0)) if num else ""
    hit = _numero(dig, _ind_para(dig, ultimo_ind, heredado)) if dig else None
    return num, (m_ext.group(0) if m_ext else ""), dig, hit


def telefonos(texto: str | None, codigo_dane: str | None = None) -> list[Telefono]:
    """Del texto libre de la fuente a una lista de teléfonos listos para marcar (máximo 3, sin repetidos)."""
    if not texto or not re.search(r"\d", texto):
        return []
    out: list[Telefono] = []
    ultimo_ind, heredado = indicativo(codigo_dane), False
    for parte in _trozos(texto.strip())[::2]:
        if not parte or not re.search(r"\d", parte):
            continue
        _, ext, dig, hit = _leer(parte, ultimo_ind, heredado)
        if not dig:  # "ext 67520" suelto: extensión del número anterior si no tenía
            if out and ext and not out[-1].ext:
                prev = out[-1]
                out[-1] = prev.model_copy(update={"ext": ext, "tel_url": f"{prev.tel_url},{ext}",
                                                  "texto": _formato(prev.marcar, prev.tipo, ext)})
            continue
        if len(dig) <= 5 and out:  # "67520/21/22": más extensiones del mismo número; se ignoran
            continue
        if not hit:  # 6 dígitos, 7 sin municipio o línea nacional sin indicativo probado
            continue
        marcar, tipo = hit
        if tipo == "fijo":
            ultimo_ind, heredado = marcar[3:6], True  # "5941000, 383030": el segundo es de la misma ciudad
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


def texto_vigente(texto: str | None, codigo_dane: str | None = None) -> str:
    """El texto del teléfono con cada número en el formato vigente, y todo lo demás igual:
    '(574)4165566, 4093440 Ext. 403000' -> '(604) 416 5566, (604) 409 3440 Ext. 403000'.

    Solo cambia la forma de escribir el número, nunca el número: lo que no se interpreta con seguridad (6 dígitos,
    7 sin municipio, una línea nacional sin indicativo probado) queda como viene, igual que las extensiones, los
    rangos y las palabras. Es idempotente.
    """
    if not texto or not re.search(r"\d", texto):
        return texto or ""
    ultimo_ind, heredado = indicativo(codigo_dane), False
    trozos = _trozos(texto)
    for i in range(0, len(trozos), 2):
        parte = trozos[i]
        if not re.search(r"\d", parte):
            continue
        num, _, _, hit = _leer(parte, ultimo_ind, heredado)
        if not hit:
            continue
        marcar, tipo = hit
        if tipo == "fijo":
            ultimo_ind, heredado = marcar[3:6], True
        trozos[i] = parte[:num.start()] + _formato(marcar, tipo, "") + parte[num.end():]
    return _PREFIJO_SUELTO.sub("", "".join(trozos))


def digitos_vigentes(digitos: str) -> str | None:
    """'5715941000' -> '576015941000': los dígitos del número en el formato vigente (sin el +), o None."""
    hit = _numero(digitos, None)
    return hit[0].removeprefix("+") if hit else None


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
    """Agrega a una sede sus acciones: teléfonos, correo, rutas y vCard, y deja `telefono` en el formato vigente."""
    tels = telefonos(office.telefono, codigo_dane)
    ruta = como_llegar(office.nombre, office.direccion, office.municipio, office.lat, office.lon, precision_raw)
    return office.model_copy(update={
        "telefono": texto_vigente(office.telefono, codigo_dane),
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
