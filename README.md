# La Jugada Millonaria — Loto Leidsa

App móvil con el histórico del Loto Leidsa (6/40), las jugadas del próximo sorteo, el resultado con tus aciertos, tu récord y un generador de jugadas con filtros.

## Archivos

| Archivo | Qué es |
|---|---|
| `index.html` | La app (se instala en Android desde Chrome: menú ⋮ → "Añadir a la pantalla de inicio") |
| `datos.json` | Sorteos, jugadas validadas y jugadas del próximo sorteo. La app lo lee al abrir. |
| `generador_loto.py` | Generador oficial: `python3 generador_loto.py historico_loto.md` |
| `historico_loto.md` | Base de datos en texto (la misma del proyecto en Claude) |
| `historico_a_datos.py` | Genera `datos.json` desde el histórico: `python3 historico_a_datos.py historico_loto.md datos.json`. Así la app muestra siempre las mismas jugadas que la tarea programada. |
| `manifest.webmanifest`, `icon-*.png` | Para instalarla como app |
| `sw.js` | Abre la app sin conexión con los últimos datos guardados. Sube `VERSION` dentro del archivo cuando cambies `index.html`. |
| `data/historial/` | Histórico central: `sorteos.json` (resultados oficiales de leidsa.com) y `jugadas.json` (jugadas del sistema de cada sorteo, con aciertos). El generador de la app lo lee. |
| `.github/workflows/historial.yml` | Tarea de GitHub: después de cada sorteo (mié y sáb) lee el resultado en leidsa.com y actualiza el histórico. Se puede correr a mano en Actions → Histórico del Loto (con "todo" lee todos los sorteos que ofrece Leidsa). |
| `scripts/` | `leidsa_loto.py` lee los resultados de leidsa.com; `actualizar_historial.py` los agrega al histórico. |
| `.nojekyll` | Le dice a GitHub Pages que sirva los archivos tal cual |

## Publicarla en línea (GitHub Pages)

1. Sube estos archivos a la raíz del repositorio.
2. En el repositorio: **Settings → Pages → Branch: `main` / `(root)` → Save**.
3. En un minuto queda en `https://<tu-usuario>.github.io/jugada-millonaria/`.

## Formato de `datos.json`

```json
{
  "actualizado": "DD/MM/AAAA",
  "sorteos": [{"f": "05/12/2026", "d": "Sáb", "n": [5, 9, 18, 21, 24, 31], "m": 6, "s": 13, "nro": 2118}],
  "proximo": {"f": "09/12/2026", "d": "Mié", "jugadas": [{"t": "Consecutivos", "n": [10, 13, 17, 25, 31, 32], "m": 5}]},
  "jugadas": [{"f": "05/12/2026", "t": "Consecutivos", "n": [8, 11, 12, 21, 26, 37], "m": 12}]
}
```

`sorteos` y `jugadas` van del más reciente al más antiguo. `m` = Loto Más, `s` = Súper Más, `nro` = número de sorteo en leidsa.com (opcionales).

---

Todas las combinaciones tienen la misma probabilidad: 1 en 3,838,380 para acertar los 6. Los filtros no la aumentan. Juega con responsabilidad.
