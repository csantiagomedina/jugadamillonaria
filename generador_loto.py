#!/usr/bin/env python3
"""Generador blindado — La Jugada Millonaria (Loto Leidsa 6/40).

Uso:  python3 generador_loto.py historico_loto.md [--seed N]

Lee la tabla de sorteos del histórico, valida los datos, genera 2 jugadas con
todos los filtros y las verifica. Imprime JSON con las jugadas, la semilla y
estadísticas acumuladas. Sale con código != 0 si algo no cuadra.

Importante: ningún filtro cambia la probabilidad de acertar (todas las
combinaciones valen 1 en 3,838,380). Lo que sí aporta valor medible:
  * Jugadas SIN números en común -> P(al menos una con 3+) = 6.7% vs 4.7% con 5 en común.
  * Evitar combinaciones "populares" (fechas, patrones) -> si se gana, se reparte menos.
"""
import itertools, json, random, re, sys
from datetime import datetime
from collections import Counter
from math import comb

MAX_INTENTOS = 2_000_000


def leer_sorteos(md):
    sec = md.split("## Sorteos", 1)[1].split("\n## ", 1)[0]
    sorteos = []
    for linea in sec.splitlines():
        m = re.match(r"\|\s*(\d{2}/\d{2}/\d{4})\s*\|[^|]*\|\s*([\d-]+)\s*\|\s*(\d*)\s*\|", linea)
        if not m:
            continue
        try:
            fecha = datetime.strptime(m.group(1), "%d/%m/%Y")
        except ValueError:
            sys.exit(f"ERROR: fecha imposible {m.group(1)}")
        if fecha.weekday() not in (2, 5):  # el Loto se sortea miércoles y sábado
            sys.exit(f"ERROR: {m.group(1)} no es miércoles ni sábado (¿fecha desfasada de yelu.do?)")
        if m.group(3) and not 1 <= int(m.group(3)) <= 12:
            sys.exit(f"ERROR: bola Más fuera de rango (1-12) en {m.group(1)}: {m.group(3)}")
        if not re.fullmatch(r"\d{1,2}(-\d{1,2}){5}", m.group(2)):
            sys.exit(f"ERROR: formato de números inválido en {m.group(1)}: {m.group(2)}")
        nums = [int(x) for x in m.group(2).split("-")]
        # Validación dura: 6 distintos, 1..40, no es una Quiniela (3 números)
        if len(nums) != 6 or len(set(nums)) != 6 or not all(1 <= n <= 40 for n in nums):
            sys.exit(f"ERROR: sorteo inválido {m.group(1)}: {nums}")
        sorteos.append((m.group(1), sorted(nums)))
    fechas = [f for f, _ in sorteos]
    if len(fechas) != len(set(fechas)):
        sys.exit("ERROR: fechas duplicadas en la tabla de sorteos")
    if len(sorteos) < 5:
        sys.exit("ERROR: hacen falta al menos 5 sorteos")
    fechas_dt = [datetime.strptime(f, "%d/%m/%Y") for f in fechas]
    if any(a <= b for a, b in zip(fechas_dt, fechas_dt[1:])):
        sys.exit("ERROR: los sorteos deben ir del más reciente al más antiguo")
    return sorteos


def leer_resultados(md):
    sec = md.split("## Jugadas entregadas", 1)[1].split("\n## ", 1)[0]
    aciertos = []
    for linea in sec.splitlines():
        m = re.match(r"\|\s*\d{2}/\d{2}/\d{4}\s*\|[^|]*\|[^|]*\|[^|]*\|\s*(\d+)", linea)
        if m:
            aciertos.append(int(m.group(1)))
    return aciertos


def consecutivos(s):
    return sum(1 for a, b in zip(s, s[1:]) if b - a == 1)


