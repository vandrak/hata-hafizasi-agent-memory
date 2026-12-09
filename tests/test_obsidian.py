"""obsidian-aktar/obsidian-oku, sar, sir gizleme, BOM ve es zamanli yazim testleri."""
import json, os, subprocess, sys, unittest
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_cozum import Taban, COZUM


def oku(yol, kip="r", **kw):
    with open(yol, kip, **({} if "b" in kip else {"encoding": "utf-8"}), **kw) as f:
        return f.read()


def yaz(yol, metin, kodlama="utf-8"):
    with open(yol, "w", encoding=kodlama, newline="") as f:
        f.write(metin)


class ObsidianTest(Taban):
    def setUp(self):
        super().setUp()
        self.kasa = os.path.join(self.tmp, "kasa")
        os.makedirs(self.kasa)

    def kayitlar(self):
        with open(os.path.join(self.veri, "kayitlar.jsonl"), encoding="utf-8") as f:
            return [json.loads(l) for l in f if l.strip()]

    def not_yolu(self, ad):
        return os.path.join(self.kasa, "Hata-Hafizasi", ad + ".md")

    def test_aktar_idempotent_ve_notlar_korunur(self):
        rc, out = self.kos("cozum.py", "obsidian-aktar", "--kasa", self.kasa)
        self.assertEqual(rc, 0, out)
        k0 = self.kayitlar()[0]
        yol = self.not_yolu(k0["id"])
        metin = oku(yol)
        self.assertTrue(metin.startswith("---\ntype: \"hata-cozumu\"\nid: "))
        for parca in ("tags: [", "alan: ", "durum: ", "hh_ozet: ", "## Çözüm", "## Tutmayanlar", "[[MOC ", "## Notlar"):
            self.assertIn(parca, metin)
        self.assertNotIn("\r", metin)
        self.assertTrue(os.path.exists(os.path.join(self.kasa, "Hata-Hafizasi", "MOC.md")))
        with open(yol, "a", encoding="utf-8", newline="\n") as f:
            f.write("\nbenim notum\n")
        rc, out = self.kos("cozum.py", "obsidian-aktar", "--kasa", self.kasa)
        self.assertIn("0 not yazıldı", out)
        self.assertIn("benim notum", oku(yol))

    def test_oku_not_duzenlemesini_geri_alir_cakismada_jsonl_esas(self):
        self.kos("cozum.py", "obsidian-aktar", "--kasa", self.kasa)
        k0 = self.kayitlar()[0]
        yol = self.not_yolu(k0["id"])
        metin = oku(yol)
        metin = metin.replace("## Tutmayanlar\n_(yok)_", "## Tutmayanlar\n- 2026-12-09: şu denendi, tutmadı")
        metin = metin.replace(k0["cozum"], "yeni çözüm metni", 1)
        open(yol, "w", encoding="utf-8", newline="\n").write(metin)
        rc, out = self.kos("cozum.py", "obsidian-oku", "--kasa", self.kasa)
        self.assertIn("uygulandı " + k0["id"], out)
        self.assertIn("kuru çalışma", out)
        self.assertEqual(self.kayitlar()[0]["cozum"], k0["cozum"])
        rc, out = self.kos("cozum.py", "obsidian-oku", "--kasa", self.kasa, "--yaz")
        yeni = self.kayitlar()[0]
        self.assertEqual(yeni["cozum"], "yeni çözüm metni")
        self.assertEqual(yeni["basarisiz"][-1]["not"], "şu denendi, tutmadı")
        # JSONL ayrıca değişince çakışma: JSONL esas
        self.kos("cozum.py", "obsidian-aktar", "--kasa", self.kasa)
        metin = oku(yol).replace("yeni çözüm metni", "nottan gelen")
        open(yol, "w", encoding="utf-8", newline="\n").write(metin)
        self.kos("cozum.py", "alternatif", k0["id"], "jsonldan gelen")
        rc, out = self.kos("cozum.py", "obsidian-oku", "--kasa", self.kasa, "--yaz")
        self.assertIn("çakışma " + k0["id"], out)
        self.assertEqual(self.kayitlar()[0]["cozum"], "jsonldan gelen")

    def test_kasa_yoksa_ve_alt_disari_cikamaz(self):
        rc, out = self.kos("cozum.py", "obsidian-aktar", "--kasa", os.path.join(self.tmp, "yok"))
        self.assertNotEqual(rc, 0)
        rc, out = self.kos("cozum.py", "obsidian-aktar", "--kasa", self.kasa, "--alt", "../disari")
        self.assertNotEqual(rc, 0)

    def test_sir_kayda_ve_nota_girmez(self):
        sir = "ghp_" + "a1B2c3D4e5" * 3
        rc, out = self.kos("cozum.py", "ekle", "--belirti", "deneme hatası xyz", "--cozum", "token=" + sir + " ile gir")
        self.assertEqual(rc, 0, out)
        ham = oku(os.path.join(self.veri, "kayitlar.jsonl"))
        self.assertNotIn(sir, ham)
        self.assertIn("***REDACTED***", ham)
        rc, out = self.kos("cozum.py", "ekle", "--belirti", "gizli blok denemesi", "--cozum", "adım <private>iç bilgi 12345</private> sonra devam")
        self.assertNotIn("iç bilgi", oku(os.path.join(self.veri, "kayitlar.jsonl")))


