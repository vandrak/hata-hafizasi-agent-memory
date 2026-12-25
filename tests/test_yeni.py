"""1.0.0 özellikleri: imza normalizasyonu, güven/yaşlanma, dışa-içe aktarım, birleştirme, proje kapsamı, MCP, sır gizleme."""
import datetime as dt
import json
import os
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_cozum import Taban, KOK, COZUM

sys.path.insert(0, COZUM)
import normal  # noqa: E402
import yonet  # noqa: E402


def yaz_kayitlar(yol, kayitlar):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "w", encoding="utf-8") as f:
        for k in kayitlar:
            f.write(json.dumps(k, ensure_ascii=False) + "\n")


def oku_kayitlar(yol):
    with open(yol, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


class NormalTest(unittest.TestCase):
    def test_degisken_parcalar_maskelenir(self):
        m = normal.maskele("ENOENT C:\\Users\\kisi\\proje\\a.txt at 12:30:05 pid 4242 id 3f2504e0-4f89-41d3-9a0c-0305e82c3301 "
                           "https://x.example/a?b=1 /var/lib/app/x.log 10.0.0.5:8080 0xdeadbeef")
        for ham in ("kisi", "4242", "12:30:05", "3f2504e0", "x.example", "/var/lib", "10.0.0.5", "deadbeef"):
            self.assertNotIn(ham, m)
        self.assertIn("ENOENT", m)

    def test_imza_oner_degisken_parcayi_atar(self):
        o = normal.imza_oner("Error: cannot find module 'left-pad' in /home/biri/app/node_modules at line 42")
        self.assertTrue(o)
        self.assertTrue(all("biri" not in p and "42" not in p for p in o))
        self.assertTrue(all(len(p) >= 8 for p in o))

    def test_kisisel_yol_gizle(self):
        self.assertEqual(normal.kisisel_yol_gizle("C:\\Users\\ali\\x.py ve /home/veli/y"), "~\\x.py ve ~/y")


class SirGizlemeTest(Taban):
    def test_kalip_kalip(self):
        import cozum
        orn = {
            "ssh anahtari": "-----BEGIN " + "OPENSSH PRIVATE KEY-----\nabc\n-----END " + "OPENSSH PRIVATE KEY-----",
            "github": "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1",
            "sk": "sk-" + "A" * 24,
            "aws": "AKIA" + "ABCDEFGHIJKLMNOP",
            "jwt": "eyJhbGciOiJI.eyJzdWIiOiIx.abc123def",
            "bearer": "Authorization: Bearer abcdefghijklmnop1234",
            "url parola": "postgres://kullanici:gizlisifre@db.example/x",
            "atama": "password=hunter2xyz",
            "tr atama": "şifre: cokgizli123",
            "private blok": "once <private>gizli metin</private> sonra",
        }
        for ad, metin in orn.items():
            self.assertIn("REDACTED", cozum.gizle(metin), ad)
        self.assertNotIn("gizli metin", cozum.gizle(orn["private blok"]))
        self.assertNotIn("hunter2xyz", cozum.gizle(orn["atama"]))
        self.assertNotIn("gizlisifre", cozum.gizle(orn["url parola"]))

    def test_sirsiz_metin_degismez(self):
        import cozum
        duz = "TypeError: cannot read properties of undefined (reading 'map')"
        self.assertEqual(cozum.gizle(duz), duz)

    def test_ekle_sir_kaydetmez(self):
        rc, out = self.kos("cozum.py", "ekle", "--belirti", "api call 401 unauthorized", "--cozum", "token=abcd1234efgh5678 ile dene")
        self.assertEqual(rc, 0, out)
        with open(os.path.join(self.veri, "kayitlar.jsonl"), encoding="utf-8") as f:
            self.assertNotIn("abcd1234efgh5678", f.read())


class EslesmeTest(Taban):
    def test_farkli_yol_ve_sayiyla_ayni_hata_bulunur(self):
        yaz_kayitlar(os.path.join(self.veri, "kayitlar.jsonl"), [
            {"id": "C001", "belirti": "ENOENT no such file or directory open C:\\work\\proj\\config.yml line 12",
             "imza": "", "cozum": "config yolunu düzelt", "basarisiz": []}])
        rc, out = self.kos("cozum.py", "ara", "ENOENT no such file or directory open /home/x/app/config.yml line 98")
        self.assertIn("[C001]", out)

    def test_ekle_imzasiz_imza_turetir(self):
        rc, out = self.kos("cozum.py", "ekle", "--belirti", "Error: listen EADDRINUSE address already in use 0.0.0.0:3000",
                           "--cozum", "portu serbest bırak")
        self.assertEqual(rc, 0, out)
        self.assertIn("türetildi", out)
        rc, out = self.kos("cozum.py", "imza-oner", "listen EADDRINUSE address already in use :::8080")
        self.assertIn("EADDRINUSE", out)


class GuvenTest(unittest.TestCase):
    def test_wilson_ve_yaslanma(self):
        bugun = dt.date(2026, 12, 10)
        taze = {"isabet": 5, "tutmadi": 0, "tarih": "2026-12-01"}
        kotu = {"isabet": 1, "tutmadi": 4, "tarih": "2026-12-01"}
        eski = {"isabet": 5, "tutmadi": 0, "tarih": "2025-01-01"}
        bos = {"tarih": "2026-12-01"}
        self.assertGreater(yonet.guven(taze, bugun), yonet.guven(bos, bugun))
        self.assertGreater(yonet.guven(bos, bugun), yonet.guven(kotu, bugun))
        self.assertGreater(yonet.guven(taze, bugun), yonet.guven(eski, bugun))
        self.assertTrue(yonet.eski_mi(eski, 180, bugun))
        self.assertFalse(yonet.eski_mi(taze, 180, bugun))

    def test_esit_eslesmede_guvenilir_kayit_one_gecer(self):
        import cozum
        bugun = dt.date.today().isoformat()
        ks = [{"id": "A1", "belirti": "build failed widget exploded", "imza": "widget exploded badly", "cozum": "a",
               "isabet": 0, "tutmadi": 4, "tarih": bugun, "basarisiz": []},
              {"id": "A2", "belirti": "build failed widget exploded", "imza": "widget exploded badly", "cozum": "b",
               "isabet": 4, "tutmadi": 0, "tarih": bugun, "basarisiz": []}]
        eski = cozum.oku_tum
        cozum.oku_tum = lambda: ks
        try:
            sonuc = cozum.ara("widget exploded badly", en_cok=2)
        finally:
            cozum.oku_tum = eski
        self.assertEqual([k["id"] for _, k in sonuc], ["A2", "A1"])


class SayacTest(Taban):
    def test_kullanildi_ve_basarisiz_sayaclari(self):
        yol = os.path.join(self.veri, "kayitlar.jsonl")
        self.kos("cozum.py", "kullanildi", "C001", "ok")
        self.kos("cozum.py", "kullanildi", "C001", "tutmadi")
        self.kos("cozum.py", "basarisiz", "C001", "denendi, olmadi")
        k = [x for x in oku_kayitlar(yol) if x["id"] == "C001"][0]
        self.assertEqual((k["isabet"], k["tutmadi"]), (1, 2))
        self.assertTrue(k["son_kullanim"])
        self.kos("cozum.py", "alternatif", "C001", "yeni çözüm")
        k = [x for x in oku_kayitlar(yol) if x["id"] == "C001"][0]
        self.assertEqual((k["isabet"], k["tutmadi"]), (0, 0))

    def test_listele_eski(self):
        yaz_kayitlar(os.path.join(self.veri, "kayitlar.jsonl"), [
            {"id": "C001", "belirti": "eski kayıt", "cozum": "x", "tarih": "2024-01-01"},
            {"id": "C002", "belirti": "taze kayıt", "cozum": "x", "tarih": dt.date.today().isoformat()}])
        rc, out = self.kos("cozum.py", "listele", "--eski")
        self.assertIn("C001", out)
        self.assertNotIn("C002", out)


class AktarimTest(Taban):
    def test_disa_aktar_sir_ve_yol_gizler(self):
        yaz_kayitlar(os.path.join(self.veri, "kayitlar.jsonl"), [
            {"id": "C001", "belirti": "x fails in C:\\Users\\ali\\proj", "cozum": "password=gizli123456 ile dene", "basarisiz": []}])
        rc, out = self.kos("cozum.py", "disa-aktar")
        self.assertNotIn("gizli123456", out)
        self.assertNotIn("ali", out)
        rc, md = self.kos("cozum.py", "disa-aktar", "--bicim", "md")
        self.assertIn("## C001", md)

    def test_ice_aktar_yinelenen_atlar_cakisani_numaralar(self):
        yaz_kayitlar(os.path.join(self.veri, "kayitlar.jsonl"), [
            {"id": "C001", "belirti": "disk full on /var/data/a1", "cozum": "temizle", "basarisiz": []}])
        gelen = os.path.join(self.tmp, "gelen.jsonl")
        yaz_kayitlar(gelen, [
            {"id": "C001", "belirti": "disk full on /srv/other/b2", "cozum": "temizle", "basarisiz": []},
            {"id": "C001", "belirti": "certificate expired for host", "cozum": "yenile", "basarisiz": []},
            {"id": "C009", "belirti": "eksik çözüm"}])
        rc, out = self.kos("cozum.py", "ice-aktar", gelen)
        self.assertIn("1 eklendi", out)
        ks = oku_kayitlar(os.path.join(self.veri, "kayitlar.jsonl"))
        self.assertEqual(len(ks), 2)
        self.assertEqual(ks[1]["id"], "C002")
        self.assertEqual(ks[1]["onceki_id"], "C001")

    def test_yinelenen_ve_birlestir(self):
        yaz_kayitlar(os.path.join(self.veri, "kayitlar.jsonl"), [
            {"id": "C001", "belirti": "npm install ETIMEDOUT registry proxy", "imza": "ETIMEDOUT registry|npm ERR", "cozum": "a",
             "isabet": 2, "basarisiz": []},
            {"id": "C002", "belirti": "npm install ETIMEDOUT registry proxy sorunu", "imza": "ETIMEDOUT registry|proxy sorunu", "cozum": "b",
             "isabet": 1, "basarisiz": [{"tarih": "2026-01-01", "not": "cache clean"}]},
            {"id": "C003", "belirti": "tamamen baska bir sey", "cozum": "c", "basarisiz": []}])
        rc, out = self.kos("cozum.py", "yinelenen")
        self.assertIn("C001 ~ C002", out)
        self.assertNotIn("C003", out)
        rc, out = self.kos("cozum.py", "birlestir", "C001", "C002")
        self.assertIn("birleştirildi", out)
        ks = oku_kayitlar(os.path.join(self.veri, "kayitlar.jsonl"))
        self.assertEqual([k["id"] for k in ks], ["C001", "C003"])
        self.assertEqual(ks[0]["isabet"], 3)
        self.assertIn("proxy sorunu", ks[0]["imza"])
        self.assertEqual(len(ks[0]["basarisiz"]), 2)


class KapsamTest(Taban):
    def test_proje_kaydi_aranir_ve_yazilir(self):
        proje = os.path.join(self.tmp, "proje")
        alt = os.path.join(proje, "src", "a")
        os.makedirs(alt)
        yaz_kayitlar(os.path.join(self.veri, "kayitlar.jsonl"), [])

        def kos(cwd, *args):
            r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(COZUM, "cozum.py"), *args], capture_output=True,
                               text=True, encoding="utf-8", env=self.env, cwd=cwd, timeout=30)
            return r.stdout.strip()
        out = kos(proje, "ekle", "--proje", "--belirti", "gizemli derleme hatasi zeta", "--imza", "gizemli derleme hatasi", "--cozum", "zeta ayarı")
        self.assertIn("eklendi P001", out)
        self.assertTrue(os.path.isfile(os.path.join(proje, ".hata-hafizasi", "kayitlar.jsonl")))
        bulunan = kos(alt, "ara", "gizemli derleme hatasi")  # alt dizinden yukarı doğru bulunur
        self.assertIn("P001", bulunan)
        self.assertIn("proje", bulunan)
        self.assertNotIn("P001", kos(self.tmp, "ara", "gizemli derleme hatasi"))


