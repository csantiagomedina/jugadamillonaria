# La Jugada Millonaria — Loto Leidsa

App móvil con el histórico del Loto Leidsa (6/40), las jugadas del próximo sorteo, el resultado con tus aciertos, tu récord y un generador de jugadas con filtros.

## Archivos

| Archivo | Qué es |
|---|---|
| `index.html` | La app (se instala en Android desde Chrome: menú ⋮ → "Añadir a la pantalla de inicio") |
| `datos.json` | Sorteos, jugadas validadas y jugadas del próximo sorteo. La app lo lee al abrir. |
| `generador_loto.py` | Generador oficial: `python3 generador_loto.py historico_loto.md` |
| `historico_loto.md` | Base de datos en texto (la fuente de verdad) |
| `historico_a_datos.py` | Genera `datos.json` desde el histórico: `python3 historico_a_datos.py historico_loto.md datos.json`. Así la app muestra siempre las mismas jugadas que la tarea programada. |
| `manifest.webmanifest`, `icon-*.png` | Para instalarla como app |
| `sw.js` | Abre la app sin conexión con los últimos datos guardados. Sube `VERSION` dentro del archivo cuando cambies `index.html`. |
| `data/historial/` | Histórico central: `sorteos.json` (resultados oficiales de leidsa.com) y `jugadas.json` (jugadas del sistema de cada sorteo, con aciertos). El generador de la app y `generador_loto.py` lo usan para no repetir combinaciones que ya salieron. |
| `.github/workflows/historial.yml` | Tarea de GitHub «Publicar sorteo del Loto»: la noche del sorteo (mié y sáb, 9:40 PM a 12:40 AM, y respaldo a la mañana) lee el resultado en leidsa.com, valida las 2 jugadas, genera las del próximo sorteo, actualiza la página y el acumulado, y avisa por Telegram. Se puede correr a mano en Actions. |
| `scripts/` | `leidsa_resultados.py` lee los resultados de leidsa.com sin navegador; `publicar_sorteo.py` valida y genera en `historico_loto.md`; `actualizar_historial.py` actualiza `data/historial/`; `acumulado_leidsa.py` actualiza `data/acumulado/`; `aviso_telegram.py` manda el aviso; `comprobar.py` revisa que todo coincida; `verificar_pagina.sh` confirma que la página quedó al día. |
| `.github/workflows/pruebas.yml`, `tests/` | Pruebas automáticas en cada pull request y en cada cambio a `main`. |
| `OPERACION.md` | Qué hacer si algo falla, cómo se hacen los cambios y cómo volver atrás. |
| `.nojekyll` | Le dice a GitHub Pages que sirva los archivos tal cual |

## Publicarla en línea (GitHub Pages)

1. Sube estos archivos a la raíz del repositorio.
2. En el repositorio: **Settings → Pages → Branch: `main` / `(root)` → Save**.
3. En un minuto queda en `https://csantiagomedina.github.io/jugadamillonaria/`.

## Avisos por Telegram (opcional)

1. En Telegram, habla con **@BotFather**, escribe `/newbot` y copia el token que te da.
2. Crea un canal, agrega el bot como administrador con permiso para publicar.
3. En el repositorio: **Settings → Secrets and variables → Actions → New repository secret**:
   `TELEGRAM_BOT_TOKEN` = el token, y `TELEGRAM_CHAT_ID` = `@nombre_del_canal` (o el número del chat).
4. Desde el próximo sorteo, la tarea de GitHub manda el resultado y las jugadas nuevas al canal. Sin esos secretos, no manda nada.

## Formato de `datos.json`

```json
{
  "actualizado": "DD/MM/AAAA",
  "sorteos": [{"f": "05/12/2026", "d": "Sáb", "n": [5, 9, 18, 21, 24, 31], "m": 6, "s": 13, "nro": 2118}],
  "proximo": {"f": "09/12/2026", "d": "Mié", "jugadas": [{"t": "Consecutivos", "n": [10, 13, 17, 25, 31, 32], "m": 5}]},
  "jugadas": [{"f": "05/12/2026", "t": "Consecutivos", "n": [8, 11, 12, 21, 26, 37], "m": 12}]
}
```

`sorteos` y `jugadas` van del más reciente al más antiguo. `m` = Loto Más, `nro` = número de sorteo en leidsa.com (opcionales). `s` (Súper Más) se guarda en los datos, pero la página no lo muestra.

---

Todas las combinaciones tienen la misma probabilidad: 1 en 3,838,380 para acertar los 6. Los filtros no la aumentan. Juega con responsabilidad.
