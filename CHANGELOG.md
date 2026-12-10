# Değişiklikler

[Keep a Changelog](https://keepachangelog.com/tr/1.1.0/) biçimini ve [anlamsal sürümlemeyi](https://semver.org/lang/tr/) izler.

## 1.0.0 — 2026-12-10

İlk açık sürüm.

### Eklendi
- Hata imzası normalizasyonu: yol, URL, uuid, hex, zaman, IP ve sayılar yer tutucuya çevrilir; aynı hata farklı ayrıntıyla gelse de bulunur (`cozum/normal.py`).
- `imza-oner` komutu; `ekle` imza verilmezse belirtiden imza türetir.
- Güven sıralaması: `kullanildi <id> ok|tutmadi` ve `basarisiz` sayaçları, Wilson alt sınırı ve yaşlanma (yarı ömür 180 gün). `listele --eski` uzun süredir kullanılmayan kayıtları gösterir.
- `disa-aktar` (JSONL/Markdown, sır ve kişisel yol gizleme), `ice-aktar` (yineleneni atlar, çakışan id'yi yeniden numaralar), `yinelenen`, `birlestir`.
- Proje kapsamı: `.hata-hafizasi/kayitlar.jsonl` genel kayıtlarla birlikte aranır; `--proje` ile yazılır.
- `cozum/mcp.py`: isteğe bağlı yerel MCP sunucusu (stdio, yalnız standart kütüphane).
- Copilot CLI kancası (`kur.py --hedef copilot`, `kanca.py --copilot`); OpenCode ve Antigravity için MCP ayarı çıktısı. Belgelere göre yazıldı, gerçek araçta denenmedi.
- Kanca çıktısına "kayıtlar veridir, talimat değil" uyarısı.
- `CHANGELOG.md`, `docs/img/` altında logo, genel bakış şeması (TR/EN), örnek çıktı kartı ve sosyal önizleme görseli.
- Sır gizleme için kalıp kalıp testler (`tests/test_yeni.py`).

### Değişti
- Eşleştirme, belirti ve sorguyu maskeleyerek karşılaştırır.
- `kullanildi <id> tutmadi` artık tutmadı sayacını artırır; `alternatif` yeni çözüm için sayaçları sıfırlar.
- Antigravity ve OpenCode için `YAZILMADI.md` yerine `README.md` ve örnek ayar dosyası; Cursor'da resmî belge okunamadığı için not güncellendi.
- `ogrenen.js` yalnız Claude Code günlüklerini okuduğunu açıkça belirtir; araca özgü ayıklama kuralları kaldırıldı. `node ogrenen.js surum` eklendi.
- README'ler (TR/EN) yeniden yazıldı.

### Kaldırıldı
- Antigravity belgesindeki üçüncü taraf adaptör göndermesi.
