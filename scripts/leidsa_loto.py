#!/usr/bin/env python3
"""Lee los resultados del Loto (Loto, Más y Súper Más) de la página pública de Leidsa.

Uso:  python3 scripts/leidsa_loto.py [--todo] > sorteos_leidsa.json

La página de resultados de leidsa.com se dibuja con JavaScript, por eso se abre con
un navegador sin pantalla (Playwright + Chromium). Sin --todo lee los 4 sorteos más
recientes del selector; con --todo lee todos los que ofrece la página.
Imprime una lista JSON: [{"f": "DD/MM/AAAA", "n": [..6..], "m": Más, "s": Súper Más, "nro": id}].
Sale con código != 0 si no pudo leer nada.
"""
import json, re, sys
from datetime import datetime
from playwright.sync_api import sync_playwright

BASE = "https://www.leidsa.com"


def bolas(page):
    """Números de la tarjeta del sorteo: 6 del Loto, Más y Súper Más (en ese orden)."""
    txt = page.locator("main p").all_inner_texts()
    return [int(t.strip()) for t in txt if re.fullmatch(r"\s*\d{1,2}\s*", t)]


def fecha_opcion(txt):
    # "Sorteo: 12/9/26, 9:00 PM" (formato en-US, ya en hora de Santo Domingo)
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{2,4})", txt)
    if not m:
        return None
    a = int(m.group(3)); a += 2000 if a < 100 else 0
    return datetime(a, int(m.group(1)), int(m.group(2))).strftime("%d/%m/%Y")


def main():
    todo = "--todo" in sys.argv
    salida = []
    with sync_playwright() as p:
        nav = p.chromium.launch()
        page = nav.new_page(locale="en-US", timezone_id="America/Santo_Domingo")
        r = page.goto(BASE + "/results", wait_until="networkidle", timeout=60000)
        loto = page.locator("a[href^='/results/Leidsa/Loto/']")
        try:
            loto.first.wait_for(timeout=30000)
        except Exception:
            # Diagnóstico: qué devolvió leidsa.com (bloqueo, verificación, página vacía…)
            print(f"ERROR: no aparece el Loto en /results. HTTP {r.status if r else '—'}, título: {page.title()!r}", file=sys.stderr)
            print("Texto de la página: " + page.locator("body").inner_text()[:600].replace("\n", " | "), file=sys.stderr)
            sys.exit(1)
        enlace = loto.first.get_attribute("href")
        page.goto(BASE + enlace, wait_until="networkidle", timeout=60000)
        sel = page.locator("main select").first
        sel.wait_for(timeout=30000)
        opciones = sel.locator("option").all_inner_texts()
        if not todo:
            opciones = opciones[:4]
        antes = None
        for i, txt in enumerate(opciones):
            f = fecha_opcion(txt)
            if not f:
                continue
            if i:
                sel.select_option(index=i)
                for _ in range(40):  # espera a que cambien las bolas (máx. ~10 s)
                    page.wait_for_timeout(250)
                    if bolas(page) != antes:
                        break
            b = bolas(page)
            antes = b
            nro = re.search(r"_(\d+)$", page.url)
            d = {"f": f, "n": sorted(b[:6]), "fuente": "leidsa.com"}
            if len(b) > 6: d["m"] = b[6]
            if len(b) > 7: d["s"] = b[7]
            if nro and not i: d["nro"] = int(nro.group(1))
            ok = len(b) >= 6 and len(set(b[:6])) == 6 and all(1 <= x <= 40 for x in b[:6]) \
                and (len(b) < 7 or 1 <= b[6] <= 12) and (len(b) < 8 or 1 <= b[7] <= 15)
            if ok:
                salida.append(d)
            else:
                print(f"AVISO: sorteo {f} con bolas inválidas {b}", file=sys.stderr)
        nav.close()
    if not salida:
        sys.exit("ERROR: no se pudo leer ningún sorteo de leidsa.com")
    print(json.dumps(salida, ensure_ascii=False))


if __name__ == "__main__":
    main()
