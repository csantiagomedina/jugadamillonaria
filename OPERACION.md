# Operación de La Jugada Millonaria

Prácticas de ITIL aplicadas, solo las que sirven a un proyecto de una persona.

## El servicio

- **Qué da:** resultado validado y 2 jugadas nuevas después de cada sorteo (miércoles y sábado, 9:00 PM RD).
- **Meta:** publicado a más tardar a las 8:15 AM del día siguiente.
- **Fuente de verdad:** `historico_loto.md` en `main`. `datos.json` y `data/historial/` salen de ahí. No se editan a mano.
- **Quién publica:** la tarea de GitHub «Publicar sorteo del Loto». Las tareas de Claude comprueban, la activan si falta el sorteo y avisan.
- **Acumulado del banner:** `data/acumulado/loto.json`. Lo actualiza la misma tarea de GitHub cuando Leidsa publica el nuevo, a más tardar a las 6:15 PM del día siguiente. Mientras tanto la página dice «Acumulado al ...». Si solo bajó el Loto, anota también el ganador en `data/ganadores/ganadores.json`, con la provincia por confirmar.

## Monitoreo

Cada corrida comprueba tres cosas: que los datos coincidan, que la página muestre lo mismo que `main` y que no falte ningún sorteo. Si algo falla, abre un issue con la etiqueta `incidente` y lo cierra sola cuando una corrida sale bien.

## Incidentes

| Qué pasa | Qué hacer |
|---|---|
| Falta un sorteo | Actions → «Publicar sorteo del Loto» → Run workflow |
| La página muestra datos viejos | Lo mismo, marcando «Volver a publicar la página» |
| Falla «Leer resultados de leidsa.com» | Esperar la próxima corrida. Si falla dos sorteos seguidos, Leidsa cambió su página: corregir `PATRON` en `scripts/leidsa_resultados.py` |
| Falla «Comprobar que se pudo leer el acumulado» | El sorteo se publicó igual. Esperar la próxima corrida. Si se repite, Leidsa cambió sus montos: revisar `URL` en `scripts/acumulado_leidsa.py` |
| Falla «Comprobar los datos» | No se guardó nada. El mensaje dice qué no cuadra; corregir `historico_loto.md` con un pull request |
| El resultado publicado está mal | Volver atrás (abajo) y correr la tarea otra vez |

Nunca se generan jugadas nuevas si `main` ya tiene las del próximo sorteo.

## Cambios

1. Rama y pull request. Las pruebas corren solas; no se une con pruebas en rojo.
2. Si cambia `index.html`, subir `VERSION` en `sw.js`.
3. Probar antes: `python3 -m unittest discover tests` y `python3 scripts/comprobar.py`.

Las publicaciones de cada sorteo son cambios estándar: entran directo a `main`, ya comprobadas.

## Volver atrás y respaldo

- Deshacer un cambio: `git revert <commit>` y push. `main` no permite borrar ni reescribir el historial.
- El respaldo es el historial de git: cada sorteo es un commit.

## Seguridad

- Los únicos secretos son `TELEGRAM_BOT_TOKEN` y `TELEGRAM_CHAT_ID`, en Settings → Secrets. Nunca en un archivo: el repositorio es público.
- Cada tarea de GitHub tiene solo los permisos que usa.
