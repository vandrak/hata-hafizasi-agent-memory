"""FTS5 yan indeksi testleri: hızlanma, nadir hata kodu top-1, otomatik yenileme, sessiz fallback."""
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import unittest

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COZUM = os.path.join(KOK, "cozum")
sys.path.insert(0, COZUM)
import cozum  # noqa: E402
import indeks  # noqa: E402


def yaz_kayitlar(yol, kayitlar):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "w", encoding="utf-8", newline="\n") as f:
        for k in kayitlar:
            f.write(json.dumps(k, ensure_ascii=False) + "\n")


def sentetik_kayitlar(n=1000):
    """Cogu genel kelimelerle dolu, birkaci nadir hata kodlu 1000 kayit."""
    genel = ["error", "failed", "timeout", "database", "locked", "address", "already", "port",
             "connection", "service", "worker", "request", "retry", "socket", "server", "network"]
    kayitlar = []
    for i in range(1, n + 1):
        if i == 771:
            belirti = "SQLITE_BUSY database is locked in worker while writing checkpoint file"
            imza = "SQLITE_BUSY database is locked"
        elif i == 772:
            belirti = "Error: listen EADDRINUSE address already in use 0.0.0.0:3000 service start"
            imza = "EADDRINUSE address already in use"
        elif i % 97 == 0:
            belirti = "SQLITE_BUSY database is locked retry failed in request worker %d" % (i % 13)
            imza = ""
        elif i % 89 == 0:
            belirti = "listen EADDRINUSE address already in use port retry failed %d" % (i % 17)
            imza = ""
        else:
            kel = [genel[(i * 7 + j * 3) % len(genel)] for j in range(6)]
            belirti = " ".join(kel) + " code_%d detail_%d" % (i, i * 3 % 101)
            imza = ""
        kayitlar.append({"id": "C%04d" % i, "tarih": "2026-12-01", "alan": "genel", "belirti": belirti,
                         "imza": imza, "kok": "kök %d" % i, "cozum": "çözüm %d" % i,
                         "basarisiz": [], "isabet": i % 3, "tutmadi": 0})
    return kayitlar


class IndeksTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.veri = os.path.join(self.tmp, "veri")
        os.makedirs(self.veri)
        self.jsonl = os.path.join(self.veri, "kayitlar.jsonl")
        self.eski = (cozum.F, cozum.BIRLESIK, cozum.D)
        cozum.D = self.veri
        cozum.F = self.jsonl
        cozum.BIRLESIK = False

    def tearDown(self):
        cozum.F, cozum.BIRLESIK, cozum.D = self.eski

    def test_fts5_ve_yan_indeks_yolu(self):
        self.assertTrue(indeks.fts5_var())
        self.assertEqual(indeks.indeks_yolu(self.jsonl), os.path.join(self.veri, ".kayitlar.fts.sqlite"))

    def test_p50_hizlanma_en_az_3x(self):
        if not indeks.fts5_var():
            self.skipTest("FTS5 bu sqlite derlemesinde yok")
        kayitlar = sentetik_kayitlar(1000)
        yaz_kayitlar(self.jsonl, kayitlar)
        cozum.ara("database locked timeout error")  # indeksi kur
        self.assertTrue(os.path.isfile(indeks.indeks_yolu(self.jsonl)))
        sorgular = ["database locked timeout error", "worker service request retry", "socket server network error",
                    "SQLITE_BUSY database is locked", "EADDRINUSE address already in use",
                    "connection timeout retry request", "locked database worker writing", "port already used error",
                    "service network failed", "retry socket worker"] * 3
        sure_fts, sure_lineer = [], []
        for q in sorgular:
            t = time.perf_counter(); cozum.ara(q, esik=0.2, en_cok=5); sure_fts.append(time.perf_counter() - t)
            t = time.perf_counter(); cozum.lineer_ara(q, esik=0.2, en_cok=5); sure_lineer.append(time.perf_counter() - t)
        p50_fts, p50_lineer = statistics.median(sure_fts), statistics.median(sure_lineer)
        print("\nBENCHMARK 1000 kayit: lineer p50=%.2f ms, FTS5 p50=%.2f ms, hizlanma=%.1fx" %
              (p50_lineer * 1000, p50_fts * 1000, p50_lineer / max(p50_fts, 1e-9)))
        self.assertGreaterEqual(p50_lineer / max(p50_fts, 1e-9), 3.0)

    def test_nadir_hata_kodu_top1(self):
        if not indeks.fts5_var():
            self.skipTest("FTS5 bu sqlite derlemesinde yok")
        yaz_kayitlar(self.jsonl, sentetik_kayitlar(1000))
        cozum.ara("database locked error")  # indeksi kur
        sqlite_sorgular = ["SQLITE_BUSY database is locked in worker",
                           "Error SQLITE_BUSY database is locked retry",
                           "SQLITE_BUSY database is locked while writing checkpoint file",
                           "SQLITE_BUSY database is locked error request",
                           "SQLITE_BUSY database is locked writing checkpoint"]
        port_sorgular = ["Error: listen EADDRINUSE address already in use 0.0.0.0:3000",
                         "listen EADDRINUSE address already in use port",
                         "EADDRINUSE address already in use server start",
                         "Error listen EADDRINUSE address already in use service",
                         "EADDRINUSE address already in use 8080"]
        fts_hit = lineer_hit = 0
        for q, hedef in [(q, "C0771") for q in sqlite_sorgular] + [(q, "C0772") for q in port_sorgular]:
            a = cozum.ara(q, esik=0.2, en_cok=5)
            b = cozum.lineer_ara(q, esik=0.2, en_cok=5)
            fts_id = a[0][1]["id"] if a else None
            lineer_id = b[0][1]["id"] if b else None
            self.assertEqual(fts_id, lineer_id, q)  # FTS yolundaki top-1 lineer ile ayni olmali
            fts_hit += int(fts_id == hedef)
            lineer_hit += int(lineer_id == hedef)
        self.assertGreaterEqual(fts_hit, lineer_hit)
        self.assertGreaterEqual(fts_hit, 9)

    def test_elle_degistirilen_jsonl_otomatik_yenilenir(self):
        yaz_kayitlar(self.jsonl, [{"id": "C001", "belirti": "alpha bravo charlie failure", "imza": "",
                                   "cozum": "a", "basarisiz": []}])
        ilk = cozum.ara("alpha bravo charlie", esik=0.2, en_cok=3)
        self.assertEqual([k["id"] for _, k in ilk], ["C001"])
        db = indeks.indeks_yolu(self.jsonl)
        self.assertTrue(os.path.isfile(db))
        with open(self.jsonl, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"id": "C002", "belirti": "ZETAQUUX omega delta failure", "imza": "",
                                "cozum": "b", "basarisiz": []}, ensure_ascii=False) + "\n")
        sonra = cozum.ara("ZETAQUUX omega delta", esik=0.2, en_cok=3)
        self.assertEqual([k["id"] for _, k in sonra], ["C002"])
        # farkli icerik ayni boyutta olsa bile mtime degisince yenilenir
        time.sleep(0.02)
        yaz_kayitlar(self.jsonl, [{"id": "C003", "belirti": "OMEGAUNIQUE yankee zulu failure", "imza": "",
                                   "cozum": "c", "basarisiz": []}])
        uc = cozum.ara("OMEGAUNIQUE yankee zulu", esik=0.2, en_cok=3)
        self.assertEqual([k["id"] for _, k in uc], ["C003"])

    def test_fts5_yoksa_sessiz_lineer_fallback(self):
        yaz_kayitlar(self.jsonl, [{"id": "C001", "belirti": "alpha bravo charlie failure", "imza": "",
                                   "cozum": "a", "basarisiz": []}])
        eski_fts, eski_aday = indeks._FTS5, indeks.ara_adaylari
        try:
            indeks._FTS5 = False
            r = cozum.ara("alpha bravo charlie", esik=0.2, en_cok=3)
            self.assertEqual([k["id"] for _, k in r], ["C001"])
            self.assertEqual(indeks.ara_adaylari("alpha", [(self.jsonl, None)]), None)
            indeks._FTS5 = True
            indeks.ara_adaylari = lambda *a, **kw: None
            r = cozum.ara("alpha bravo charlie", esik=0.2, en_cok=3)
            self.assertEqual([k["id"] for _, k in r], ["C001"])
        finally:
            indeks._FTS5, indeks.ara_adaylari = eski_fts, eski_aday

    def test_cli_ara_yan_indeks_olusturur(self):
        yaz_kayitlar(self.jsonl, [{"id": "C001", "belirti": "alpha bravo charlie failure", "imza": "",
                                   "cozum": "a", "basarisiz": []}])
        env = dict(os.environ, COZUM_AGI_DIR=self.veri, PYTHONUTF8="1")
        r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(COZUM, "cozum.py"), "ara", "alpha bravo charlie"],
                           capture_output=True, text=True, encoding="utf-8", env=env, cwd=self.tmp, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("[C001]", r.stdout)
        self.assertTrue(os.path.isfile(indeks.indeks_yolu(self.jsonl)))


if __name__ == "__main__":
    unittest.main()
