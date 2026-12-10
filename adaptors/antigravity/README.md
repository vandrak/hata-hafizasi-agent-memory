# antigravity

Durum: **kanca yazılmadı**; yerel MCP sunucusu ve `AGENTS.md` yolu önerilir (belgelere göre, denenmedi).

Neden kanca yok: `PostToolUse` kancası araç hatasını `error` alanında verir ama çıktısı yalnız `{}` kabul eder; bağlam ekleme `PreInvocation`/`PostInvocation` içindeki `injectSteps` ile mümkün, ancak bu iki kancayı birleştirmek belgede örneklenmemiş (antigravity.google/docs/hooks, 10.12.2026).

Yol: `~/.gemini/config/mcp_config.json` (genel) ya da `.agents/mcp_config.json` (çalışma alanı) içine MCP sunucusunu ekle (antigravity.google/docs/mcp). `AGENTS.md` çalışma alanı kuralı olarak okunur (antigravity.google/docs/rules).

Örnek: [`ornek-mcp_config.json`](ornek-mcp_config.json). `python kur.py --hedef antigravity` bloğu gerçek yolla basar.
