#!/usr/bin/env python3
"""Comprueba que el histórico, la app y el histórico central dicen lo mismo.

Uso:  python3 scripts/comprobar.py [--vigencia]

Revisa, sin escribir nada:
  * datos.json sale exactamente de historico_loto.md.
  * Los aciertos y premios anotados son los que dan los números.
  * Hay 2 jugadas para el sorteo que sigue, sin números en común.
  * data/historial/ tiene los mismos sorteos y jugadas.
  * El acumulado tiene un sorteo válido y su total es la suma de los montos.
Con --vigencia revisa además que ya esté publicado el último sorteo
(da 11 horas de margen después de las 9:00 PM).
Sale con código 1 y la lista de errores si algo no cuadra.
"""
import json, os, re, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone

RD = timezone(timedelta(hours=-4))  # República Dominicana, sin horario de verano
MARGEN = timedelta(hours=11)
DIAS = (2, 5)  # miércoles y sábado


def fecha(f):
    return datetime.strptime(f, "%d/%m/%Y")


def siguiente(d):
    d += timedelta(days=1)
    while d.weekday() not in DIAS:
        d += timedelta(days=1)
    return d


def ultimo_esperado(ahora):
    """Fecha del último sorteo que ya debería estar publicado."""
    d = ahora.replace(hour=21, minute=0, second=0, microsecond=0)
    while d.weekday() not in DIAS or ahora - d < MARGEN:
        d -= timedelta(days=1)
    return d.replace(tzinfo=None, hour=0)


def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def desde_historico():
    """datos.json tal como debería quedar, generado en un archivo temporal."""
    with tempfile.TemporaryDirectory() as t:
        destino = os.path.join(t, "datos.json")
        r = subprocess.run([sys.executable, "-I", "historico_a_datos.py", "historico_loto.md", destino],
                           capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"ERROR: historico_loto.md no se puede leer: {(r.stderr or r.stdout).strip()}")
        return leer(destino)


def comprobar():
    errores = []
    bueno, app = desde_historico(), leer("datos.json")
    for k in ("sorteos", "proximo", "jugadas"):
        if bueno[k] != app.get(k):
            errores.append(f"datos.json no coincide con historico_loto.md en «{k}»")

    res = {s["f"]: s for s in bueno["sorteos"]}
    md = open("historico_loto.md", encoding="utf-8").read()
    tabla = md.split("## Jugadas entregadas", 1)[1].split("\n## ", 1)[0]
    for l in tabla.splitlines():
        c = [x.strip() for x in l.strip().strip("|").split("|")]
        if len(c) < 7 or not re.fullmatch(r"\d{2}/\d{2}/\d{4}", c[0]):
            continue
        s = res.get(c[0])
        if not s:
            errores.append(f"{c[0]}: hay jugadas validadas sin sorteo")
            continue
        ac = sorted({int(x) for x in c[2].split("-")} & set(s["n"]))
        dichos = [int(x) for x in re.findall(r"\d+", c[4])]
        if dichos != ([len(ac)] + ac if ac else [0]):
            errores.append(f"{c[0]} jugada {c[1]}: dice «{c[4]}» y son {len(ac)} aciertos {ac}")
        if (c[5] == "Sí") != bool(c[3] and int(c[3]) == s.get("m")):
            errores.append(f"{c[0]} jugada {c[1]}: la bola Más está mal marcada")
        if c[6].startswith("Sí") != (len(ac) >= 3):
            errores.append(f"{c[0]} jugada {c[1]}: el premio está mal marcado")

    p, ultimo = bueno["proximo"], bueno["sorteos"][0]["f"]
    esperado = siguiente(fecha(ultimo)).strftime("%d/%m/%Y")
    if p["f"] != esperado:
        errores.append(f"el próximo sorteo dice «{p['f'] or 'ninguno'}» y toca {esperado}")
    js = p["jugadas"]
    if len(js) != 2:
        errores.append(f"hay {len(js)} jugadas para el próximo sorteo y deben ser 2")
    elif set(js[0]["n"]) & set(js[1]["n"]):
        errores.append("las 2 jugadas del próximo sorteo repiten números")

    central = {s["f"]: s for s in leer("data/historial/sorteos.json")["sorteos"]}
    for f, s in res.items():
        c = central.get(f)
        if not c or any(c.get(k) != s.get(k) for k in ("n", "m", "s")):
            errores.append(f"{f}: el sorteo no coincide con data/historial/sorteos.json")
    guardadas = {(j["f"], tuple(j["n"]), j.get("m")) for j in leer("data/historial/jugadas.json")["jugadas"]}
    for j in bueno["jugadas"] + [{**j, "f": p["f"]} for j in js]:
        if (j["f"], tuple(j["n"]), j.get("m")) not in guardadas:
            errores.append(f"{j['f']}: falta una jugada en data/historial/jugadas.json")

    a = leer("data/acumulado/loto.json")
    partes = [a.get(k) for k in ("loto", "mas", "super")]
    if not all(isinstance(v, int) and v > 0 for v in partes) or a.get("total") != sum(partes):
        errores.append("el acumulado tiene montos que no cuadran")
    if fecha(a["sorteo"]).weekday() not in DIAS:
        errores.append(f"el acumulado es del {a['sorteo']}, que no es miércoles ni sábado")
    return errores, ultimo


def main():
    errores, ultimo = comprobar()
    if "--vigencia" in sys.argv[1:]:
        toca = ultimo_esperado(datetime.now(RD))
        if fecha(ultimo) < toca:
            errores.append(f"falta el sorteo del {toca:%d/%m/%Y}; el último publicado es el {ultimo}")
    if errores:
        sys.exit("\n".join("ERROR: " + e for e in errores))
    print(f"OK: todo coincide; último sorteo {ultimo}")


if __name__ == "__main__":
    main()
