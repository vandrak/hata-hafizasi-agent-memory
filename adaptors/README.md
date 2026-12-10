# Araç adaptörleri

Çekirdek `cozum/cozum.py`'dir (araçtan bağımsız). `cozum/kanca.py` kanca JSON'unu okuyup bağlam basan ince katman, `cozum/mcp.py` ise aynı hafızayı MCP aracı olarak sunar. Doğrulama tarihi: 2026-12-10, resmî belgeler. "Denenmedi" yazanlar belgeden yazıldı, gerçek araçta çalıştırılmadı.

| Araç | Durum | Olay / dosya | Çıktı biçimi | Kaynak |
|---|---|---|---|---|
| Claude Code | kanca | `PostToolUseFailure`, `PostToolUse` — `~/.claude/settings.json` | `hookSpecificOutput.additionalContext` | Claude Code hooks belgesi |
| Codex CLI | kanca | `PostToolUse` — `$CODEX_HOME/hooks.json` (varsayılan `~/.codex/hooks.json`); ayrı hata olayı yok | `hookSpecificOutput.additionalContext` | developers.openai.com/codex/hooks |
| Gemini CLI | kanca | `AfterTool` — `~/.gemini/settings.json`; girdide `tool_response.error` | `hookSpecificOutput.additionalContext` | geminicli.com/docs/hooks |
| Copilot CLI | kanca (belgelere göre, denenmedi) | `postToolUseFailure` — `~/.copilot/hooks/*.json` | stdout düz metin + çıkış kodu 2 | docs.github.com/en/copilot/reference/hooks-reference |
| OpenCode | MCP + `AGENTS.md` (belgelere göre, denenmedi) | `opencode.json` `mcp.servers` | MCP aracı | opencode.ai/docs/mcp-servers |
| Antigravity | MCP + `AGENTS.md` (belgelere göre, denenmedi) | `mcp_config.json` | MCP aracı | antigravity.google/docs/mcp |
| Cursor | yazılmadı: resmî belge okunamadı | — | — | — |

Doğrulanamayan ya da kancası olmayan araçlarda yol: `cozum.py sar -- <komut ...>`, `AGENTS.md` ve (varsa) MCP sunucusu. Yeni adaptör eklerken önce resmî belgeden olay adı, girdi alanları ve çıktı biçimini doğrula, `kur.py` + `tests/test_kur.py`'ye ekle.

`ogrenen.js` yalnız Claude Code oturum günlüklerini okur: Codex CLI ve Gemini CLI günlük dosyalarının yeri ya da şeması resmî belgede garanti edilmiyor (yalnız kanca girdisindeki `transcript_path` belgeli), bu yüzden desteklenmiyor.