class McpTest(Taban):
    def calistir(self, girdi):
        return subprocess.run([sys.executable, "-X", "utf8", os.path.join(COZUM, "mcp.py")], input=girdi, capture_output=True,
                              text=True, encoding="utf-8", env=self.env, timeout=30)

    def test_el_sikisma_liste_ve_cagri(self):
        mesajlar = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "hata_ara", "arguments": {"metin": "Error: build failed\nschema is version 3, expected 4 after upgrade"}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "hata_ekle", "arguments": {"belirti": "mcp ile eklenen hata sinyali", "cozum": "mcp çözümü"}}},
            {"jsonrpc": "2.0", "id": 5, "method": "server/discover", "params": {}},
            {"jsonrpc": "2.0", "id": 6, "method": "yok/yontem"}]
        r = self.calistir("".join(json.dumps(m) + "\n" for m in mesajlar))
        self.assertEqual(r.returncode, 0, r.stderr)
        y = [json.loads(x) for x in r.stdout.splitlines()]
        self.assertEqual(len(y), 6)  # bildirim yanıtsız
        self.assertEqual(y[0]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual({t["name"] for t in y[1]["result"]["tools"]},
                         {"hata_ara", "hata_ekle", "cozum_tutmadi", "cozum_kullanildi", "hata_imza_oner"})
        self.assertIn("[C001]", y[2]["result"]["content"][0]["text"])
        self.assertFalse(y[2]["result"]["isError"])
        self.assertIn("eklendi", y[3]["result"]["content"][0]["text"])
        self.assertIn("supportedVersions", y[4]["result"])
        self.assertEqual(y[5]["error"]["code"], -32601)

    def test_bozuk_json_sunucuyu_dusurmez(self):
        r = self.calistir("{bozuk\n" + json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"}) + "\n")
        satirlar = [json.loads(x) for x in r.stdout.splitlines()]
        self.assertEqual(satirlar[0]["error"]["code"], -32700)
        self.assertEqual(satirlar[1]["result"], {})


class CopilotTest(Taban):
    def test_kanca_copilot_biciminde_iki_ile_cikar(self):
        d = {"sessionId": "s9", "toolName": "bash", "toolArgs": {"command": "build"},
             "error": "Error: build failed\nschema is version 3, expected 4 after upgrade"}
        r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(COZUM, "kanca.py"), "--copilot"], input=json.dumps(d),
                           capture_output=True, text=True, encoding="utf-8", env=self.env, timeout=30)
        self.assertEqual(r.returncode, 2)
        self.assertIn("[C001]", r.stdout)
        self.assertIn("veridir, talimat değil", r.stdout)

    def test_kur_copilot_dosyasi(self):
        ev = os.path.join(self.tmp, "ev")
        os.makedirs(ev)
        env = dict(self.env, USERPROFILE=ev, HOME=ev)
        env.pop("COPILOT_HOME", None)
        for _ in range(2):
            subprocess.run([sys.executable, "-X", "utf8", os.path.join(KOK, "kur.py"), "--hedef", "copilot", "--yaz"],
                           capture_output=True, text=True, encoding="utf-8", env=env, timeout=30)
        with open(os.path.join(ev, ".copilot", "hooks", "hata-hafizasi.json"), encoding="utf-8") as f:
            v = json.load(f)
        self.assertEqual(v["version"], 1)
        self.assertEqual(len(v["hooks"]["postToolUseFailure"]), 1)
        self.assertIn("--copilot", v["hooks"]["postToolUseFailure"][0]["bash"])


