"""Pruebas de la publicación del sorteo. Uso: python3 -m unittest discover tests

Cada prueba trabaja en una copia temporal: nunca toca los archivos reales.
"""
import importlib.util, json, os, shutil, subprocess, sys, tempfile, unittest
from datetime import datetime, timedelta

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("comprobar", os.path.join(RAIZ, "scripts/comprobar.py"))
comprobar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(comprobar)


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
