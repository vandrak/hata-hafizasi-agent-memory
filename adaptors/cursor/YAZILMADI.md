# cursor: kanca yazılmadı

Neden: 10.12.2026'da cursor.com/docs adreslerinin hepsi başka bir sitenin belgesine yönleniyordu; Cursor kanca (`.cursor/hooks.json`), kural ve MCP biçimi resmî kaynaktan okunamadı. Doğrulanmayan biçim yazılmaz.

Yedek yol: `python -X utf8 cozum/cozum.py sar -- <komut ...>`, depo kökündeki `AGENTS.md` ve (Cursor MCP biçimini kendi belgenizden doğrulayıp) `cozum/mcp.py` sunucusu.
