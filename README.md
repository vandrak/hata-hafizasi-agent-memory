# hata-hafizasi

Claude Code için iki yerel araç. Model çağrısı yok, dışarıya veri gitmez.

- `hata-hatirlat.js`: `PostToolUseFailure` hook'u. Patlayan komutun hatasını `~/AI-Hafiza/HATA-COZUMLERI.md` (veya `HATA_DEFTERI`) kayıtlarıyla eşler.
- `ogrenen.js`: oturum kayıtlarından skill kullanımı, dersler ve skill adayları (`tara | rapor [gün] | dersler [skill] | oneri [n]`).

## Kurulum
Dosyaları `~/.claude/hooks/` altına kopyala, sonra `python ~/.claude/hooks/hata-hatirlat-kur.py` (settings.json yedeği alır).
Windows'ta denendi; node yolu kurulum betiğinde sabit. macOS/Linux doğrulanmadı.

## Test
`node --test ogrenen.test.js`
