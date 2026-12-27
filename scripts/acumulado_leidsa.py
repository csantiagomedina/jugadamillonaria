#!/usr/bin/env python3
"""Actualiza el acumulado del próximo sorteo en data/acumulado/loto.json.

Uso:  python3 scripts/acumulado_leidsa.py [montos.json]

Lee https://www.leidsa.com/api/lottery-jackpot, los mismos montos que la portada de
Leidsa muestra en «Para el próximo sorteo». Con un archivo lo lee de ahí (para pruebas).

Leidsa no dice de qué sorteo es el monto y tarda horas en cambiarlo después de cada
sorteo. Por eso el monto se da por nuevo cuando:
  * el del Loto cambió desde el último guardado, o
  * pasaron 20 horas del sorteo y sigue igual.
Si solo bajó el del Loto, hubo ganador: se anota en data/ganadores/ganadores.json con el
acumulado anterior como premio, y la provincia por confirmar (Leidsa la publica después).
Mientras tanto no toca el archivo y la página dice «Acumulado al ...».
Imprime "SIN_CAMBIOS" o "OK: ...". Sale con código != 0 si no pudo leer los montos.
"""
import json, sys, urllib.request
from datetime import datetime, timedelta, timezone

URL = "https://www.leidsa.com/api/lottery-jackpot"
RUTA = "data/acumulado/loto.json"
GANADORES = "data/ganadores/ganadores.json"
SORTEOS = "data/historial/sorteos.json"
RD = timezone(timedelta(hours=-4))  # República Dominicana, sin horario de verano
DIAS = (2, 5)  # miércoles y sábado
ESPERA = timedelta(hours=20)
UA = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36"


def descargar():
    req = urllib.request.Request(URL, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.load(r)


def montos(datos):
    """{"loto": pesos, "mas": pesos, "super": pesos}; Leidsa los da en millones."""
    m = {x["betName"]: x["amount"] for x in datos}
    for k in ("loto", "mas", "super"):
        v = m[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not 1 <= v <= 5000:
            raise ValueError(f"monto de «{k}» fuera de rango: {v}")
    return {k: round(m[k] * 1_000_000) for k in ("loto", "mas", "super")}


def sorteos(ahora):
    """Último sorteo ya celebrado y el que sigue, a las 9:00 PM."""
    d = ahora.replace(hour=21, minute=0, second=0, microsecond=0)
    while d.weekday() not in DIAS or d <= ahora:
        d += timedelta(days=1)
    prox = d
    d -= timedelta(days=1)
    while d.weekday() not in DIAS:
        d -= timedelta(days=1)
    return d, prox


def actualizar(viejo, m, ahora):
    """El registro nuevo, o None si no hay nada que cambiar."""
    ultimo, prox = sorteos(ahora)
    f = prox.strftime("%d/%m/%Y")
    iguales = all(viejo.get(k) == m[k] for k in m)
    nota = viejo.get("nota", "")
    if viejo["sorteo"] == f:
        if iguales:
            return None
    else:
        antes, hoy = viejo["loto"], m["loto"]
        if antes == hoy and ahora - ultimo < ESPERA:
            return None
        previo = datetime.strptime(viejo["sorteo"], "%d/%m/%Y").date() == ultimo.date()
        a, h, u = f"{antes / 1e6:g}", f"{hoy / 1e6:g}", ultimo.strftime("%d/%m")
        if not previo:
            nota = f"El Loto pasó de {a} a {h} millones; faltó leer algún sorteo intermedio."
        elif hoy > antes:
            nota = f"El Loto subió de {a} a {h} millones tras el sorteo del {u}: no hubo ganador del Loto."
        elif hoy < antes:
            nota = f"El Loto bajó de {a} a {h} millones tras el sorteo del {u}: hubo ganador del Loto."
        else:
            nota = f"El Loto seguía en {h} millones 20 horas después del sorteo del {u}."
    return {"sorteo": f, "total": sum(m.values()), **m,
            "fuente": "leidsa.com, montos de la sección Para el próximo sorteo",
            "leido": ahora.strftime("%d/%m/%Y ") + ahora.strftime("%I:%M %p").lstrip("0"), "nota": nota}


def ganador(viejo, nuevo, numeros):
    """La fila del ganador del Loto para el histórico, o None si no se puede afirmar."""
    if ": hubo ganador" not in nuevo["nota"] or any(nuevo[k] < viejo[k] for k in ("mas", "super")):
        return None
    a, h = viejo["loto"] / 1e6, nuevo["loto"] / 1e6
    return {"j": "Loto", "f": viejo["sorteo"], "monto": viejo["loto"], "n": numeros, "p": "provincia por confirmar",
            "nota": f"Solo bajó el Loto ({a:g} a {h:g} millones): el premio es el acumulado antes del sorteo. "
                    "Leidsa no había publicado monto ni provincia.", "estimado": True}


def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def main():
    try:
        if len(sys.argv) > 1:
            datos = leer(sys.argv[1])
        else:
            datos = descargar()
        m = montos(datos)
    except (OSError, ValueError, KeyError, TypeError) as e:
        sys.exit(f"ERROR: no se pudo leer el acumulado de leidsa.com: {e!r}")
    viejo = leer(RUTA)
    nuevo = actualizar(viejo, m, datetime.now(RD))
    if not nuevo:
        print(f"SIN_CAMBIOS: Leidsa muestra Loto {m['loto'] / 1e6:g} millones; guardado, el del {viejo['sorteo']}")
        return
    if ": hubo ganador" in nuevo["nota"] and nuevo["sorteo"] != viejo["sorteo"]:
        numeros = next((s["n"] for s in leer(SORTEOS)["sorteos"] if s["f"] == viejo["sorteo"]), None)
        if not numeros:
            print(f"SIN_CAMBIOS: bajó el Loto, pero falta el resultado del {viejo['sorteo']}; se revisa en la próxima corrida")
            return
        g, lista = ganador(viejo, nuevo, numeros), leer(GANADORES)
        if g and not any(x["n"] == numeros for x in lista["ganadores"]):
            lista["ganadores"].append(g)
            with open(GANADORES, "w", encoding="utf-8") as f:
                json.dump(lista, f, ensure_ascii=False, separators=(",", ":"))
                f.write("\n")
            print(f"Ganador del Loto anotado: {g['f']}, {g['monto'] / 1e6:g} millones")
    with open(RUTA, "w", encoding="utf-8") as f:
        json.dump(nuevo, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"OK: acumulado del {nuevo['sorteo']}: Loto {m['loto'] / 1e6:g}, Más {m['mas'] / 1e6:g}, Súper Más {m['super'] / 1e6:g} millones")


if __name__ == "__main__":
    main()
