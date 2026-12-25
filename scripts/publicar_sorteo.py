#!/usr/bin/env python3
"""Valida el sorteo nuevo y deja las jugadas del próximo en historico_loto.md.

Uso:  python3 scripts/publicar_sorteo.py sorteos_leidsa.json [resumen.json]

Hace lo mismo que los pasos 1 a 4 de la rutina del Loto, sin navegador:
  1. Agrega arriba de la tabla de sorteos cada sorteo de Leidsa más nuevo que el último.
     Completa Más y Súper Más de los sorteos viejos que no los tienen (si los 6 coinciden).
  2. Valida las jugadas de "Pendientes de validar" de ese sorteo (aciertos y bola Más)
     y las pasa a "Jugadas entregadas y resultado".
  3. Si ya no quedan pendientes, corre generador_loto.py y anota las 2 jugadas del
     próximo miércoles o sábado, con su semilla en Notas.
Escribe un resumen JSON (para el aviso de Telegram). Si no hay nada nuevo, no toca el
archivo e imprime "SIN_CAMBIOS". Sale con código != 0 si algo no cuadra.
"""
import json, re, subprocess, sys
from datetime import datetime, timedelta

MD = "historico_loto.md"
DIAS = {2: "Mié", 5: "Sáb"}
FILA_SORTEO = re.compile(r"^\|\s*(\d{2}/\d{2}/\d{4})\s*\|\s*(\w+)\s*\|\s*([\d-]+)\s*\|\s*(\d*)\s*\|\s*(\d*)\s*\|\s*(.*?)\s*\|\s*$")
FILA_PEND = re.compile(r"^\|\s*(\d{2}/\d{2}/\d{4})\s*\|\s*([^|]+?)\s*\|\s*([\d-]+)\s*\|\s*(\d*)\s*\|\s*$")


def fecha(f):
    return datetime.strptime(f, "%d/%m/%Y")


def p2(n):
    return f"{n:02d}"


