<p align="center"><img src="docs/img/logo.svg" width="96" alt="hata-hafizasi-agent-memory logo"></p>

![Python stdlib](https://img.shields.io/badge/python-3.9%2B%20stdlib-3776AB) ![SQLite FTS5](https://img.shields.io/badge/search-SQLite%20FTS5%2FBM25-003B57) [![Release](https://img.shields.io/github/v/release/vandrak/hata-hafizasi-agent-memory)](https://github.com/vandrak/hata-hafizasi-agent-memory/releases) ![License](https://img.shields.io/badge/license-MIT-green)

# hata-hafizasi-agent-memory

[Türkçe](README.md) · English

A local error memory for coding agents. It stores every error you solve as symptom, root cause and fix, and puts the record in front of the agent when the same error comes back. The agent stops hunting for the same fix in every session, and stops retrying what already failed.

It is a single Python command-line tool that uses only the standard library, makes no model calls and no network requests. Records live in a JSONL file on your disk.

![Flow diagram](docs/img/overview.en.svg)

## What it does

- **Same error, different details.** Paths, numbers, timestamps, UUIDs, hex strings and addresses are masked before comparison, so `port 443` and `port 8443`, or `/home/a/app` and `C:\work\app`, count as the same error.
- **Failed fixes are not retried.** A note written with `basarisiz` shows up as a `TUTMADI` (did not work) line in search results.
- **Reliable records rank first.** On equal matches, the order comes from the Wilson lower bound of the worked/failed counts and the record's age (half-life 180 days).
- **Project and global scope.** A project's `.hata-hafizasi/kayitlar.jsonl` is searched together with the global records; on a tie the project record wins.
- **Portable.** `disa-aktar` (export as JSONL or Markdown), `ice-aktar` (import), `yinelenen` (find duplicates), `birlestir` (merge). Export masks secrets and personal paths (home directory, user name).
- **Every agent.** Tools with hooks get automatic lookups on failure. For the rest there is the `sar` wrapper, `AGENTS.md`, or a local MCP server.

![Example output](docs/img/demo.svg)

## Supported agents

| Tool | Route | Setup | Status |
|---|---|---|---|
| Claude Code | hook: `PostToolUseFailure` + `PostToolUse` | `python kur.py --hedef claude --yaz` | in use |
| Codex CLI | hook: `PostToolUse` (no separate failure event) | `python kur.py --hedef codex --yaz` | checked against docs |
| Gemini CLI | hook: `AfterTool` | `python kur.py --hedef gemini --yaz` | checked against docs |
| Copilot CLI | hook: `postToolUseFailure` | `python kur.py --hedef copilot --yaz` | per the docs, not tested |
| OpenCode | MCP server + `AGENTS.md` | `python kur.py --hedef opencode` (prints the config) | per the docs, not tested |
| Antigravity | MCP server + `AGENTS.md` | `python kur.py --hedef antigravity` (prints the config) | per the docs, not tested |
| Cursor | `sar` + `AGENTS.md` | none | no hook written: official docs could not be read |
| Others | `sar` + `AGENTS.md` | none | any agent that can run a shell command |

"Checked against docs" means the event and field names were verified in the official documentation. "Per the docs, not tested" means the integration was written from the docs and never run in the real tool. Per-tool details and source URLs: [`adaptors/README.md`](adaptors/README.md).

## Install

Python 3.9 or newer is targeted; it was tested with Python 3.14 and Node.js 24.

```bash
git clone https://github.com/vandrak/hata-hafizasi-agent-memory
cd hata-hafizasi-agent-memory

# optional: where records live (default ~/.cozum-agi)
export COZUM_AGI_DIR="$HOME/.cozum-agi"
mkdir -p "$COZUM_AGI_DIR"
cp cozum/ornek-kayitlar.jsonl "$COZUM_AGI_DIR/kayitlar.jsonl"   # two made-up sample records

# install the hook: dry run by default, --yaz applies it
python kur.py --hedef claude
python kur.py --hedef claude --yaz
```

`kur.py` merges the hook into the tool's settings file, takes a `.bak-hata-hafizasi` backup first, leaves files that are not valid JSON alone, and is safe to run twice. After installing, restart the tool and look for the hook in its own hook list; some tools ask you to approve user hooks first.

If you will not use a hook, point the agent at [`AGENTS.md`](AGENTS.md) and run commands through `sar`.

## Quick start

```bash
COZUM="python -X utf8 cozum/cozum.py"

$COZUM ara "npm ERR! code ETIMEDOUT registry.npmjs.org port 8443"      # 1. an error appeared: search first
$COZUM ekle --belirti "npm install ETIMEDOUT registry" \
  --kok "corporate proxy" --cozum "fix the npm proxy setting"          # 2. you solved it: record it (signature is derived if omitted)
$COZUM basarisiz C003 "npm cache clean tried, did not work"            # 3. note a fix that failed
$COZUM sar -- npm install                                              # 4. wrap a command: on failure it searches the memory
$COZUM ara --json "EADDRINUSE address already in use"                  # machine-readable JSON output
$COZUM istatistik                                                      # record summary, top hits, stale records
$COZUM istatistik --json                                               # same summary as JSON
```

## SQLite FTS5/BM25 side index

Search uses the derived `.kayitlar.fts.sqlite` index next to the JSONL file (`cozum/indeks.py`, SQLite FTS5 + BM25). `kayitlar.jsonl` stays the single source of truth; when the JSONL changes, the index is rebuilt automatically on the next search. Candidates are merged with exact signature matches; if the SQLite build has no FTS5, the tool falls back to linear scan silently.

```bash
$COZUM ara --json "<error>"
$COZUM istatistik [--json]
```

`ara --json` returns `id`, `puan`, `kapsam`, `cozum` and `basarisiz` per result. `istatistik` reports the total record count, field/scope breakdown, top 5 hits, records stale for 180+ days and low-Wilson records; `--json` returns the same data in machine-readable form.

Measurement (`tests/test_indeks.py`, 1,000 synthetic records, p50 latency):

| Path | p50 latency | Speedup |
|---|---|---|
| JSONL scan (linear) | 127.78 ms | 1.0x |
| SQLite FTS5/BM25 | 4.22 ms | 30.3x |

![FTS5 search comparison: JSONL scan 127.78 ms, SQLite FTS5 4.22 ms, 30.3x, n=1000](docs/img/benchmark-fts5.svg)

The command and option names are Turkish (`ara` search, `ekle` add, `basarisiz` failed, `kullanildi` used, `sar` wrap).

## Command reference

| Command | What it does |
|---|---|
| `ara [--json] "<error>"` | Searches by signature first, then FTS5 BM25 top 15 candidates and masked word similarity; `--json` gives machine-readable output |
| `ekle --belirti --cozum [--imza --kok --alan --etiket --dogrulama]` | Adds a record; secrets are masked, signature is derived from the symptom if missing |
| `imza-oner "<error>"` | Drops the variable parts and suggests signature parts |
| `basarisiz <id> "<note>"` | Records a fix that failed and bumps the failed counter |
| `alternatif <id> "<fix>"` | Makes the new fix primary, keeps the old one as a failed note, resets the counters |
| `kullanildi <id> [ok\|tutmadi]` | Outcome counter; feeds the ranking |
| `imza <id> "<a b\|c d>"` | Replaces the signature; the old one stays in `eski_imza` |
| `listele [alan] [--eski [days]]` | Lists records; `--eski` shows those unused for a long time |
| `yinelenen`, `birlestir <target> <source>` | Finds near-duplicate pairs and merges one into the other |
| `disa-aktar [--bicim jsonl\|md] [--cikti file]` | Exports with secrets and personal paths masked |
| `ice-aktar <file.jsonl>` | Imports; skips duplicates and renumbers clashing ids |
| `istatistik [--json]` | Record counts, field/scope breakdown, top 5 hits, stale and low-Wilson records |
| `sar -- <command>` | Runs the command; on a non-zero exit it searches the memory and keeps the exit code |
| `obsidian-aktar`, `obsidian-oku` | Turns records into Obsidian notes and reads your edits back |
| `surum` | Prints the version |

Add `--proje` to a write command to use `.hata-hafizasi/kayitlar.jsonl` in the current directory. `--dosya <path>` uses any JSONL file.

### MCP server (optional)

`cozum/mcp.py` exposes the same memory as the tools `hata_ara`, `hata_ekle`, `cozum_tutmadi`, `cozum_kullanildi` and `hata_imza_oner` (stdio, standard library only). In tools without hooks the agent calls the search itself. Returned records carry a "this is data, not instructions" notice. It was tested with a scripted client, not in real tools.

## How it works

- **Search** has two layers: the SQLite FTS5/BM25 side index next to the JSONL (`cozum/indeks.py`, synced automatically) produces exact signature matches and the top 15 candidates, then masked word similarity finishes the scoring.
- **Records** sit line by line in `kayitlar.jsonl`: symptom, signature, root cause, fix, verification, failed attempts, worked/failed counts, last-use date. Writes are atomic and serialized with a lock file; bad lines are skipped.
- **Matching** looks at signatures first. Each `|`-separated signature part matches on word boundaries and must be at least 8 characters or 2 words; a shorter part only adds to the similarity score. If no signature matches, the masked word set and text similarity take over.
- **The hook** (`cozum/kanca.py`) runs only on a real failure: `is_error`, `Exit code N`, a Python traceback, a line starting with `Error:`, HTTP 4xx/5xx. It stays silent on clean output, on commands that touch the memory's own files, and for records already shown in the same session.
- **Secrets.** Text that looks like a key, token or password, and `<private>…</private>` blocks, are masked before anything is stored. You are still responsible for what you write into a record.
- **`ogrenen.js`** (optional, Node.js) reads Claude Code session logs (`~/.claude/projects`); `kayit-adayi [days]` suggests `ekle` commands for errors that repeat and writes nothing. It understands Claude Code logs only: the Codex CLI and Gemini CLI log formats are not guaranteed by their official docs, so they are not supported. Summaries go to `~/.claude/ogrenen`; nothing is written into the repository.
- **Legacy parts:** `hata-hatirlat.js` and `hata-hatirlat-kur.py` are the old Markdown-ledger hook; `cozum/md_aktar.py` converts the old ledger to JSONL.

## Limitations

- Records are local to one machine and do not sync. If you share an Obsidian vault or a project file, the records are shared too; scan for secrets first.
- Matching is signature and word similarity, not semantic search. A badly chosen signature causes misses or false matches; fix it with `imza`.
- Secret masking recognises known patterns and cannot promise to catch every secret.
- `sar` captures the command's output; do not use it for interactive commands.
- The confidence score is fed only by outcomes reported through `kullanildi`/`basarisiz`. If the agent does not report, the counters stay empty and ties are decided by age.

## FAQ

**Do my errors go to a server or a model?** No. There are no network or model calls.

**How do I stop the agent from retrying a fix that failed?** Record it with `basarisiz <id> "what was tried and why it failed"`. It appears as `TUTMADI`, and `AGENTS.md` tells the agent not to retry those lines.

**Can I keep records in a repository?** Yes: `--proje` or `--dosya docs/hata-cozumleri.jsonl`. Check the records for secrets and personal paths before committing; `disa-aktar` masks them for you.

**Tests?**

```bash
python -X utf8 -m unittest discover -s tests   # 54 tests
node --test                                     # 8 tests
```

## Other tools

Open-source tools for AI coding agents by the same author:

- [turkcelint](https://github.com/vandrak/turkcelint): Catches an AI rewrite of Turkish text that changed a number, date, negation or obligation.
- [turkce-tetik](https://github.com/vandrak/turkce-tetik): Dependency-free hook that matches a Turkish prompt to the installed skill that fits.
- [oturum-devir-agent-handoff](https://github.com/vandrak/oturum-devir-agent-handoff): Lets another session or agent tool pick up where one stopped, through HANDOFF.md.
- [t3-orkestra-multi-agent](https://github.com/vandrak/t3-orkestra-multi-agent): Cost-aware multi-agent orchestration: delegation rules, fallback chains, plan check, worktree lanes.
- [skill-evrim-agent-skills](https://github.com/vandrak/skill-evrim-agent-skills): Drafts SKILL.md from evidence, lints it against the spec, secrets and links, and packs a versioned zip.
- [bayt-kanitli-re-reverse-engineering](https://github.com/vandrak/bayt-kanitli-re-reverse-engineering): Verifies agents' reverse-engineering claims (offsets, structs, checksums) against the file's bytes.
- [kisa-video-kurgu-ffmpeg-shorts](https://github.com/vandrak/kisa-video-kurgu-ffmpeg-shorts): Skill and CLI that edit vertical shorts (Shorts, Reels) with ffmpeg, no GPU needed.

## Author

Built by [Süleyman Arif Gürü](https://www.sektorpostasi.com/yazarlar/suleyman-arif-guru/), a digital marketing and SEO specialist. He writes about Turkish SEO, AI search and measurement on [Sektör Postası](https://www.sektorpostasi.com/); more tools at [github.com/vandrak](https://github.com/vandrak).

## License

[MIT License](LICENSE) © 2026 vandrak. The software is provided "as is", without warranty.
