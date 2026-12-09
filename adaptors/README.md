# Araç adaptörleri

Çekirdek `cozum/cozum.py`'dir (araçtan bağımsız). `cozum/kanca.py` kanca JSON'unu okuyup bağlam basan ince katmandır. Doğrulama tarihi: 2026-12-09, resmî belgeler.

| Araç | Durum | Olay / dosya | Çıktı biçimi | Kaynak |
|---|---|---|---|---|
| Claude Code | kanca | `PostToolUseFailure`, `PostToolUse` — `~/.claude/settings.json` | `hookSpecificOutput.additionalContext` | Claude Code hooks belgesi |
| Codex CLI | kanca | `PostToolUse` — `$CODEX_HOME/hooks.json` (varsayılan `~/.codex/hooks.json`) ya da `[hooks]` (config.toml); ayrı hata olayı yok | `hookSpecificOutput.additionalContext` (PostToolUse) | developers.openai.com/codex/hooks |
| Gemini CLI | kanca | `AfterTool` — `~/.gemini/settings.json`; girdide `tool_response.error` | `hookSpecificOutput.additionalContext` | geminicli.com/docs/hooks |
| Cursor | kanca olayı var (`postToolUseFailure`, `.cursor/hooks.json`, `version: 1`) ama çıktı yük biçimi doğrulanamadı → yazılmadı | — | — | cursor.com/docs/agent/hooks |
| Copilot CLI | kanca var (`postToolUse`, `errorOccurred`; `.github/hooks/*.json`, `~/.copilot/hooks/*.json`) ama girdi/çıktı biçimi doğrulanamadı → yazılmadı | — | — | docs.github.com Copilot hooks |
| OpenCode | eklenti sistemi var (`.opencode/plugins/`, `opencode.json` `plugins`), olay API'si bu belgeden doğrulanamadı → yazılmadı | — | — | opencode.ai/docs/plugins |
| Antigravity, diğer | kanca yazılmadı | — | — | — |

Doğrulanamayan araçlar için tek yol: `cozum.py sar -- <komut ...>` ve `AGENTS.md`. Yeni adaptör eklerken önce resmî belgeden olay adı, girdi alanları ve çıktı biçimini doğrula, `kur.py` + `tests/test_kur.py`'ye ekle.
