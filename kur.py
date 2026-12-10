#!/usr/bin/env python3
"""kur.py - hata hafızası kancasını ilgili aracın ayar dosyasına ekler. Yalnız standart kütüphane.

  python kur.py --hedef claude|codex|gemini|copilot  kuru çalışma: dosyayı ve eklenecek bloğu gösterir
  python kur.py --hedef claude --yaz                 ayar dosyasını birleştirir (yedek: <dosya>.bak-hata-hafizasi)
  python kur.py --hedef opencode|antigravity|cursor|agents   kanca yazılmaz; MCP sunucusu (cozum/mcp.py) ayarı varsa
                                                     ekrana basılır, `cozum.py sar` + AGENTS.md yolu anlatılır

Kanca desteği resmî belgelerden doğrulandı (adaptors/README.md). Doğrulanamayan araçlara kanca YAZILMAZ.
İkinci kez çalıştırmak zararsızdır (komutta kanca.py varsa atlanır). Bozuk JSON'a dokunulmaz.
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parent
KANCA = (KOK / "cozum" / "kanca.py").as_posix()
SAR = (KOK / "cozum" / "cozum.py").as_posix()
MCP = (KOK / "cozum" / "mcp.py").as_posix()


def komut():
    return f'"{Path(sys.executable).as_posix()}" -X utf8 "{KANCA}"'


def ayar_yolu(hedef):
    ev = Path.home()
    if hedef == "claude":
        return ev / ".claude" / "settings.json"
    if hedef == "gemini":
        return ev / ".gemini" / "settings.json"
    if hedef == "codex":
        return Path(os.environ.get("CODEX_HOME") or ev / ".codex") / "hooks.json"
    if hedef == "copilot":
        return Path(os.environ.get("COPILOT_HOME") or ev / ".copilot") / "hooks" / "hata-hafizasi.json"
    return None


def mcp_notu(hedef):
    """Kanca yazılmayan araçlar için MCP ayarı (resmî belgeye göre; denenmedi). Yazılmaz, yalnız basılır."""
    py = Path(sys.executable).as_posix()
    if hedef == "opencode":
        dosya = "opencode.json (proje) ya da ~/.config/opencode/opencode.json"
        blok = {"mcp": {"servers": {"hata-hafizasi": {"type": "local", "command": [py, "-X", "utf8", MCP]}}}}
    elif hedef == "antigravity":
        dosya = "~/.gemini/config/mcp_config.json (genel) ya da .agents/mcp_config.json (çalışma alanı)"
        blok = {"mcpServers": {"hata-hafizasi": {"command": py, "args": ["-X", "utf8", MCP]}}}
    else:
        return None
    return dosya, blok


def girdiler(hedef):
    """{olay: matcher grubu}. Biçimler resmî belgelerden: Claude Code hooks, Codex hooks.json, Gemini settings.json."""
    c = komut()
    if hedef == "claude":
        g = {"matcher": "Bash|PowerShell|mcp__.*|WebFetch", "hooks": [{"type": "command", "command": c, "timeout": 10}]}
        return {"PostToolUseFailure": g, "PostToolUse": g}
    if hedef == "codex":
        return {"PostToolUse": {"hooks": [{"type": "command", "command": c, "timeout": 3}]}}
    if hedef == "copilot":
        k = f'"{Path(sys.executable).as_posix()}" -X utf8 "{KANCA}" --copilot'
        return {"postToolUseFailure": {"type": "command", "bash": k, "powershell": "& " + k, "timeoutSec": 10}}
    if hedef == "gemini":
        return {"AfterTool": {"matcher": "*", "hooks": [{"name": "hata-hafizasi", "type": "command", "command": c, "timeout": 10000}]}}
    raise ValueError(hedef)


def birlestir(veri, hedef):
    """Eklenen olay adlarını döndürür; veri yerinde değişir."""
    kok = veri.setdefault("hooks", {})
    if hedef == "copilot":
        veri.setdefault("version", 1)
    eklenen = []
    for olay, grup in girdiler(hedef).items():
        liste = kok.setdefault(olay, [])
        komutlar = [str(g.get(a, "")) for g in liste for a in ("bash", "powershell", "command")]
        komutlar += [h.get("command", "") for g in liste for h in g.get("hooks", [])]
        var = any("kanca.py" in c for c in komutlar)
        if not var:
            liste.append(grup)
            eklenen.append(olay)
    return eklenen


def yaz_atomik(yol, veri):
    yol.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=yol.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(veri, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, yol)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hedef", required=True, choices=["claude", "codex", "gemini", "copilot", "opencode", "antigravity", "cursor", "agents"])
    ap.add_argument("--yaz", action="store_true", help="ayar dosyasını gerçekten değiştir")
    a = ap.parse_args(argv)
    yol = ayar_yolu(a.hedef)
    if yol is None:
        print(f"{a.hedef}: kanca yazılmadı (kanca yok ya da resmî belgeden doğrulanamadı). Yedek yol:")
        n = mcp_notu(a.hedef)
        if n:
            print(f"  MCP sunucusu (belgelere göre, denenmedi): {n[0]} dosyasına ekle:")
            print(json.dumps(n[1], indent=2, ensure_ascii=False))
        print(f'  python -X utf8 "{SAR}" sar -- <komut ...>   # hata çıkarsa hafızada arar, çıkış kodunu korur')
        print("  ve AGENTS.md içindeki 'Hata çıkınca' bölümünü projene kopyala.")
        return 0
    veri = {}
    if yol.exists():
        try:
            veri = json.loads(yol.read_text(encoding="utf-8-sig"))
        except ValueError as e:
            print(f"hata: {yol} geçerli JSON değil, dokunulmadı ({e})", file=sys.stderr)
            return 2
        if not isinstance(veri, dict):
            print(f"hata: {yol} bir JSON nesnesi değil, dokunulmadı", file=sys.stderr)
            return 2
    eklenen = birlestir(veri, a.hedef)
    if not eklenen:
        print(f"{a.hedef}: zaten kurulu ({yol})")
        return 0
    if not a.yaz:
        print(f"{a.hedef}: {yol} dosyasına şu olaylar eklenecek: {', '.join(eklenen)} (kuru çalışma; --yaz ile uygulanır)")
        print(json.dumps({"hooks": {o: [girdiler(a.hedef)[o]] for o in eklenen}}, indent=2, ensure_ascii=False))
        if a.hedef == "copilot":
            print("(belgelere göre, denenmedi: postToolUseFailure kancası 2 ile çıkıp stdout'a yazarsa metin hata mesajına eklenir)")
        return 0
    if yol.exists():
        shutil.copy2(yol, yol.with_name(yol.name + ".bak-hata-hafizasi"))
    yaz_atomik(yol, veri)
    print(f"{a.hedef}: kuruldu ({yol}). Aracı yeniden başlat ve kancanın yüklendiğini aracın kendi kanca listesinde doğrula;")
    print("  bazı araçlar proje/kullanıcı kancasını ayrıca güven onayına bağlayabilir (resmî belgeye bak: adaptors/README.md).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
