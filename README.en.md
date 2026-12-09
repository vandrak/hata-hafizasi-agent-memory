# hata-hafizasi-agent-memory: a local error memory for coding agents

[Türkçe](README.md) · English

**hata-hafizasi-agent-memory** is a local, offline error memory for AI coding agents such as Claude Code, Codex CLI and Gemini CLI. It stores each fix as an error, root cause and solution record, and looks the record up the next time the same error appears, so the agent does not rediscover the same fix in every session. It is a single Python command line tool that uses only the standard library, makes no model calls and sends no data anywhere. (Turkish: *hata hafızası* means "error memory".)

It is for developers who run coding agents day to day and keep hitting the same errors: a flaky build step, a misconfigured proxy, a tool that needs a one-time migration. The core is `cozum/cozum.py` (Turkish "çözüm" = solution); hooks and `AGENTS.md` are thin layers on top.

## Which agents does it support?

| Agent | Automatic hook | Install | Fallback |
|---|---|---|---|
| Claude Code | `PostToolUseFailure` + `PostToolUse` | `python kur.py --hedef claude --yaz` | `sar` |
| Codex CLI | `PostToolUse` (`hooks.json`; no separate failure event, so the error text is extracted from the response) | `python kur.py --hedef codex --yaz` | `sar` |
| Gemini CLI | `AfterTool` (`settings.json`, `tool_response.error`) | `python kur.py --hedef gemini --yaz` | `sar` |
| OpenCode, Cursor, Copilot CLI, Antigravity | not written: the hook payload format could not be verified from official docs | none | `sar` + `AGENTS.md` |

The `sar` wrapper works in every agent that can run a shell command, and `AGENTS.md` gives any agent the lookup loop. Per-agent notes and sources are in [`adaptors/README.md`](adaptors/README.md).

## How do I install it?

Requires Python 3. Tested with Python 3.14 and Node.js 24. The clone folder is named after the repository:

```bash
git clone https://github.com/vandrak/hata-hafizasi-agent-memory
cd hata-hafizasi-agent-memory

# optional: choose where records live (default: ~/.cozum-agi)
export COZUM_AGI_DIR="$HOME/.cozum-agi"
mkdir -p "$COZUM_AGI_DIR"
cp cozum/ornek-kayitlar.jsonl "$COZUM_AGI_DIR/kayitlar.jsonl"   # two made-up sample records

# install the hook (dry run by default; --yaz applies it)
python kur.py --hedef claude
python kur.py --hedef claude --yaz
```

`kur.py` merges the hook into the agent's settings file, writes a `.bak-hata-hafizasi` backup first, skips files that are not valid JSON, and is safe to run twice. Restart the agent afterwards and check that the hook shows up in its own hook list. Some agents ask you to trust a user hook first.

Without a hook, tell the agent to follow [`AGENTS.md`](AGENTS.md) and run commands through `sar`.

## How do I use it?

```bash
COZUM="python -X utf8 cozum/cozum.py"

# 1. an error appears: search first
$COZUM ara "npm ERR network ETIMEDOUT registry.npmjs.org"

# 2. no record, you solve it: save it
$COZUM ekle --belirti "npm install ETIMEDOUT registry" \
  --imza "ETIMEDOUT registry.npmjs.org|npm ERR network" \
  --kok "corporate proxy" --cozum "fix the npm proxy setting" --alan npm

# 3. a recorded fix did not work: note it so nobody retries it
$COZUM basarisiz C003 "npm cache clean was tried, did not help"

# 4. wrap any command: on a non-zero exit it searches memory and prints the match to stderr
$COZUM sar -- npm install
```

A match prints like this, and failed attempts stay visible:

```text
[C003] (npm, eşleşme 1.00) npm install ETIMEDOUT registry
  kök: corporate proxy
  ÇÖZÜM: fix the npm proxy setting
  TUTMADI (tekrar deneme): npm cache clean was tried, did not help
```

Other commands: `alternatif <id> "..."` (new fix becomes the primary one, the old one becomes a failed note), `kullanildi <id> [ok|tutmadi]` (hit counter), `imza <id> "a b|c d"` (tighten a signature, the old one is kept in `eski_imza`), `listele [alan]`, `obsidian-aktar` and `obsidian-oku`. Output labels and field names are in Turkish.

## How does it work?

- **Records** are lines in `kayitlar.jsonl`: symptom, signature, root cause, fix, verification, failed attempts, hit count. Writes are atomic and serialized with a lock file; bad lines are skipped.
- **Matching** tries the signature first, then falls back to word similarity. Each `|`-separated signature part matches on word boundaries and must be at least 8 characters or 2 words; shorter parts only add to the similarity score, so generic words do not cause false positives.
- **The hook** (`cozum/kanca.py`) reads the tool response and searches only when it carries a real error: `is_error`, `Exit code N`, a Python traceback, a line starting with `Error:`, or an HTTP 4xx/5xx. It stays silent for clean output, for commands that touch the memory's own files, and for a record already shown in the same session.
- **Secrets**: text that looks like a key, token or password is redacted before it is stored. You still decide what goes into a record.
- **Obsidian**: `obsidian-aktar --kasa <vault>` writes one note per record with YAML properties, wikilinks and index notes; `obsidian-oku` (dry run unless `--yaz`) reads your edits back. Text after `## Notlar` is yours and is preserved.
- **`ogrenen.js`** (optional, Node.js) reads Claude Code session logs under `~/.claude` and `kayit-adayi [days]` suggests `ekle` commands for errors that keep repeating; it writes nothing. It uses `node:sqlite`, so it needs a recent Node.js.
- **Legacy**: `hata-hatirlat.js` and `hata-hatirlat-kur.py` are the old Markdown-ledger hook; `cozum/md_aktar.py` converts an old Markdown ledger to JSONL.

## What are the limits?

- Records are local to one machine and one `COZUM_AGI_DIR`. Nothing syncs them. If a vault is shared through cloud sync or git, the notes are shared too; scan for secrets first.
- Matching is signature and word similarity, not semantic search. A poorly chosen signature gives misses or false hits; fix it with `imza`.
- Automatic hooks exist only for Claude Code, Codex CLI and Gemini CLI. For the others you rely on `sar` and `AGENTS.md`.
- `sar` captures the command's output, so do not use it for interactive commands.
- `ogrenen.js` understands Claude Code logs only.

## FAQ

**Does it send my errors to a server or a model?** No. It makes no network or model calls. Records stay in a local JSONL file.

**How do I stop an agent from retrying a fix that failed?** Record it with `basarisiz <id> "what was tried and why it failed"`. Search results show it as `TUTMADI`, and `AGENTS.md` tells the agent not to retry those.

**Can I use it with an agent that has no hook support?** Yes. Copy the "Hata çıkınca" section of `AGENTS.md` into the project's agent instructions and run commands through `sar`.

**Where are records stored, and can I keep them in a repository?** In `$COZUM_AGI_DIR/kayitlar.jsonl`, default `~/.cozum-agi`. With `--dosya docs/hata-cozumleri.jsonl` any command works on a repository-local file. Review records for secrets and personal paths before committing.

**How do I run the tests?**

```bash
python -X utf8 -m unittest discover -s tests
node --test
```

## License

MIT, see [LICENSE](LICENSE).
