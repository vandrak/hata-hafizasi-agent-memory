# Değişiklikler

[Keep a Changelog](https://keepachangelog.com/tr/1.1.0/) biçimini ve [anlamsal sürümlemeyi](https://semver.org/lang/tr/) izler.

## 1.1.0 — 2026-12-25

### Eklendi
- SQLite FTS5/BM25 yan indeksi (`cozum/indeks.py`): `kayitlar.jsonl` yanındaki türetilmiş `.kayitlar.fts.sqlite` dosyası, kesin imza eşleşmeleri + BM25 ilk 15 aday; JSONL değişince ilk aramada otomatik yeniden kurulur, FTS5 yoksa sessizce lineer taramaya düşer.
- `ara --json`: `id`, `puan`, `kapsam`, `cozum` ve `basarisiz` alanlarıyla makine-okur arama çıktısı.
- `istatistik [--json]`: toplam kayıt, alan/kapsam dağılımı, en sık vuran 5 kayıt, 180+ gün bayat ve düşük Wilson puanlı kayıtlar; düz metin ya da JSON.
- `docs/img/benchmark-fts5.svg`: açık/koyu tema uyumlu FTS5 karşılaştırma grafiği; README (TR/EN) üst rozetleri ve ölçüm tablosu.

### Ölçüm ve testler
- 1000 sentetik kayıtta p50 arama: JSONL tarama `127.78 ms` → SQLite FTS5 `4.22 ms` (`30.3x` hızlı).
- 54 Python testi (`python -m unittest discover -s tests`) + 8 Node testi (`node --test`).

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
- `ogrenen.js` yalnız Claude Code günlüklerini okuduğunu açıkça belirtir. `node ogrenen.js surum` eklendi.
- README'ler (TR/EN) yeniden yazıldı.

### Kaldırıldı
- Antigravity belgesindeki üçüncü taraf adaptör göndermesi.
