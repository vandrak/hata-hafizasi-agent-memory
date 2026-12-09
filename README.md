# hata-hafizasi

Kodlama ajanları için yerel hata hafızası (Claude Code, Codex CLI, Gemini CLI, OpenCode, Cursor, Copilot CLI, Antigravity). Model çağrısı yok, dışarıya veri gitmez. Çekirdek araçtan bağımsız bir Python CLI'dir (yalnız standart kütüphane); kancalar ince adaptördür. Tek kanonik yapı: **çözüm ağı** (`cozum/`).

## Mimari

| Parça | Görev |
|---|---|
| `cozum/cozum.py` | Kayıt defteri CLI'si: `ara`, `ekle`, `basarisiz`, `alternatif`, `kullanildi`, `imza`, `listele`, `sar -- <komut>`, `obsidian-aktar`, `obsidian-oku`. Yazımlar kilit dosyasıyla sıralanır, LF yazar, BOM'lu dosyayı okur; sır gibi görünen metin kayda girmeden gizlenir. Veri: `$COZUM_AGI_DIR/kayitlar.jsonl` (yoksa `~/.cozum-agi`). Genel seçenek `--dosya <yol>` başka bir jsonl'da (ör. repo içi `docs/hata-cozumleri.jsonl`) çalışır; yeni id o dosyadaki öneki izler (yoksa `C`). `etiket` virgüllü metin ya da liste olabilir. |
| `cozum/kanca.py` | `PostToolUseFailure` + `PostToolUse` kancası. Başarısız araç çağrısı yalnız `PostToolUseFailure`'a gelir (hata metni `error` alanında); `PostToolUse` başarılı dönen ama içinde hata taşıyan çıktılar (HTTP 4xx/5xx gibi) içindir. Yanıt gerçek bir hata taşıyorsa (is_error, `Exit code N`, Traceback, satır başı `Error:`, HTTP 4xx/5xx) kayıtlarda arar; eşleşmeyi bağlama ekler. Kendi dosyalarına bakan komutlarda, kayıt dökümlerinde ve hatasız çıktıda sessizdir; aynı kayıt aynı `session_id`'de ikinci kez basılmaz. |
| `cozum/obsidian.py` | Kayıtları Obsidian notlarına çevirir ve not düzenlemelerini geri alır (aşağıda). |
| `kur.py` | `--hedef claude|codex|gemini` için kancayı ayar dosyasına birleştirir (yedekli, kuru çalışma varsayılan); diğer araçlarda `sar` yolunu anlatır. |
| `adaptors/` | Araç başına kanca biçimi ve doğrulama notları. |
| `AGENTS.md` | Araçtan bağımsız ajan talimatı ("Hata çıkınca" döngüsü). |
| `cozum/md_aktar.py` | Eski Markdown defterini (`HATA-COZUMLERI.md`) JSONL kayıtlarına çevirir. |
| `cozum/ornek-kayitlar.jsonl` | İki uydurma örnek kayıt (gerçek kayıt repoya girmez). |
| `ogrenen.js` | Oturum kayıtlarından skill ölçümü; `kayit-adayi [gün]` tekrar eden hataları `cozum.py ekle` önerisine çevirir (yazmaz). |
| `hata-hatirlat.js` | **Eski.** `PostToolUseFailure` + Markdown defter. Yerine `cozum/kanca.py` kullan; geçiş için `md_aktar.py`. |

İmza kuralı: `|` ile ayrılan her parça kelime sınırıyla eşleşir ve en az 8 karakter ya da 2 sözcük olmalıdır; daha kısa parça yalnız benzerlik puanına katkı verir (genel sözcükler yanlış pozitif üretmesin diye).

## Kurulum

1. `cozum/` klasörünü bir yere kopyala. İsteğe bağlı: `COZUM_AGI_DIR` ile kayıt klasörünü seç; ilk denemede `cozum/ornek-kayitlar.jsonl` dosyasını o klasöre `kayitlar.jsonl` adıyla koy.
2. `settings.json` içine kancayı ekle:

