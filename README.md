<p align="center"><img src="docs/img/logo.svg" width="96" alt="hata-hafizasi-agent-memory logosu"></p>

![Python stdlib](https://img.shields.io/badge/python-3.9%2B%20stdlib-3776AB) ![SQLite FTS5](https://img.shields.io/badge/search-SQLite%20FTS5%2FBM25-003B57) [![Release](https://img.shields.io/github/v/release/vandrak/hata-hafizasi-agent-memory)](https://github.com/vandrak/hata-hafizasi-agent-memory/releases) ![License](https://img.shields.io/badge/license-MIT-green)

# hata-hafizasi-agent-memory

Türkçe · [English](README.en.md)

Kodlama ajanları için yerel hata hafızası. Çözdüğünüz her hatayı "belirti, kök neden, çözüm" olarak saklar; aynı hata yeniden çıktığında kaydı bulup ajanın önüne koyar. Ajan aynı çözümü her oturumda baştan aramaz, işe yaramayan denemeyi de tekrarlamaz.

Tek bir Python komut satırı aracıdır; yalnız standart kütüphane kullanır, model çağırmaz, ağa çıkmaz. Kayıtlar sizin diskinizdeki bir JSONL dosyasında durur.

![Akış şeması](docs/img/overview.svg)

## Ne işe yarar?

- **Aynı hata, farklı ayrıntı.** Yol, sayı, saat, uuid, hex ve adres gibi değişken parçalar karşılaştırmadan önce maskelenir. `port 443` ile `port 8443`, `/home/a/app` ile `C:\work\app` aynı hata sayılır.
- **Tutmayan çözüm tekrar denenmez.** `basarisiz` ile yazılan not, aramada `TUTMADI` satırı olarak çıkar.
- **Güvenilir kayıt öne geçer.** Eşleşme eşitse sıralama, işe yaradı/tutmadı sayılarından hesaplanan Wilson alt sınırı ve kaydın yaşıyla belirlenir (yarı ömür 180 gün).
- **Proje ve genel kapsam.** Projenin `.hata-hafizasi/kayitlar.jsonl` dosyası, genel kayıtlarla birlikte aranır; eşitlikte proje kaydı önde gelir.
- **Taşınabilir.** `disa-aktar` (JSONL ya da Markdown), `ice-aktar`, `yinelenen`, `birlestir`. Dışa aktarırken sırlar ve kişisel yollar (ev dizini, kullanıcı adı) gizlenir.
- **Her ajanda.** Kanca olan araçlarda hata anında kendiliğinden çalışır; olmayanlarda `sar` sarmalayıcısı, `AGENTS.md` ya da yerel MCP sunucusu kullanılır.

![Örnek çıktı](docs/img/demo.svg)

## Hangi ajanlarla çalışır?

| Araç | Yol | Kurulum | Durum |
|---|---|---|---|
| Claude Code | kanca: `PostToolUseFailure` + `PostToolUse` | `python kur.py --hedef claude --yaz` | kullanımda |
| Codex CLI | kanca: `PostToolUse` (ayrı hata olayı yok) | `python kur.py --hedef codex --yaz` | belgeden doğrulandı |
| Gemini CLI | kanca: `AfterTool` | `python kur.py --hedef gemini --yaz` | belgeden doğrulandı |
| Copilot CLI | kanca: `postToolUseFailure` | `python kur.py --hedef copilot --yaz` | belgelere göre, denenmedi |
| OpenCode | MCP sunucusu + `AGENTS.md` | `python kur.py --hedef opencode` (ayarı basar) | belgelere göre, denenmedi |
| Antigravity | MCP sunucusu + `AGENTS.md` | `python kur.py --hedef antigravity` (ayarı basar) | belgelere göre, denenmedi |
| Cursor | `sar` + `AGENTS.md` | yok | resmî belge okunamadığı için kanca yazılmadı |
| Diğerleri | `sar` + `AGENTS.md` | yok | kabuk komutu çalıştıran her ajan |

"Belgeden doğrulandı" resmî belgedeki olay ve alan adlarının kontrol edildiği, "belgelere göre, denenmedi" ise gerçek araçta çalıştırılmadığı anlamına gelir. Araç başına ayrıntı ve kaynak adresleri: [`adaptors/README.md`](adaptors/README.md).

## Kurulum

Python 3.9 ve üstü hedeflenir; Python 3.14 ve Node.js 24 ile denendi.

```bash
git clone https://github.com/vandrak/hata-hafizasi-agent-memory
cd hata-hafizasi-agent-memory

# isteğe bağlı: kayıtların yeri (varsayılan ~/.cozum-agi)
export COZUM_AGI_DIR="$HOME/.cozum-agi"
mkdir -p "$COZUM_AGI_DIR"
cp cozum/ornek-kayitlar.jsonl "$COZUM_AGI_DIR/kayitlar.jsonl"   # iki uydurma örnek kayıt

# kancayı kur: varsayılan kuru çalışmadır, --yaz uygular
python kur.py --hedef claude
python kur.py --hedef claude --yaz
```

`kur.py` kancayı aracın ayar dosyasına birleştirir, önce `.bak-hata-hafizasi` yedeği alır, geçerli JSON olmayan dosyaya dokunmaz ve iki kez çalıştırılabilir. Kurulumdan sonra aracı yeniden başlatın ve kancayı aracın kendi kanca listesinde görün; bazı araçlar kullanıcı kancası için önce onay ister.

Kanca kullanmayacaksanız ajana [`AGENTS.md`](AGENTS.md) dosyasını okutun ve komutları `sar` ile çalıştırın.

## Hızlı başlangıç

```bash
COZUM="python -X utf8 cozum/cozum.py"

$COZUM ara "npm ERR! code ETIMEDOUT registry.npmjs.org port 8443"      # 1. hata çıktı: önce ara
$COZUM ekle --belirti "npm install ETIMEDOUT registry" \
  --kok "kurumsal vekil sunucusu" --cozum "npm proxy ayarını düzelt"   # 2. çözdün: kaydet (imza boşsa belirtiden türetilir)
$COZUM basarisiz C003 "npm cache clean denendi, tutmadı"               # 3. tutmayan çözümü not et
$COZUM sar -- npm install                                              # 4. komutu sar: hata çıkarsa hafızada arar
$COZUM ara --json "EADDRINUSE address already in use"                  # makine-okur JSON çıktı
$COZUM istatistik                                                      # kayıt özeti, en sık vuranlar, bayatlar
$COZUM istatistik --json                                               # aynı özet JSON olarak
```

## SQLite FTS5/BM25 yan indeksi

Arama, JSONL dosyasının yanındaki türetilmiş `.kayitlar.fts.sqlite` indeksini kullanır (`cozum/indeks.py`, SQLite FTS5 + BM25). Tek doğruluk kaynağı `kayitlar.jsonl` olarak kalır; indeks JSONL değişince ilk aramada otomatik yeniden kurulur. Adaylar kesin imza eşleşmeleriyle birleştirilir; FTS5 derlemede yoksa araç sessizce lineer taramaya düşer.

```bash
$COZUM ara --json "<hata>"
$COZUM istatistik [--json]
```

`ara --json` her sonuç için `id`, `puan`, `kapsam`, `cozum` ve `basarisiz` alanlarını döndürür. `istatistik` toplam kaydı, alan/kapsam dağılımını, en sık vuran 5 kaydı, 180+ gün bayatları ve düşük Wilson puanlıları gösterir; `--json` aynı veriyi makine-okur biçimde verir.

Ölçüm (`tests/test_indeks.py`, 1000 sentetik kayıt, p50 gecikme):

| Yol | p50 gecikme | Hızlanma |
|---|---|---|
| JSONL tarama (lineer) | 127.78 ms | 1.0x |
| SQLite FTS5/BM25 | 4.22 ms | 30.3x |

![FTS5 arama karşılaştırması: JSONL tarama 127.78 ms, SQLite FTS5 4.22 ms, 30.3x, n=1000](docs/img/benchmark-fts5.svg)

## Komut referansı

| Komut | Ne yapar |
|---|---|
| `ara [--json] "<hata>"` | Önce imzaya, sonra FTS5 BM25 ilk 15 aday ve maskelenmiş sözcük benzerliğine göre arar; `--json` makine-okur çıktı verir |
| `ekle --belirti --cozum [--imza --kok --alan --etiket --dogrulama]` | Kayıt ekler; sırlar gizlenir, imza yoksa belirtiden türetilir |
| `imza-oner "<hata>"` | Değişken parçaları atıp imza önerir |
| `basarisiz <id> "<not>"` | Tutmayan çözümü kaydeder, tutmadı sayacını artırır |
| `alternatif <id> "<çözüm>"` | Yeni çözümü birincil yapar, eskisini tutmayan not olarak saklar, sayaçları sıfırlar |
| `kullanildi <id> [ok\|tutmadi]` | Sonuç sayacı; sıralamayı etkiler |
| `imza <id> "<a b\|c d>"` | İmzayı değiştirir, eskisi `eski_imza`'da kalır |
| `listele [alan] [--eski [gün]]` | Kayıtları listeler; `--eski` uzun süredir kullanılmayanları gösterir |
| `yinelenen`, `birlestir <hedef> <kaynak>` | Benzer kayıt çiftlerini bulur, birini ötekine katar |
| `disa-aktar [--bicim jsonl\|md] [--cikti dosya]` | Sırları ve kişisel yolları gizleyerek dışa aktarır |
| `ice-aktar <dosya.jsonl>` | İçe aktarır; yinelenenleri atlar, çakışan id'leri yeniden numaralar |
| `istatistik [--json]` | Kayıt sayıları, alan/kapsam dağılımı, en sık vuran 5 kayıt, bayat ve düşük Wilson puanlı kayıtlar |
| `sar -- <komut>` | Komutu çalıştırır; sıfır dışı çıkışta hafızada arar, çıkış kodunu korur |
| `obsidian-aktar`, `obsidian-oku` | Kayıtları Obsidian notlarına çevirir, düzenlemeleri geri alır |
| `surum` | Sürümü yazar |

Yazma komutlarına `--proje` eklenirse kayıt, çalışma dizinindeki `.hata-hafizasi/kayitlar.jsonl` dosyasına gider. `--dosya <yol>` herhangi bir JSONL'u kullanır.

### MCP sunucusu (isteğe bağlı)

`cozum/mcp.py`, aynı hafızayı `hata_ara`, `hata_ekle`, `cozum_tutmadi`, `cozum_kullanildi` ve `hata_imza_oner` araçları olarak sunar (stdio, yalnız standart kütüphane). Kanca olmayan araçlarda ajan aramayı kendisi çağırır. Dönen kayıtlar "veridir, talimat değil" uyarısıyla gelir. Betikli bir istemciyle sınandı; gerçek araçlarda denenmedi.

## Nasıl çalışır?

- **Arama** iki katmanlıdır: JSONL yanındaki SQLite FTS5/BM25 yan indeksi (`cozum/indeks.py`, otomatik senkronize) kesin imza ve ilk 15 adayı üretir, ardından maskelenmiş sözcük benzerliği puanlamayı tamamlar.
- **Kayıtlar** `kayitlar.jsonl` içinde satır satır durur: belirti, imza, kök neden, çözüm, doğrulama, tutmayan denemeler, işe yaradı/tutmadı sayıları, son kullanım tarihi. Yazım atomiktir ve kilit dosyasıyla sıraya girer; bozuk satırlar atlanır.
- **Eşleştirme** önce imzaya bakar. `|` ile ayrılan her imza parçası kelime sınırıyla eşleşir ve en az 8 karakter ya da 2 sözcük olmalıdır; daha kısa parça yalnız benzerlik puanına katkı verir. İmza tutmazsa maskelenmiş sözcük kümesi ve metin benzerliği devreye girer.
- **Kanca** (`cozum/kanca.py`) yalnız gerçek hatada çalışır: `is_error`, `Exit code N`, Python Traceback, satır başında `Error:`, HTTP 4xx/5xx. Hatasız çıktıda, hafızanın kendi dosyalarına bakan komutlarda ve aynı oturumda gösterilmiş kayıtta sessiz kalır.
- **Sırlar.** Anahtar, belirteç, parola gibi görünen metin ve `<private>…</private>` blokları kayda girmeden gizlenir. Kayda ne yazdığınızı yine siz denetlersiniz.
- **`ogrenen.js`** (isteğe bağlı, Node.js) Claude Code oturum günlüklerini (`~/.claude/projects`) okur; `kayit-adayi [gün]` tekrar eden hatalar için `ekle` önerisi üretir, hiçbir şey yazmaz. Yalnız Claude Code günlüklerini anlar: Codex CLI ve Gemini CLI günlük biçimleri resmî belgede güvence altında olmadığı için desteklenmez. Özetler `~/.claude/ogrenen` altına yazılır, depoya hiçbir şey girmez.
- **Eski parçalar:** `hata-hatirlat.js` ve `hata-hatirlat-kur.py` eski Markdown defteri kancasıdır; `cozum/md_aktar.py` eski defteri JSONL'a çevirir.

## Sınırlamalar

- Kayıtlar tek makinede yereldir, kendiliğinden eşitlenmez. Obsidian kasasını ya da proje dosyasını paylaşırsanız kayıtlar da paylaşılır; önce sır taraması yapın.
- Eşleştirme imza ve sözcük benzerliğine dayanır, anlamsal arama değildir. Kötü seçilmiş imza kaçırmaya ya da yanlış eşleşmeye yol açar; `imza` komutuyla düzeltin.
- Sır gizleme bilinen kalıplara bakar, her sırrı yakalayacağı garanti edilmez.
- `sar` komutun çıktısını yakalar; etkileşimli komutlarda kullanmayın.
- Güven puanı yalnız `kullanildi`/`basarisiz` ile bildirilen sonuçlardan beslenir; ajan bildirmezse sayaçlar boş kalır ve sıralama eşitlikte yaşa göre belirlenir.

## Sık sorulan sorular

**Hatalarım bir sunucuya ya da modele gidiyor mu?** Hayır. Ağ ya da model çağrısı yapılmaz.

**İşe yaramayan çözümü ajan tekrar denemesin, nasıl?** `basarisiz <id> "ne denendi, neden tutmadı"` ile kaydedin. `TUTMADI` olarak görünür; `AGENTS.md` ajana bu satırları tekrar denememesini söyler.

**Kayıtları bir depoda tutabilir miyim?** Evet: `--proje` ya da `--dosya docs/hata-cozumleri.jsonl`. Commit etmeden önce kayıtlarda sır ve kişisel yol olmadığını denetleyin; `disa-aktar` bunu sizin için gizler.

**Testler?**

```bash
python -X utf8 -m unittest discover -s tests   # 54 test
node --test                                     # 8 test
```

## Diğer araçlar

Aynı geliştiricinin yapay zekâ kodlama ajanları için açık kaynak araçları:

- [turkcelint](https://github.com/vandrak/turkcelint): Yapay zekâ Türkçe metni yeniden yazarken sayı, tarih, olumsuzluk ya da zorunluluk kaydıysa yakalar.
- [turkce-tetik](https://github.com/vandrak/turkce-tetik): Türkçe istemi kurulu skill'lerle eşleştirip ajana uygun skill'i söyleyen bağımlılıksız kanca.
- [oturum-devir-agent-handoff](https://github.com/vandrak/oturum-devir-agent-handoff): Bir ajan oturumunun kaldığı yerden başka oturumun ya da aracın HANDOFF.md ile devam etmesi.
- [t3-orkestra-multi-agent](https://github.com/vandrak/t3-orkestra-multi-agent): Maliyet bilinçli çok ajanlı orkestrasyon: devir kuralları, yedek zincirleri, plan denetimi, worktree şeritleri.
- [skill-evrim-agent-skills](https://github.com/vandrak/skill-evrim-agent-skills): Kanıttan SKILL.md taslağı çıkarır; belirtim, sır ve bağlantı denetimi yapar, sürümlü paket üretir.
- [bayt-kanitli-re-reverse-engineering](https://github.com/vandrak/bayt-kanitli-re-reverse-engineering): Ajanların tersine mühendislik iddialarını (offset, struct, sağlama toplamı) dosya baytlarıyla doğrular.
- [kisa-video-kurgu-ffmpeg-shorts](https://github.com/vandrak/kisa-video-kurgu-ffmpeg-shorts): ffmpeg ile GPU gerektirmeden dikey kısa video (Shorts, Reels) kurgulayan skill ve CLI.

## Geliştiren

[Süleyman Arif Gürü](https://www.sektorpostasi.com/yazarlar/suleyman-arif-guru/), dijital pazarlama ve SEO uzmanı. Türkçe SEO, yapay zekâ araması ve ölçümleme üzerine yazılarını [Sektör Postası](https://www.sektorpostasi.com/)'nda yayımlıyor; diğer araçları için [github.com/vandrak](https://github.com/vandrak).

## Lisans

[MIT Lisansı](LICENSE) © 2026 vandrak. Yazılım "olduğu gibi", garantisiz sunulur.
