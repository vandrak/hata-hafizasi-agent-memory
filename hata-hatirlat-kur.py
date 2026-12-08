"""hata-hatirlat.js hook'unu settings.json'a ekler. Yedek alır; ikinci kez çalıştırmak zararsız."""
import json
import shutil
from pathlib import Path

ayar = Path.home() / ".claude" / "settings.json"
betik = (Path.home() / ".claude" / "hooks" / "hata-hatirlat.js").as_posix()
komut = f'"C:/Program Files/nodejs/node.exe" "{betik}"'

veri = json.loads(ayar.read_text(encoding="utf-8"))
liste = veri.setdefault("hooks", {}).setdefault("PostToolUseFailure", [])
if any("hata-hatirlat" in h.get("command", "") for g in liste for h in g.get("hooks", [])):
    print("zaten kurulu")
else:
    shutil.copy2(ayar, ayar.with_name("settings.json.bak-hata-hatirlat"))
    liste.append({"matcher": "Bash|PowerShell", "hooks": [{"type": "command", "command": komut, "timeout": 10}]})
    ayar.write_text(json.dumps(veri, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("kuruldu; yeni oturumda etkin")