```json
{
  "hooks": {
    "PostToolUseFailure": [
      {
        "matcher": "Bash|PowerShell|mcp__.*|WebFetch",
        "hooks": [{ "type": "command", "command": "python -X utf8 /yol/cozum/kanca.py" }]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "Bash|PowerShell|mcp__.*|WebFetch",
        "hooks": [{ "type": "command", "command": "python -X utf8 /yol/cozum/kanca.py" }]
      }
    ]
  }
}
```

3. Eski defterin varsa: `python -X utf8 cozum/md_aktar.py HATA-COZUMLERI.md` (kuru çalışma), sonra `--yaz`.

## Araç uyumu

| Araç | Otomatik kanca | Kurulum | Yedek yol |
|---|---|---|---|
| Claude Code | `PostToolUseFailure` + `PostToolUse` | `python kur.py --hedef claude --yaz` | `sar` |
| Codex CLI | `PostToolUse` (`hooks.json`; ayrı hata olayı yok, hata metni yanıttan ayıklanır) | `--hedef codex --yaz` | `sar` |
| Gemini CLI | `AfterTool` (`settings.json`, `tool_response.error`) | `--hedef gemini --yaz` | `sar` |
| OpenCode, Cursor, Copilot CLI, Antigravity | yazılmadı: kanca/eklenti yük biçimi doğrulanamadı | yok | `sar` + `AGENTS.md` |

Her araçta çalışan yol: `python -X utf8 cozum/cozum.py sar -- <komut ...>` komutu çalıştırır, çıktıyı aynen geçirir, sıfır dışı çıkışta hafızada arar ve eşleşmeyi stderr'e basar; çıkış kodu korunur. Etkileşimli komutlarda kullanma (çıktı yakalanır). Ayrıntı ve kaynaklar: `adaptors/README.md`.

## Obsidian ile kullanım

```
python -X utf8 cozum/cozum.py obsidian-aktar --kasa <kasa klasörü> [--alt Hata-Hafizasi]
python -X utf8 cozum/cozum.py obsidian-oku   --kasa <kasa klasörü> [--alt Hata-Hafizasi] [--yaz]
```

- Her kayıt `<alt>/<id>.md` notu olur: YAML özellikleri (`id`, `tags`, `alan`, `tarih`, `isabet`, `durum`, `imza`, `aliases`), başlık = belirti, bölümler *Kök neden / Çözüm / Doğrulama / Tutmayanlar / İlişkili*. Alan indeksi `MOC <alan>` ve `MOC` notları üretilir; benzer kayıtlara `[[C002|...]]` bağlantısı verilir. Dataview örnekleri `MOC.md` içindedir.
- İdempotenttir: değişmeyen not yeniden yazılmaz. `## Notlar` bölümü ve sonrası sana aittir, korunur. Sır gibi görünen metin nota yazılmadan gizlenir.
- `obsidian-oku` varsayılan kuru çalışmadır. Nottaki Çözüm/Kök neden/Doğrulama/Tutmayanlar/imza düzenlemelerini JSONL'a alır. Notta `hh_ozet` (aktarım anındaki özet) tabandır: yalnız not değiştiyse uygulanır; JSONL de değiştiyse JSONL esastır ve fark raporlanır. Yetim notlar silinmez.
- Kasayı bulut eşitlemesi ya da git ile paylaşıyorsan notlar da paylaşılır; kaydı repoya koymadan önce sır taraması yap.

## Kural döngüsü

1. Hata/takılmada önce `python -X utf8 cozum.py ara "<hata metni>"` (kanca bunu otomatik önerir).
2. Kayıt varsa çözümü uygula; `TUTMADI` satırlarını tekrar deneme.
3. İşe yaradıysa `kullanildi <id>`; yaramadıysa başka çözüm bul → `alternatif <id> "..."`, denenen ve tutmayanı `basarisiz <id> "..."` ile kaydet.
4. Yeni hata çözüldüyse `ekle --belirti ... --imza "a b|c d" --kok ... --cozum ...`.
5. Bir imza çok genel çıkarsa `imza <id> "yeni imza|ikinci parça"` ile sıkılaştır (eskisi `eski_imza`'ya düşer).
6. Tekrar eden ama kaydı olmayan hataları bulmak için: `node ogrenen.js kayit-adayi 14`.

## Test

```
node --test
python -X utf8 -m unittest discover
```
