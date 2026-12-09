# hata-hafizasi

Claude Code için yerel hata hafızası. Model çağrısı yok, dışarıya veri gitmez. Tek kanonik yapı: **çözüm ağı** (`cozum/`).

## Mimari

| Parça | Görev |
|---|---|
| `cozum/cozum.py` | Kayıt defteri CLI'si: `ara`, `ekle`, `basarisiz`, `alternatif`, `kullanildi`, `imza`, `listele`. Veri: `$COZUM_AGI_DIR/kayitlar.jsonl` (yoksa `~/.cozum-agi`). Genel seçenek `--dosya <yol>` başka bir jsonl'da (ör. repo içi `docs/hata-cozumleri.jsonl`) çalışır; yeni id o dosyadaki öneki izler (yoksa `C`). `etiket` virgüllü metin ya da liste olabilir. |
| `cozum/kanca.py` | `PostToolUseFailure` + `PostToolUse` kancası. Başarısız araç çağrısı yalnız `PostToolUseFailure`'a gelir (hata metni `error` alanında); `PostToolUse` başarılı dönen ama içinde hata taşıyan çıktılar (HTTP 4xx/5xx gibi) içindir. Yanıt gerçek bir hata taşıyorsa (is_error, `Exit code N`, Traceback, satır başı `Error:`, HTTP 4xx/5xx) kayıtlarda arar; eşleşmeyi bağlama ekler. Kendi dosyalarına bakan komutlarda, kayıt dökümlerinde ve hatasız çıktıda sessizdir; aynı kayıt aynı `session_id`'de ikinci kez basılmaz. |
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
