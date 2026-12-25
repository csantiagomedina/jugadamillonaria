#!/usr/bin/env python3
"""Lee los resultados del Loto (Loto, Más y Súper Más) de la página oficial de Leidsa.

Uso:  python3 scripts/leidsa_resultados.py [archivo.html] > sorteos_leidsa.json

Sin navegador: la página https://www.leidsa.com/results/Leidsa/Loto trae los
resultados dentro del HTML (datos de Next.js), así que basta con descargarla.
Con un archivo .html lo lee de ahí (para pruebas).
Imprime una lista JSON, del más reciente al más viejo:
  [{"f": "DD/MM/AAAA", "n": [..6..], "m": Más, "s": Súper Más, "nro": 2122}]
Sale con código != 0 si no pudo leer nada o si un sorteo no cuadra.
"""
import json, re, sys, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone

BASE = "https://www.leidsa.com/results/Leidsa/Loto/1_"
RD = timezone(timedelta(hours=-4))  # República Dominicana, sin horario de verano
UA = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36"
PATRON = re.compile(
    r'\{"gameDrawId":"1_(\d+)","gameFamilyName":"Loto".*?"drawTime":"([^"]+)",'
    r'"results":\{"drawnValues":\[\{"drawnValues":\[([\d,]+)\]\}\],'
    r'"bonusDraws":\[\{"drawnValues":\[(\d+)\]\},\{"drawnValues":\[(\d+)\]\}\]')


def ultimo_nro():
    try:
        s = json.load(open("data/historial/sorteos.json", encoding="utf-8"))["sorteos"]
        return max(x["nro"] for x in s if isinstance(x.get("nro"), int))
    except (OSError, ValueError, KeyError):
        return 2122


def descargar():
    """La página de cada sorteo trae también los ~100 sorteos anteriores. Prueba el que
    toca (último + 1), por si va un sorteo atrasado (+2), y el último ya conocido."""
    n = ultimo_nro()
    for nro in (n + 1, n + 2, n):
        req = urllib.request.Request(BASE + str(nro), headers={"User-Agent": UA, "Accept-Language": "es-DO,es;q=0.9"})
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                html = r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            print(f"leidsa.com sorteo {nro}: HTTP {e.code}", file=sys.stderr)
            continue
        if PATRON.search(html.replace('\\"', '"')):
            print(f"leidsa.com: leída la página del sorteo {nro}", file=sys.stderr)
            return html
    sys.exit("ERROR: leidsa.com no devolvió resultados del Loto")


def main():
    html = open(sys.argv[1], encoding="utf-8", errors="replace").read() if len(sys.argv) > 1 else descargar()
    html = html.replace('\\"', '"')
    sorteos = {}
    for m in PATRON.finditer(html):
        nro = int(m.group(1))
        hora = datetime.fromisoformat(m.group(2).replace("Z", "+00:00")).astimezone(RD)
        n = sorted(int(x) for x in m.group(3).split(","))
        mas, sup = int(m.group(4)), int(m.group(5))
        if len(n) != 6 or len(set(n)) != 6 or not all(1 <= x <= 40 for x in n):
            sys.exit(f"ERROR: sorteo {nro} con números inválidos: {n}")
        if not 1 <= mas <= 12 or not 1 <= sup <= 15:
            sys.exit(f"ERROR: sorteo {nro} con Más/Súper Más fuera de rango: {mas}/{sup}")
        if hora.weekday() not in (2, 5):
            sys.exit(f"ERROR: sorteo {nro} cae {hora:%d/%m/%Y}, que no es miércoles ni sábado")
        sorteos[nro] = {"f": hora.strftime("%d/%m/%Y"), "n": n, "m": mas, "s": sup, "nro": nro}
    if not sorteos:
        sys.exit("ERROR: no se encontraron resultados del Loto en la página de Leidsa")
    print(json.dumps([sorteos[k] for k in sorted(sorteos, reverse=True)], ensure_ascii=False))


if __name__ == "__main__":
    main()
