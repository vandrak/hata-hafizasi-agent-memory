# opencode

Durum: **kanca yazılmadı**; yerel MCP sunucusu ve `AGENTS.md` yolu önerilir (belgelere göre, denenmedi).

Neden kanca yok: eklenti sistemi var (`.opencode/plugins/`), araç hatası olayı belgeli (`execute.after`, `status: "error"`), ama hata metnini ajanın bağlamına eklemenin belgelenmiş yolu bulunamadı (opencode.ai/docs/plugins, 10.12.2026).

Yol: `opencode.json` içine yerel MCP sunucusu ekle (opencode.ai/docs/mcp-servers). Ajan `hata_ara` aracını kendisi çağırır; `AGENTS.md` (OpenCode okur, opencode.ai/docs/instructions) ona bunu söyler.

Örnek: [`ornek-opencode.json`](ornek-opencode.json). `python kur.py --hedef opencode` bloğu gerçek yolla basar.