def bloque(lineas, titulo):
    """Índices [inicio, fin) de las filas de datos de la tabla de una sección."""
    i = next(k for k, l in enumerate(lineas) if l.startswith(titulo))
    k = i + 1
    while not lineas[k].startswith("|---"):
        k += 1
    ini = k + 1
    fin = ini
    while fin < len(lineas) and lineas[fin].startswith("|"):
        fin += 1
    return ini, fin


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    leidsa = json.load(open(sys.argv[1], encoding="utf-8"))
    salida = sys.argv[2] if len(sys.argv) > 2 else None
    lineas = open(MD, encoding="utf-8").read().split("\n")
    resumen = {"nuevos": [], "validadas": [], "completados": [], "proximo": None}

    # 1. Sorteos
    ini, fin = bloque(lineas, "## Sorteos")
    filas = {}
    for k in range(ini, fin):
        m = FILA_SORTEO.match(lineas[k])
        if not m:
            sys.exit(f"ERROR: fila de sorteo ilegible: {lineas[k]}")
        filas[m.group(1)] = (k, m)
    ultimo = max(fecha(f) for f in filas)
    notas = []
    for s in leidsa:
        if s["f"] in filas:
            k, m = filas[s["f"]]
            nums = sorted(int(x) for x in m.group(3).split("-"))
            if nums != s["n"]:
                print(f"AVISO: {s['f']} no coincide: histórico {nums} vs Leidsa {s['n']}; se deja el histórico", file=sys.stderr)
                continue
            if not m.group(4) or not m.group(5):
                fuentes = m.group(6) + "; Más y Súper Más de leidsa.com"
                lineas[k] = f"| {s['f']} | {m.group(2)} | {m.group(3)} | {p2(s['m'])} | {p2(s['s'])} | {fuentes} |"
                resumen["completados"].append(s["f"])
    nuevos = sorted((s for s in leidsa if fecha(s["f"]) > ultimo), key=lambda s: fecha(s["f"]))
    for s in nuevos:
        d = fecha(s["f"])
        fila = f"| {s['f']} | {DIAS[d.weekday()]} | {'-'.join(map(p2, s['n']))} | {p2(s['m'])} | {p2(s['s'])} | leidsa.com (sorteo {s['nro']}; leído por la tarea de GitHub) |"
        lineas.insert(ini, fila)
        notas.append(f"- {s['f']}: resultado leído en leidsa.com (sorteo {s['nro']}) por la tarea de GitHub: "
                     f"{'-'.join(map(p2, s['n']))}, Más {p2(s['m'])}, Súper Más {p2(s['s'])}.")
        resumen["nuevos"].append(s)

    # 2. Validar pendientes de esos sorteos
    res = {s["f"]: s for s in nuevos}
    pi, pf = bloque(lineas, "## Pendientes de validar")
    quedan, validadas = [], []
    for k in range(pi, pf):
        m = FILA_PEND.match(lineas[k])
        if not m:
            sys.exit(f"ERROR: fila pendiente ilegible: {lineas[k]}")
        s = res.get(m.group(1))
        if not s:
            quedan.append(lineas[k])
            continue
        nums = [int(x) for x in m.group(3).split("-")]
        ac = sorted(set(nums) & set(s["n"]))
        mas = bool(m.group(4)) and int(m.group(4)) == s["m"]
        txt = f"{len(ac)} ({', '.join(map(p2, ac))})" if ac else "0"
        premio = f"Sí ({len(ac)} aciertos)" if len(ac) >= 3 else "No"
        validadas.append(f"| {m.group(1)} | {m.group(2)} | {m.group(3)} | {m.group(4)} | {txt} | {'Sí' if mas else 'No'} | {premio} |")
        resumen["validadas"].append({"f": m.group(1), "t": m.group(2), "n": nums, "m": int(m.group(4) or 0),
                                     "aciertos": ac, "mas": mas})
    if not nuevos and not resumen["completados"]:
        print("SIN_CAMBIOS")
        return
    lineas[pi:pf] = quedan
    ei, _ = bloque(lineas, "## Jugadas entregadas")
    # El sorteo más reciente va arriba; dentro de cada sorteo, la jugada 1 primero
    validadas.sort(key=lambda l: (-fecha(l.split("|")[1].strip()).timestamp(), l.split("|")[2]))
    lineas[ei:ei] = validadas

    # Notas
    def agregar_notas(nuevas):
        idx = next(k for k, l in enumerate(lineas) if l.startswith("## Notas"))
        fin_n = idx + 1
        while fin_n < len(lineas) and not lineas[fin_n].startswith("## "):
            fin_n += 1
        while lineas[fin_n - 1].strip() == "":
            fin_n -= 1
        lineas[fin_n:fin_n] = nuevas
    agregar_notas(notas)
    open(MD, "w", encoding="utf-8").write("\n".join(lineas))

    # 3. Jugadas del próximo sorteo
    if not quedan and nuevos:
        d = fecha(nuevos[-1]["f"]) + timedelta(days=1)
        while d.weekday() not in DIAS:
            d += timedelta(days=1)
        prox = d.strftime("%d/%m/%Y")
        r = subprocess.run([sys.executable, "-I", "generador_loto.py", MD], capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit(f"ERROR del generador: {r.stdout}{r.stderr}")
        g = json.loads(r.stdout)
        j1, j2 = g["jugada1"], g["jugada2"]
        lineas = open(MD, encoding="utf-8").read().split("\n")
        pi, pf = bloque(lineas, "## Pendientes de validar")
        lineas[pi:pf] = [
            f"| {prox} | 1 Consecutivos | {'-'.join(map(p2, j1['numeros']))} | {p2(j1['mas'])} |",
            f"| {prox} | 2 Expansión | {'-'.join(map(p2, j2['numeros']))} | {p2(j2['mas'])} |"]
        agregar_notas([f"- {prox}: semilla {g['semilla']}"])
        open(MD, "w", encoding="utf-8").write("\n".join(lineas))
        resumen["proximo"] = {"f": prox, "d": DIAS[d.weekday()], "jugadas": [
            {"t": "Consecutivos", "n": j1["numeros"], "m": j1["mas"]},
            {"t": "Expansión", "n": j2["numeros"], "m": j2["mas"]}]}
    if salida:
        json.dump(resumen, open(salida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("OK: " + json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in resumen.items()}, ensure_ascii=False))


if __name__ == "__main__":
    main()
