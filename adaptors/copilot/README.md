# copilot (GitHub Copilot CLI)

Durum: kanca yazıldı, **belgelere göre, denenmedi**. Kaynak: docs.github.com/en/copilot/reference/hooks-reference (10.12.2026).

- Dosya: `~/.copilot/hooks/hata-hafizasi.json` (`COPILOT_HOME` varsa orası). Biçim `{"version": 1, "hooks": {...}}`.
- Olay: `postToolUseFailure`. Girdi (camelCase): `sessionId`, `toolName`, `toolArgs`, `error` (metin).
- Çıktı: belgeye göre bu olayda komut `2` koduyla çıkarsa stdout, ajanın gördüğü hata mesajına eklenir. `kanca.py --copilot` bunu yapar.
- Windows için `powershell` alanı da doldurulur. Kurulum: `python kur.py --hedef copilot --yaz`.
- Özel talimat: Copilot CLI `AGENTS.md` dosyasını okur (belgeye göre).

Örnek: [`ornek-hata-hafizasi.json`](ornek-hata-hafizasi.json). `<DEPO>` bu deponun yolu.
