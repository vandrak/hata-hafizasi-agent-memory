"""cozum/ kabul testleri: kanca sessizligi, eslesme, oturum tekrari, imza komutu, md aktarimi. Yollar env ile."""
import json, os, shutil, subprocess, sys, tempfile, unittest

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COZUM = os.path.join(KOK, "cozum")


class Taban(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.veri = os.path.join(self.tmp, "veri")
        os.makedirs(self.veri)
        shutil.copy(os.path.join(COZUM, "ornek-kayitlar.jsonl"), os.path.join(self.veri, "kayitlar.jsonl"))
        self.env = dict(os.environ, COZUM_AGI_DIR=self.veri, PYTHONUTF8="1")

    def kos(self, betik, *args, girdi=None):
        r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(COZUM, betik), *args], input=girdi,
                           capture_output=True, text=True, encoding="utf-8", env=self.env, timeout=30)
        return r.returncode, r.stdout.strip()


class KancaTest(Taban):
    def hook(self, d):
        rc, out = self.kos("kanca.py", girdi=json.dumps(d, ensure_ascii=False))
        self.assertEqual(rc, 0)
        return out

    def test_kayit_dosyasi_okuma_sessiz(self):
        with open(os.path.join(self.veri, "kayitlar.jsonl"), encoding="utf-8") as f:
            kayit = f.read()
        self.assertEqual(self.hook({"session_id": "a", "tool_input": {"command": "cat kayitlar.jsonl"},
                                    "tool_response": "Exit code 1\n" + kayit}), "")
        self.assertEqual(self.hook({"session_id": "a", "tool_input": {"command": "type x"},
                                    "tool_response": "Exit code 1\n" + kayit}), "")

    def test_hatasiz_metin_sessiz(self):
        md = "Cache stale notes: schema is version 3, expected 4 appears in this doc. error permission 404 stale"
        self.assertEqual(self.hook({"session_id": "b", "tool_input": {"command": "cat notes.md"},
                                    "tool_response": {"stdout": md, "stderr": ""}}), "")
        self.assertEqual(self.hook({"session_id": "b", "tool_input": {"command": "x"},
                                    "tool_response": {"is_error": True, "stderr": "stale error permission denied"}}), "")

    def test_eslesme_ve_oturum_tekrari(self):
        d = {"session_id": "s1", "tool_input": {"command": "build"},
             "tool_response": {"is_error": True, "content": [{"type": "text", "text": "Error: build failed\nschema is version 3, expected 4 after upgrade"}]}}
        self.assertIn("[C001]", json.loads(self.hook(d))["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(self.hook(d), "")
        d["session_id"] = "s2"
        self.assertIn("[C001]", json.loads(self.hook(d))["hookSpecificOutput"]["additionalContext"])

    def test_ikinci_kayit(self):
        d = {"session_id": "s3", "tool_input": {"command": "t"}, "tool_response": "Exit code 1\nsubagent stalled: no progress for 600s"}
        self.assertIn("[C002]", json.loads(self.hook(d))["hookSpecificOutput"]["additionalContext"])

    def test_post_tool_use_failure(self):
        d = {"hook_event_name": "PostToolUseFailure", "session_id": "s4", "tool_name": "Bash",
             "tool_input": {"command": "t"}, "error": "Exit code 1\nschema is version 3, expected 4"}
        cikti = json.loads(self.hook(d))["hookSpecificOutput"]
        self.assertEqual(cikti["hookEventName"], "PostToolUseFailure")
        self.assertIn("[C001]", cikti["additionalContext"])
        self.assertEqual(self.hook(dict(d, session_id="s5", is_interrupt=True)), "")


class CozumTest(Taban):
    def test_imza_komutu_eskiyi_saklar(self):
        rc, _ = self.kos("cozum.py", "imza", "C001", "yeni imza metni|baska parca burada")
        self.assertEqual(rc, 0)
        with open(os.path.join(self.veri, "kayitlar.jsonl"), encoding="utf-8") as f:
            k = json.loads(f.readline())
        self.assertEqual(k["imza"], "yeni imza metni|baska parca burada")
        self.assertIn("schema is version 3|expected 4 after upgrade", k["eski_imza"])

    def test_kisa_imza_reddedilir(self):
        rc, out = self.kos("cozum.py", "imza", "C001", "cb=")
        self.assertEqual(rc, 2)
        rc, out = self.kos("cozum.py", "ekle", "--belirti", "x y z", "--cozum", "c", "--imza", "ab|bayat")
        self.assertEqual(rc, 2)
        self.assertIn("reddedildi", out)

    def test_kelime_siniri(self):
        # "expected 4 after upgrade" 24 karakter; arada baska harfler varsa eslesmemeli
        rc, out = self.kos("cozum.py", "ara", "xschema is version 3y")
        self.assertNotIn("eşleşme 1.00", out)

    def test_md_aktar(self):
        md = os.path.join(self.tmp, "d.md")
        with open(md, "w", encoding="utf-8") as f:
            f.write("# Defter\n\n## Port meşgul\n- Belirti: EADDRINUSE on port 3000\n- Kök Neden: eski süreç\n- Çözüm: süreci kapat\n  sonra yeniden başlat\n")
        rc, out = self.kos("md_aktar.py", md)
        self.assertEqual(rc, 0)
        k = json.loads(out.splitlines()[0])
        self.assertEqual((k["id"], k["belirti"], k["kok"]), ("C003", "EADDRINUSE on port 3000", "eski süreç"))
        self.assertEqual(k["cozum"], "süreci kapat sonra yeniden başlat")
        rc, _ = self.kos("md_aktar.py", md, "--yaz")
        with open(os.path.join(self.veri, "kayitlar.jsonl"), encoding="utf-8") as f:
            self.assertEqual(len(f.read().splitlines()), 3)



class DosyaSecenegiTest(Taban):
    def test_liste_etiket_ve_onek(self):
        f = os.path.join(self.tmp, "hata.jsonl")
        with open(f, "w", encoding="utf-8") as h:
            h.write(json.dumps({"id": "SPA001", "belirti": "wp-json 401 rest_cannot_create", "imza": "rest_cannot_create sorunu",
                                "cozum": "use app password", "etiket": ["kaynak:CLAUDE.md", "tohum"], "basarisiz": []}) + "\n")
        rc, out = self.kos("cozum.py", "ara", "--dosya", f, "Error: rest_cannot_create sorunu")
        self.assertIn("[SPA001]", out)
        rc, out = self.kos("cozum.py", "--dosya", f, "ekle", "--belirti", "yeni sorun", "--cozum", "c", "--etiket", "a,b")
        self.assertIn("eklendi SPA002", out)
        rc, out = self.kos("cozum.py", "ara", "--dosya", f, "kaynak tohum")
        self.assertIn("SPA001", out)
        # varsayılan dosya etkilenmedi
        with open(os.path.join(self.veri, "kayitlar.jsonl"), encoding="utf-8") as h:
            self.assertEqual(len(h.read().splitlines()), 2)

    def test_bos_dosyada_onek_c(self):
        f = os.path.join(self.tmp, "alt", "yeni.jsonl")
        rc, out = self.kos("cozum.py", "ekle", "--dosya", f, "--belirti", "b b b", "--cozum", "c")
        self.assertIn("eklendi C001", out)


if __name__ == "__main__":
    unittest.main()
