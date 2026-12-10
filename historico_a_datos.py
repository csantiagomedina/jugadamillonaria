#!/usr/bin/env python3
"""Convierte historico_loto.md en datos.json para la app de GitHub Pages.

Uso:  python3 historico_a_datos.py historico_loto.md datos.json [--hoy DD/MM/AAAA]

historico_loto.md es la única fuente de verdad: la tarea programada lo actualiza
y este script copia a la app exactamente las mismas jugadas ("Pendientes de
validar" = jugadas del próximo sorteo). Si datos.json ya tiene un "acumulado",
se conserva salvo que se pase --acumulado con un JSON nuevo.
Sale con código != 0 si algo no cuadra; en ese caso no escribe nada.
"""
import json, re, sys
from datetime import datetime, timezone, timedelta

DIAS = {2: "Mié", 5: "Sáb"}


def seccion(md, titulo):
    if titulo not in md:
        sys.exit(f"ERROR: falta la sección '{titulo}'")
    return md.split(titulo, 1)[1].split("\n## ", 1)[0]


def fecha(txt):
    try:
        d = datetime.strptime(txt, "%d/%m/%Y")
    except ValueError:
        sys.exit(f"ERROR: fecha imposible {txt}")
    if d.weekday() not in DIAS:
        sys.exit(f"ERROR: {txt} no es miércoles ni sábado")
    return d


def numeros(txt, donde):
    if not re.fullmatch(r"\d{1,2}(-\d{1,2}){5}", txt):
        sys.exit(f"ERROR: números inválidos en {donde}: {txt}")
    n = sorted(int(x) for x in txt.split("-"))
    if len(set(n)) != 6 or not all(1 <= x <= 40 for x in n):
        sys.exit(f"ERROR: números inválidos en {donde}: {txt}")
    return n


def bola(txt, maximo, donde):
    txt = txt.strip()
    if not txt:
        return None
    v = int(txt)
    if not 1 <= v <= maximo:
        sys.exit(f"ERROR: bola fuera de rango (1-{maximo}) en {donde}: {txt}")
    return v


def celdas(linea):
    return [c.strip() for c in linea.strip().strip("|").split("|")]


def tipo(txt):
    return re.sub(r"^\d+\s*", "", txt).strip() or "Jugada"


def main():
    args = sys.argv[1:]
    if len(args) < 2:
        sys.exit(__doc__)
    origen, destino = args[0], args[1]
    hoy = args[args.index("--hoy") + 1] if "--hoy" in args else \
        datetime.now(timezone(timedelta(hours=-4))).strftime("%d/%m/%Y")
    md = open(origen, encoding="utf-8").read()

    sorteos = []
    for l in seccion(md, "## Sorteos").splitlines():
        c = celdas(l)
        if len(c) < 5 or not re.fullmatch(r"\d{2}/\d{2}/\d{4}", c[0]):
            continue
        d = fecha(c[0])
        s = {"f": c[0], "d": DIAS[d.weekday()], "n": numeros(c[2], c[0])}
        m, su = bola(c[3], 12, c[0]), bola(c[4], 15, c[0])
        if m: s["m"] = m
        if su: s["s"] = su
        sorteos.append((d, s))
    if not sorteos:
        sys.exit("ERROR: no hay sorteos")
    if len({s["f"] for _, s in sorteos}) != len(sorteos):
        sys.exit("ERROR: sorteos duplicados")
    sorteos.sort(key=lambda x: x[0], reverse=True)

    jugadas = []
    for l in seccion(md, "## Jugadas entregadas").splitlines():
        c = celdas(l)
        if len(c) < 4 or not re.fullmatch(r"\d{2}/\d{2}/\d{4}", c[0]):
            continue
        fecha(c[0])
        j = {"f": c[0], "t": tipo(c[1]), "n": numeros(c[2], c[0])}
        m = bola(c[3], 12, c[0])
        if m: j["m"] = m
        jugadas.append(j)

    pend, fechas_p = [], set()
    for l in seccion(md, "## Pendientes de validar").splitlines():
        c = celdas(l)
        if len(c) < 4 or not re.fullmatch(r"\d{2}/\d{2}/\d{4}", c[0]):
            continue
        fecha(c[0])
        fechas_p.add(c[0])
        j = {"t": tipo(c[1]), "n": numeros(c[2], c[0])}
        m = bola(c[3], 12, c[0])
        if m: j["m"] = m
        pend.append(j)
    if len(fechas_p) > 1:
        sys.exit(f"ERROR: pendientes con varias fechas: {sorted(fechas_p)}")
    if fechas_p:
        fp = fechas_p.pop()
        proximo = {"f": fp, "d": DIAS[fecha(fp).weekday()], "jugadas": pend}
    else:
        proximo = {"f": "", "d": "", "jugadas": []}

    datos = {"actualizado": hoy, "sorteos": [s for _, s in sorteos],
             "proximo": proximo, "jugadas": jugadas}

    # Conserva el acumulado anterior (o usa el nuevo si se pasa --acumulado '{...}')
    if "--acumulado" in args:
        datos["acumulado"] = json.loads(args[args.index("--acumulado") + 1])
    else:
        try:
            viejo = json.load(open(destino, encoding="utf-8"))
            if isinstance(viejo.get("acumulado"), dict):
                datos["acumulado"] = viejo["acumulado"]
        except (OSError, ValueError):
            pass

    with open(destino, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"OK: {len(datos['sorteos'])} sorteos, {len(jugadas)} jugadas validadas, "
          f"próximo {proximo['f'] or '—'}: " +
          " | ".join("-".join(f"{n:02d}" for n in j["n"]) + f" Más {j.get('m', '—')}" for j in pend))


if __name__ == "__main__":
    main()
