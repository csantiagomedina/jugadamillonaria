"""Pruebas de la publicación del sorteo. Uso: python3 -m unittest discover tests

Cada prueba trabaja en una copia temporal: nunca toca los archivos reales.
"""
import importlib.util, json, os, shutil, subprocess, sys, tempfile, unittest
from datetime import datetime, timedelta

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cargar(nombre):
    spec = importlib.util.spec_from_file_location(nombre, os.path.join(RAIZ, f"scripts/{nombre}.py"))
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


comprobar, acumulado = cargar("comprobar"), cargar("acumulado_leidsa")


class Publicacion(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = os.path.join(t.name, "repo")
        shutil.copytree(RAIZ, self.dir, ignore=shutil.ignore_patterns(".git", "*.png"))

    def ruta(self, *p):
        return os.path.join(self.dir, *p)

    def correr(self, *args, falla=False):
        r = subprocess.run([sys.executable, "-I", *args], cwd=self.dir, capture_output=True, text=True)
        self.assertEqual(r.returncode != 0, falla, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def leer(self, nombre):
        with open(self.ruta(nombre), encoding="utf-8") as f:
            return json.load(f)

    def cambiar(self, nombre, viejo, nuevo):
        with open(self.ruta(nombre), encoding="utf-8") as f:
            txt = f.read()
        self.assertIn(viejo, txt)
        with open(self.ruta(nombre), "w", encoding="utf-8") as f:
            f.write(txt.replace(viejo, nuevo, 1))

    def sorteo(self, desde, numeros, nro):
        d = comprobar.siguiente(comprobar.fecha(desde))
        return {"f": d.strftime("%d/%m/%Y"), "n": sorted(numeros), "m": 7, "s": 9, "nro": nro}

    def publicar(self, sorteos):
        with open(self.ruta("leidsa.json"), "w", encoding="utf-8") as f:
            json.dump(sorteos, f)
        out = self.correr("scripts/publicar_sorteo.py", "leidsa.json", "resumen.json")
        if "SIN_CAMBIOS" not in out:
            self.correr("historico_a_datos.py", "historico_loto.md", "datos.json")
            self.correr("scripts/actualizar_historial.py", "leidsa.json")
        return out

    def test_datos_actuales(self):
        self.correr("scripts/comprobar.py")

    def test_sorteo_nuevo_con_premio(self):
        antes = self.leer("datos.json")
        j1, j2 = (j["n"] for j in antes["proximo"]["jugadas"])
        s = self.sorteo(antes["sorteos"][0]["f"], j1[:3] + j2[:3], 9001)
        self.publicar([s])
        self.correr("scripts/comprobar.py")
        d = self.leer("datos.json")
        self.assertEqual(d["sorteos"][0]["f"], s["f"])
        self.assertEqual([j["n"] for j in d["jugadas"][:2]], [j1, j2])
        self.assertEqual([len(v["aciertos"]) for v in self.leer("resumen.json")["validadas"]], [3, 3])
        self.assertNotEqual(d["proximo"]["f"], antes["proximo"]["f"])

    def test_correr_dos_veces_no_cambia_las_jugadas(self):
        s = self.sorteo(self.leer("datos.json")["sorteos"][0]["f"], [1, 9, 17, 25, 33, 40], 9001)
        self.publicar([s])
        antes = self.leer("datos.json")
        self.assertIn("SIN_CAMBIOS", self.publicar([s]))
        self.assertEqual(self.leer("datos.json"), antes)

    def test_dos_sorteos_atrasados(self):
        a = self.sorteo(self.leer("datos.json")["sorteos"][0]["f"], [1, 9, 17, 25, 33, 40], 9001)
        b = self.sorteo(a["f"], [2, 8, 16, 24, 32, 39], 9002)
        self.publicar([b, a])
        self.correr("scripts/comprobar.py")
        self.assertEqual([s["f"] for s in self.leer("datos.json")["sorteos"][:2]], [b["f"], a["f"]])

    def test_detecta_jugadas_distintas_en_la_app(self):
        d = self.leer("datos.json")
        d["proximo"]["jugadas"][0]["n"] = [1, 2, 3, 4, 5, 6]
        with open(self.ruta("datos.json"), "w", encoding="utf-8") as f:
            json.dump(d, f)
        self.assertIn("«proximo»", self.correr("scripts/comprobar.py", falla=True))

    def test_detecta_aciertos_mal_anotados(self):
        self.cambiar("historico_loto.md", "| 2 (19, 33) | No | No |", "| 3 (19, 22, 33) | No | Sí |")
        self.assertIn("son 2 aciertos", self.correr("scripts/comprobar.py", falla=True))

    def test_anota_el_ganador_cuando_baja_el_loto(self):
        # Acumulado del último sorteo publicado, con un monto que después baja
        f, n = (self.leer("datos.json")["sorteos"][0][k] for k in ("f", "n"))
        with open(self.ruta("data/acumulado/loto.json"), "w", encoding="utf-8") as a:
            json.dump({"sorteo": f, "total": 499000000, "loto": 99000000, "mas": 150000000, "super": 250000000}, a)
        antes = len(self.leer("data/ganadores/ganadores.json")["ganadores"])
        ultimo, _ = acumulado.sorteos(datetime.now(acumulado.RD))
        with open(self.ruta("m.json"), "w", encoding="utf-8") as a:
            json.dump([{"betName": "loto", "amount": 20}, {"betName": "mas", "amount": 150}, {"betName": "super", "amount": 250}], a)
        self.assertIn("OK: ", self.correr("scripts/acumulado_leidsa.py", "m.json"))
        g = self.leer("data/ganadores/ganadores.json")["ganadores"]
        if ultimo.strftime("%d/%m/%Y") == f:  # solo si no falta ningún sorteo por publicar
            self.assertEqual((len(g), g[-1]["f"], g[-1]["n"], g[-1]["monto"]), (antes + 1, f, n, 99000000))
        else:
            self.assertEqual(len(g), antes)
        self.assertIn("SIN_CAMBIOS", self.correr("scripts/acumulado_leidsa.py", "m.json"))
        self.correr("scripts/comprobar.py")

    def test_lee_el_html_de_leidsa(self):
        html = ('{"gameDrawId":"1_9001","gameFamilyName":"Loto","drawTime":"2026-12-31T01:00:00Z",'
                '"results":{"drawnValues":[{"drawnValues":[40,1,9,17,25,33]}],'
                '"bonusDraws":[{"drawnValues":[7]},{"drawnValues":[9]}]')
        with open(self.ruta("p.html"), "w", encoding="utf-8") as f:
            f.write(html.replace('"', '\\"'))
        self.assertEqual(json.loads(self.correr("scripts/leidsa_resultados.py", "p.html")),
                         [{"f": "30/12/2026", "n": [1, 9, 17, 25, 33, 40], "m": 7, "s": 9, "nro": 9001}])
        with open(self.ruta("p.html"), "w", encoding="utf-8") as f:
            f.write("<html></html>")
        self.correr("scripts/leidsa_resultados.py", "p.html", falla=True)


class Acumulado(unittest.TestCase):
    VIEJO = {"sorteo": "26/12/2026", "total": 427000000, "loto": 27000000, "mas": 150000000, "super": 250000000}

    def probar(self, loto, *cuando, viejo=None):
        m = acumulado.montos([{"betName": "loto", "amount": loto}, {"betName": "mas", "amount": 150},
                              {"betName": "super", "amount": 250}])
        return acumulado.actualizar(viejo or self.VIEJO, m, datetime(*cuando, tzinfo=acumulado.RD))

    def test_espera_a_que_leidsa_cambie_el_monto(self):
        self.assertIsNone(self.probar(27, 2026, 12, 26, 20, 0))  # antes del sorteo
        self.assertIsNone(self.probar(27, 2026, 12, 26, 23, 40))
        self.assertIsNone(self.probar(27, 2026, 12, 27, 10, 15))

    def test_sube_sin_ganador(self):
        a = self.probar(30, 2026, 12, 27, 8, 15)
        self.assertEqual((a["sorteo"], a["loto"], a["total"]), ("30/12/2026", 30000000, 430000000))
        self.assertIn("no hubo ganador", a["nota"])
        self.assertIsNone(self.probar(30, 2026, 12, 27, 10, 15, viejo=a))  # la segunda vez no cambia nada

    def test_baja_con_ganador(self):
        self.assertIn(": hubo ganador", self.probar(20, 2026, 12, 27, 8, 15)["nota"])

    def test_mismo_monto_despues_de_20_horas(self):
        a = self.probar(27, 2026, 12, 27, 18, 15)
        self.assertEqual((a["sorteo"], a["loto"]), ("30/12/2026", 27000000))
        self.assertNotIn("ganador", a["nota"])

    def test_no_dice_ganador_si_falto_un_sorteo(self):
        self.assertNotIn("ganador", self.probar(33, 2026, 12, 31, 8, 15)["nota"])

    def test_rechaza_montos_raros(self):
        for v in (0, -1, None, "27", 27000000):
            with self.assertRaises(ValueError):
                self.probar(v, 2026, 12, 27, 8, 15)


class Vigencia(unittest.TestCase):
    def test_margen_de_11_horas(self):
        def toca(*a):
            return comprobar.ultimo_esperado(datetime(*a, tzinfo=comprobar.RD)).strftime("%d/%m/%Y")
        self.assertEqual(toca(2026, 12, 30, 23, 0), "26/12/2026")  # noche del sorteo: aún no se exige
        self.assertEqual(toca(2026, 12, 31, 7, 59), "26/12/2026")
        self.assertEqual(toca(2026, 12, 31, 8, 15), "30/12/2026")
        self.assertEqual(toca(2027, 1, 3, 10, 15), "02/01/2027")


if __name__ == "__main__":
    unittest.main()