class DayaniklilikTest(Taban):
    def test_bom_ve_sozluk_olmayan_satir(self):
        yol = os.path.join(self.veri, "kayitlar.jsonl")
        icerik = oku(yol)
        open(yol, "w", encoding="utf-8-sig", newline="").write("[1,2]\n" + icerik)
        rc, out = self.kos("cozum.py", "listele")
        self.assertEqual(rc, 0, out)
        self.assertTrue(out.strip())

    def test_yazim_lf_ve_es_zamanli_ekle(self):
        def ekle(i):
            return self.kos("cozum.py", "ekle", "--belirti", f"paralel deneme {i} xyz", "--cozum", f"c{i}")
        with ThreadPoolExecutor(4) as ex:
            sonuc = list(ex.map(ekle, range(4)))
        self.assertTrue(all(rc == 0 for rc, _ in sonuc), sonuc)
        ham = oku(os.path.join(self.veri, "kayitlar.jsonl"), "rb")
        self.assertNotIn(b"\r\n", ham)
        satirlar = [json.loads(l) for l in ham.decode("utf-8").splitlines() if l.strip()]
        kimlikler = [k["id"] for k in satirlar]
        self.assertEqual(len(kimlikler), len(set(kimlikler)))
        self.assertEqual(sum(1 for k in satirlar if k["belirti"].startswith("paralel deneme")), 4)

    def test_sar_cikis_kodunu_korur_ve_hafizada_arar(self):
        r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(COZUM, "cozum.py"), "sar", "--", sys.executable, "-c",
                            "import sys; print('merhaba'); sys.exit(7)"], capture_output=True, text=True, encoding="utf-8", env=self.env, timeout=30)
        self.assertEqual(r.returncode, 7)
        self.assertIn("merhaba", r.stdout)
        r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(COZUM, "cozum.py"), "sar", "--", sys.executable, "-c", "print('tamam')"],
                           capture_output=True, text=True, encoding="utf-8", env=self.env, timeout=30)
        self.assertEqual((r.returncode, r.stdout.strip(), r.stderr.strip()), (0, "tamam", ""))
        r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(COZUM, "cozum.py"), "sar", "--", "bu-komut-yok-xyz"],
                           capture_output=True, text=True, encoding="utf-8", env=self.env, timeout=30)
        self.assertEqual(r.returncode, 127)


if __name__ == "__main__":
    unittest.main()
