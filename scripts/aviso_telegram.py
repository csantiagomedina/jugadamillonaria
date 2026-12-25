#!/usr/bin/env python3
"""Manda al canal de Telegram el resultado del sorteo y las jugadas del próximo.

Uso:  python3 scripts/aviso_telegram.py resumen.json

Lee TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID de las variables de entorno (secretos
del repositorio). Si falta alguno, no hace nada. El resumen lo escribe
scripts/publicar_sorteo.py.
"""
import json, os, sys, urllib.parse, urllib.request

PAGINA = "https://csantiagomedina.github.io/jugadamillonaria/"
DIAS = {"Mié": "miércoles", "Sáb": "sábado"}


def p2(n):
    return f"{n:02d}"


def texto(r):
    lin = []
    for s in r.get("nuevos", [])[-1:]:
        lin.append(f"Resultado del Loto {s['f'][:5]}: {' - '.join(map(p2, s['n']))} · Más {p2(s['m'])}")
    val = r.get("validadas", [])
    if val:
        mejor = max(len(v["aciertos"]) for v in val)
        lin.insert(0, f"🎉 ¡Premio! Una jugada sacó {mejor} aciertos" if mejor >= 3 else
                   f"Sin premio esta vez · mejor jugada: {mejor} acierto{'s' if mejor != 1 else ''}")
        for i, v in enumerate(val, 1):
            ac = ", ".join(map(p2, v["aciertos"])) or "ninguno"
            lin.append(f"Jugada {i}: {len(v['aciertos'])} aciertos ({ac}){' + Más' if v['mas'] else ''}")
    p = r.get("proximo")
    if p:
        lin.append("")
        lin.append(f"Jugadas para el {DIAS.get(p['d'], p['d'])} {p['f'][:5]}, 9:00 PM:")
        for i, j in enumerate(p["jugadas"], 1):
            lin.append(f"{i}. {' - '.join(map(p2, j['n']))} · Más {p2(j['m'])}")
    lin += ["", PAGINA, "Todas las combinaciones tienen la misma probabilidad. Juega con responsabilidad."]
    return "\n".join(lin)


def main():
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    r = json.load(open(sys.argv[1], encoding="utf-8"))
    if not r.get("nuevos"):
        print("Sin sorteo nuevo: no se manda aviso")
        return
    msg = texto(r)
    if not token or not chat:
        print("Telegram sin configurar; mensaje que se mandaría:\n" + msg)
        return
    datos = urllib.parse.urlencode({"chat_id": chat, "text": msg, "disable_web_page_preview": "true"}).encode()
    with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", datos, timeout=30) as resp:
        ok = json.load(resp).get("ok")
    print("Telegram: enviado" if ok else "Telegram: no se pudo enviar")
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
