"""ESKİ hata-hatirlat.js kancasını Claude Code settings.json'a ekler. Yedek alır; ikinci kez çalıştırmak zararsızdır.

Yeni kurulumda `kur.py --hedef claude` (cozum/kanca.py) kullan. Bozuk ya da yok JSON'a dokunmaz/çökmez.
"""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ayar = Path.home() / ".claude" / "settings.json"
betik = (Path.home() / ".claude" / "hooks" / "hata-hatirlat.js").as_posix()
node = shutil.which("node")
if not node:
    sys.exit("node bulunamadı; PATH'e ekle")
komut = f'"{Path(node).as_posix()}" "{betik}"'

veri = {}
if ayar.exists():
    try:
        veri = json.loads(ayar.read_text(encoding="utf-8-sig"))
    except ValueError as e:
        sys.exit(f"{ayar} geçerli JSON değil, dokunulmadı: {e}")
    if not isinstance(veri, dict):
        sys.exit(f"{ayar} bir JSON nesnesi değil, dokunulmadı")
liste = veri.setdefault("hooks", {}).setdefault("PostToolUseFailure", [])
if any("hata-hatirlat" in h.get("command", "") for g in liste for h in g.get("hooks", [])):
    print("zaten kurulu")
else:
    if ayar.exists():
        shutil.copy2(ayar, ayar.with_name("settings.json.bak-hata-hatirlat"))
    liste.append({"matcher": "Bash|PowerShell", "hooks": [{"type": "command", "command": komut, "timeout": 10}]})
    ayar.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=ayar.parent, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(veri, indent=2, ensure_ascii=False) + "\n")
    os.replace(tmp, ayar)
    print("kuruldu; yeni oturumda etkin")
