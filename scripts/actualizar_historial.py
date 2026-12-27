#!/usr/bin/env python3
"""Mantiene el histórico central en data/historial/.

Uso:  python3 scripts/actualizar_historial.py [sorteos_leidsa.json]

* sorteos.json: resultados del Loto (más reciente primero). Agrega los sorteos
  nuevos leídos de leidsa.com; si una fecha ya existe, la deja como está y solo
  completa los campos que falten (Más, Súper Más, número de sorteo).
* jugadas.json: las jugadas del sistema (pantalla Jugadas) de cada sorteo,
  copiadas de datos.json, con sus aciertos cuando ya salió el resultado.
Nunca borra registros. Sale con código != 0 si algo no cuadra (y no escribe nada).
"""
import json, sys
from datetime import datetime

DIR = "data/historial/"
DIAS = {2: "Mié", 5: "Sáb"}


def fecha(f):
    d = datetime.strptime(f, "%d/%m/%Y")
    if d.weekday() not in DIAS:
        sys.exit(f"ERROR: {f} no es miércoles ni sábado")
    return d


def seis(n):
    return isinstance(n, list) and len(n) == 6 and len(set(n)) == 6 and all(isinstance(x, int) and 1 <= x <= 40 for x in n)


def leer(nombre, defecto):
    try:
        return json.load(open(DIR + nombre, encoding="utf-8"))
    except FileNotFoundError:
        return defecto


def main():
    hist = leer("sorteos.json", {"sorteos": []})
    jug = leer("jugadas.json", {"jugadas": []})
    por_fecha = {s["f"]: s for s in hist["sorteos"]}
    nuevos = []
    if len(sys.argv) > 1:
        for s in json.load(open(sys.argv[1], encoding="utf-8")):
            if not seis(s.get("n")):
                sys.exit(f"ERROR: sorteo inválido {s}")
            fecha(s["f"])
            s = {"f": s["f"], "d": DIAS[fecha(s["f"]).weekday()], "n": sorted(s["n"]),
                 **{k: s[k] for k in ("m", "s", "nro") if isinstance(s.get(k), int)}, "fuente": "leidsa.com"}
            if s["f"] in por_fecha:
                viejo = por_fecha[s["f"]]
                if viejo["n"] != s["n"]:
                    print(f"AVISO: {s['f']} difiere: histórico {viejo['n']} vs Leidsa {s['n']}; se deja el histórico", file=sys.stderr)
                    continue
                for k in ("m", "s", "nro"):
                    if k in s and k not in viejo:
                        viejo[k] = s[k]
            else:
                por_fecha[s["f"]] = s
                nuevos.append(s["f"])
    sorteos = sorted(por_fecha.values(), key=lambda s: fecha(s["f"]), reverse=True)

    # Jugadas del sistema: las del próximo sorteo y las ya validadas en datos.json
    datos = json.load(open("datos.json", encoding="utf-8"))
    clave = lambda j: (j["f"], tuple(j["n"]))
    lista = {clave(j): j for j in jug["jugadas"]}
    candidatas = [dict(j) for j in datos.get("jugadas", [])]
    p = datos.get("proximo") or {}
    candidatas += [{**j, "f": p["f"]} for j in p.get("jugadas", []) if p.get("f")]
    agregadas = 0
    for j in candidatas:
        if not seis(j.get("n")):
            continue
        fecha(j["f"])
        j = {"f": j["f"], "t": j.get("t", "Jugada"), "n": sorted(j["n"]), **({"m": j["m"]} if isinstance(j.get("m"), int) else {})}
        if clave(j) not in lista:
            lista[clave(j)] = j
            agregadas += 1
    res = {s["f"]: s for s in sorteos}
    for j in lista.values():
        s = res.get(j["f"])
        if s:
            j["aciertos"] = len(set(j["n"]) & set(s["n"]))
            j["mas"] = bool(s.get("m") and j.get("m") == s["m"])
    jugadas = sorted(lista.values(), key=lambda j: (-fecha(j["f"]).timestamp(), j["t"] != "Consecutivos"))

    with open(DIR + "sorteos.json", "w", encoding="utf-8") as f:
        json.dump({"fuente": "Resultados oficiales de leidsa.com/results (Loto, Más y Súper Más); los más viejos, de la fuente anotada en cada sorteo.",
                   "sorteos": sorteos}, f, ensure_ascii=False, indent=1); f.write("\n")
    with open(DIR + "jugadas.json", "w", encoding="utf-8") as f:
        json.dump({"fuente": "Jugadas del sistema mostradas en la pantalla Jugadas (datos.json).",
                   "jugadas": jugadas}, f, ensure_ascii=False, indent=1); f.write("\n")
    print(f"OK: {len(sorteos)} sorteos ({len(nuevos)} nuevos: {', '.join(nuevos) or '—'}), "
          f"{len(jugadas)} jugadas ({agregadas} nuevas)")


if __name__ == "__main__":
    main()