def cumple_base(s, ultimo, penultimo, historicos):
    if not 105 <= sum(s) <= 141: return "suma"
    if sum(n % 2 == 0 for n in s) not in (2, 3, 4): return "paridad"
    if sum(n <= 20 for n in s) not in (2, 3, 4): return "bajos/altos"
    if max(Counter((n - 1) // 10 for n in s).values()) > 2: return "décadas"
    if not 4 <= (s[-1] - s[0]) / 5 <= 8: return "rango"
    if max(b - a for a, b in zip(s, s[1:])) > 12: return "brecha"
    if any(b - a == c - b for a, b, c in itertools.combinations(s, 3)): return "progresión"
    if not any(n > 31 for n in s): return ">31"
    if len(ultimo & set(s)) > 1 or len(penultimo & set(s)) > 1: return "repetidos"
    # Anti-popularidad (no cambia la probabilidad, reduce premios compartidos)
    if tuple(s) in historicos: return "ya salió"
    if len({n % 10 for n in s}) < 5: return "terminaciones"
    if all(n % 5 == 0 for n in s[:3]) or all(n % 7 == 0 for n in s[:3]): return "patrón"
    return None


def generar(rng, cond):
    for _ in range(MAX_INTENTOS):
        s = sorted(rng.sample(range(1, 41), 6))
        if cond(s):
            return s
    return None


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    try:
        md = open(sys.argv[1], encoding="utf-8").read()
    except OSError as e:
        sys.exit(f"ERROR: no se pudo leer {sys.argv[1]}: {e}")
    for seccion in ("## Sorteos", "## Jugadas entregadas"):
        if seccion not in md:
            sys.exit(f"ERROR: falta la sección '{seccion}' en el histórico")
    try:
        seed = int(sys.argv[sys.argv.index("--seed") + 1]) if "--seed" in sys.argv else random.SystemRandom().randrange(10**9)
    except (IndexError, ValueError):
        sys.exit("ERROR: --seed necesita un número entero")
    rng = random.Random(seed)

    sorteos = leer_sorteos(md)
    ult5 = [n for _, n in sorteos[:5]]
    ultimo, penultimo = set(ult5[0]), set(ult5[1])
    historicos = {tuple(n) for _, n in sorteos}
    # "Ya salió": también contra el histórico central (todos los sorteos desde 2018)
    try:
        for s in json.load(open("data/historial/sorteos.json", encoding="utf-8"))["sorteos"]:
            if isinstance(s.get("n"), list) and len(s["n"]) == 6:
                historicos.add(tuple(sorted(s["n"])))
    except (OSError, ValueError, KeyError):
        pass
    term = Counter(n % 10 for d in ult5 for n in d)
    minimo = min(term.get(t, 0) for t in range(10))
    frias = {t for t in range(10) if term.get(t, 0) == minimo}

    ok = lambda s: cumple_base(s, ultimo, penultimo, historicos) is None
    j1 = generar(rng, lambda s: ok(s) and consecutivos(s) == 1 and any(n % 10 in frias for n in s)) \
        or generar(rng, lambda s: ok(s) and consecutivos(s) == 1)
    if not j1:
        sys.exit("ERROR: no se encontró Jugada 1")
    # Jugada 2: cero consecutivos y CERO números en común con la Jugada 1 (máxima cobertura)
    j2 = generar(rng, lambda s: ok(s) and consecutivos(s) == 0 and not set(s) & set(j1))
    if not j2:
        sys.exit("ERROR: no se encontró Jugada 2")

    # Verificación final independiente
    for j in (j1, j2):
        motivo = cumple_base(j, ultimo, penultimo, historicos)
        assert motivo is None, f"{j} falla {motivo}"
    assert consecutivos(j1) == 1 and consecutivos(j2) == 0 and not set(j1) & set(j2)

    aciertos = leer_resultados(md)
    esperado = 36 / 40  # 6 números * 6/40
    p3 = sum(comb(6, k) * comb(34, 6 - k) for k in range(3, 7)) / comb(40, 6)
    print(json.dumps({
        "semilla": seed,
        "base": [f for f, _ in sorteos[:5]],
        "sorteos_comparados": len(historicos),
        "terminaciones_frias": sorted(frias),
        "jugada1": {"numeros": j1, "suma": sum(j1), "mas": rng.randint(1, 12)},
        "jugada2": {"numeros": j2, "suma": sum(j2), "mas": rng.randint(1, 12)},
        "estadisticas": {
            "jugadas_validadas": len(aciertos),
            "aciertos_totales": sum(aciertos),
            "promedio": round(sum(aciertos) / len(aciertos), 2) if aciertos else None,
            "promedio_esperado_azar": esperado,
            "jugadas_con_3_o_mas": sum(a >= 3 for a in aciertos),
            "esperado_con_3_o_mas": round(len(aciertos) * p3, 2),
        },
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