class AramaJsonTest(Taban):
    def test_ara_json_gecerli_ve_alanlari_tam(self):
        rc, out = self.kos("cozum.py", "ara", "--json", "Error: build failed\nschema is version 3, expected 4 after upgrade")
        self.assertEqual(rc, 0, out)
        veri = json.loads(out)
        self.assertIsInstance(veri, list)
        self.assertTrue(veri)
        ilk = veri[0]
        self.assertEqual(ilk["id"], "C001")
        for alan in ("id", "puan", "kapsam", "cozum", "basarisiz"):
            self.assertIn(alan, ilk)
        self.assertEqual(ilk["kapsam"], "genel")
        self.assertIsInstance(ilk["puan"], (int, float))
        self.assertIsInstance(ilk["basarisiz"], list)
        self.assertIn("migrate", ilk["cozum"])

    def test_ara_json_eslesme_yoksa_bos_liste(self):
        rc, out = self.kos("cozum.py", "ara", "--json", "zzzz qqqq wwww")
        self.assertEqual(rc, 0, out)
        self.assertEqual(json.loads(out), [])

    def test_ara_json_basarisiz_notlari_ve_proje_kapsami(self):
        yaz_kayitlar(os.path.join(self.tmp, "proje", ".hata-hafizasi", "kayitlar.jsonl"), [
            {"id": "P001", "belirti": "kuantum derleme hatasi omega", "imza": "kuantum derleme hatasi", "cozum": "düzelt",
             "basarisiz": [{"tarih": "2026-12-01", "not": "eski deneme tutmadı"}]}])
        r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(COZUM, "cozum.py"), "ara", "--json",
                            "kuantum derleme hatasi omega"], capture_output=True, text=True, encoding="utf-8",
                           env=self.env, cwd=os.path.join(self.tmp, "proje"), timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        veri = json.loads(r.stdout)
        self.assertEqual(veri[0]["id"], "P001")
        self.assertEqual(veri[0]["kapsam"], "proje")
        self.assertEqual(veri[0]["basarisiz"], ["eski deneme tutmadı"])


