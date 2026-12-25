"""kur.py ve çok-araç kancası: Gemini/Codex yük biçimleri, ayar birleştirme, bozuk JSON, desteksiz araç."""
import json, os, subprocess, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_cozum import Taban, KOK


class KurTest(Taban):
    def setUp(self):
        super().setUp()
        self.ev = os.path.join(self.tmp, "ev")
        os.makedirs(self.ev)
        self.env.update(USERPROFILE=self.ev, HOME=self.ev)
        self.env.pop("CODEX_HOME", None)

    def kur(self, *args):
        r = subprocess.run([sys.executable, "-X", "utf8", os.path.join(KOK, "kur.py"), *args], capture_output=True,
                           text=True, encoding="utf-8", env=self.env, timeout=30)
        return r.returncode, r.stdout + r.stderr

    def dosya(self, *p):
        return os.path.join(self.ev, *p)

    def test_kuru_calisma_yazmaz_yaz_birlestirir_ikinci_kez_atlar(self):
        yol = self.dosya(".gemini", "settings.json")
        rc, out = self.kur("--hedef", "gemini")
        self.assertEqual(rc, 0, out)
        self.assertIn("kuru çalışma", out)
        self.assertFalse(os.path.exists(yol))
        os.makedirs(os.path.dirname(yol))
        with open(yol, "w", encoding="utf-8") as f:
            json.dump({"theme": "x", "hooks": {"AfterTool": [{"matcher": "a", "hooks": []}]}}, f)
        self.kur("--hedef", "gemini", "--yaz")
        with open(yol, encoding="utf-8") as f:
            v = json.load(f)
        self.assertEqual(v["theme"], "x")
        self.assertEqual(len(v["hooks"]["AfterTool"]), 2)
        self.assertIn("kanca.py", v["hooks"]["AfterTool"][1]["hooks"][0]["command"])
        self.assertTrue(os.path.exists(yol + ".bak-hata-hafizasi"))
        rc, out = self.kur("--hedef", "gemini", "--yaz")
        self.assertIn("zaten kurulu", out)

    def test_claude_ve_codex_olaylari(self):
        self.kur("--hedef", "claude", "--yaz")
        self.kur("--hedef", "codex", "--yaz")
        with open(self.dosya(".claude", "settings.json"), encoding="utf-8") as f:
            self.assertEqual(sorted(json.load(f)["hooks"]), ["PostToolUse", "PostToolUseFailure"])
        with open(self.dosya(".codex", "hooks.json"), encoding="utf-8") as f:
            self.assertEqual(list(json.load(f)["hooks"]), ["PostToolUse"])

    def test_copilot_ev_yolu_kuru_calisma_ve_hook_semasi(self):
        copilot_ev = os.path.join(self.tmp, "copilot-home")
        self.env["COPILOT_HOME"] = copilot_ev
        yol = os.path.join(copilot_ev, "hooks", "hata-hafizasi.json")

        rc, out = self.kur("--hedef", "copilot")
        self.assertEqual(rc, 0, out)
        self.assertIn("kuru çalışma", out)
        self.assertFalse(os.path.exists(yol))

        rc, out = self.kur("--hedef", "copilot", "--yaz")
        self.assertEqual(rc, 0, out)
        with open(yol, encoding="utf-8") as f:
            v = json.load(f)
        self.assertEqual(v["version"], 1)
        hook = v["hooks"]["postToolUseFailure"][0]
        self.assertEqual(hook["timeoutSec"], 10)
        self.assertIn("--copilot", hook["bash"])
        self.assertIn("--copilot", hook["powershell"])

        rc, out = self.kur("--hedef", "copilot", "--yaz")
        self.assertEqual(rc, 0, out)
        self.assertIn("zaten kurulu", out)

    def test_bozuk_json_dokunulmaz_desteksiz_arac_kanca_yazmaz(self):
        yol = self.dosya(".claude", "settings.json")
        os.makedirs(os.path.dirname(yol))
        with open(yol, "w", encoding="utf-8") as f:
            f.write("{bozuk")
        rc, out = self.kur("--hedef", "claude", "--yaz")
        self.assertEqual(rc, 2)
        with open(yol, encoding="utf-8") as f:
            self.assertEqual(f.read(), "{bozuk")
        for hedef in ("opencode", "antigravity", "cursor", "agents"):
            rc, out = self.kur("--hedef", hedef, "--yaz")
            self.assertEqual(rc, 0)
            self.assertIn("sar", out)
        self.assertEqual(os.listdir(self.ev), [".claude"])

    def test_gemini_aftertool_ve_codex_posttooluse_yuku(self):
        gemini = {"session_id": "g1", "hook_event_name": "AfterTool", "tool_name": "run_shell_command", "tool_input": {"command": "build"},
                  "tool_response": {"llmContent": "x", "returnDisplay": "y", "error": {"message": "schema is version 3, expected 4 after upgrade"}}}
        rc, out = self.kos("kanca.py", girdi=json.dumps(gemini))
        self.assertEqual(rc, 0)
        o = json.loads(out)["hookSpecificOutput"]
        self.assertEqual(o["hookEventName"], "AfterTool")
        self.assertIn("[C001]", o["additionalContext"])
        codex = {"session_id": "c1", "hook_event_name": "PostToolUse", "tool_name": "Bash", "tool_input": {"command": "t"},
                 "tool_response": "Exit code 1\nsubagent stalled: no progress for 600s"}
        rc, out = self.kos("kanca.py", girdi=json.dumps(codex))
        self.assertIn("[C002]", json.loads(out)["hookSpecificOutput"]["additionalContext"])
        basarili = dict(gemini, tool_response={"llmContent": "tamam", "returnDisplay": "ok"}, session_id="g2")
        self.assertEqual(self.kos("kanca.py", girdi=json.dumps(basarili))[1], "")


if __name__ == "__main__":
    unittest.main()