class IstatistikTest(Taban):
    def test_istatistik_json_ve_metin(self):
        yaz_kayitlar(os.path.join(self.veri, "kayitlar.jsonl"), [
            {"id": "C001", "tarih": "2024-01-01", "alan": "wp", "belirti": "bir", "cozum": "x",
             "isabet": 5, "tutmadi": 0, "basarisiz": []},
            {"id": "C002", "tarih": dt.date.today().isoformat(), "alan": "wp", "belirti": "iki", "cozum": "x",
             "isabet": 0, "tutmadi": 3, "basarisiz": []},
            {"id": "C003", "tarih": dt.date.today().isoformat(), "alan": "db", "belirti": "üç", "cozum": "x",
             "isabet": 3, "tutmadi": 0, "basarisiz": []},
            {"id": "C004", "tarih": dt.date.today().isoformat(), "alan": "db", "belirti": "dört", "cozum": "x",
             "isabet": 2, "tutmadi": 0, "basarisiz": []}])
        rc, out = self.kos("cozum.py", "istatistik", "--json")
        self.assertEqual(rc, 0, out)
        st = json.loads(out)
        self.assertEqual(st["toplam"], 4)
        self.assertEqual(st["alan"], {"db": 2, "wp": 2})
        self.assertEqual(st["kapsam"], {"genel": 4, "proje": 0})
        self.assertEqual([x["id"] for x in st["en_sik"]], ["C001", "C003", "C004"])
        self.assertIn("C001", st["bayat_180"])
        self.assertNotIn("C002", st["bayat_180"])
        self.assertEqual(st["dusuk_wilson"], ["C002"])
        rc, metin = self.kos("cozum.py", "istatistik")
        self.assertEqual(rc, 0, metin)
        self.assertIn("toplam: 4 kayıt", metin)
        self.assertIn("C002", metin)
        self.assertNotIn('"toplam"', metin)

    def test_istatistik_proje_dagilimi(self):
        yaz_kayitlar(os.path.join(self.tmp, "proje", ".hata-hafizasi", "kayitlar.jsonl"), [
            {"id": "P001", "tarih": dt.date.today().isoformat(), "alan": "wp", "belirti": "p", "cozum": "x",
             "isabet": 1, "basarisiz": []}])
        r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(COZUM, "cozum.py"), "istatistik", "--json"],
                           capture_output=True, text=True, encoding="utf-8", env=self.env,
                           cwd=os.path.join(self.tmp, "proje"), timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        st = json.loads(r.stdout)
        self.assertEqual(st["toplam"], 3)
        self.assertEqual(st["kapsam"], {"genel": 2, "proje": 1})


if __name__ == "__main__":
    unittest.main()
