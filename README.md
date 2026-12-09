# hata-hafizasi-agent-memory: kodlama ajanları için yerel hata hafızası

Türkçe · [English](README.en.md)

**hata-hafizasi-agent-memory**, Claude Code, Codex CLI ve Gemini CLI gibi yapay zekâ kodlama ajanları için çalışan, yerelde duran bir hata hafızasıdır. Çözdüğünüz her hatayı "belirti, kök neden, çözüm" kaydı olarak saklar ve aynı hata yeniden çıktığında kaydı bulup gösterir; böylece ajan aynı çözümü her oturumda baştan aramaz. Yalnız standart kütüphaneyle çalışan tek bir Python komut satırı aracıdır, model çağrısı yapmaz ve hiçbir veriyi dışarı göndermez.

Kodlama ajanlarıyla her gün çalışan ve aynı hatalara tekrar tekrar takılan geliştiriciler için yazıldı: kararsız bir derleme adımı, yanlış ayarlı bir vekil sunucu, bir kez göç gerektiren bir araç gibi. Çekirdek `cozum/cozum.py` dosyasıdır; kancalar ve `AGENTS.md` bunun üzerine ince katmanlardır.

## Hangi ajanlarla çalışır?

| Araç | Otomatik kanca | Kurulum | Yedek yol |
|---|---|---|---|
| Claude Code | `PostToolUseFailure` + `PostToolUse` | `python kur.py --hedef claude --yaz` | `sar` |
| Codex CLI | `PostToolUse` (`hooks.json`; ayrı hata olayı yok, hata metni yanıttan ayıklanır) | `python kur.py --hedef codex --yaz` | `sar` |
| Gemini CLI | `AfterTool` (`settings.json`, `tool_response.error`) | `python kur.py --hedef gemini --yaz` | `sar` |
| OpenCode, Cursor, Copilot CLI, Antigravity | yazılmadı: kanca yük biçimi resmî belgeden doğrulanamadı | yok | `sar` + `AGENTS.md` |

`sar` sarmalayıcısı kabuk komutu çalıştırabilen her ajanda işe yarar; `AGENTS.md` ise herhangi bir ajana arama döngüsünü anlatır. Araç başına notlar ve kaynaklar [`adaptors/README.md`](adaptors/README.md) dosyasında.

## Nasıl kurulur?

Python 3 gerekir. Python 3.14 ve Node.js 24 ile denendi. Klon klasörünün adı depo adıyla aynıdır:

```bash
git clone https://github.com/vandrak/hata-hafizasi-agent-memory
cd hata-hafizasi-agent-memory

# isteğe bağlı: kayıtların yeri (varsayılan ~/.cozum-agi)
export COZUM_AGI_DIR="$HOME/.cozum-agi"
mkdir -p "$COZUM_AGI_DIR"
cp cozum/ornek-kayitlar.jsonl "$COZUM_AGI_DIR/kayitlar.jsonl"   # iki uydurma örnek kayıt

# kancayı kur (varsayılan kuru çalışmadır; --yaz uygular)
python kur.py --hedef claude
python kur.py --hedef claude --yaz
```

`kur.py` kancayı aracın ayar dosyasına birleştirir, önce `.bak-hata-hafizasi` uzantılı yedek alır, geçerli JSON olmayan dosyaya dokunmaz ve iki kez çalıştırılabilir. Kurulumdan sonra aracı yeniden başlatın ve kancanın aracın kendi kanca listesinde göründüğünü doğrulayın; bazı araçlar kullanıcı kancası için önce güven onayı ister.

Kanca kullanmayacaksanız ajana [`AGENTS.md`](AGENTS.md) dosyasını izletin ve komutları `sar` üzerinden çalıştırın.

## Nasıl kullanılır?

```bash
COZUM="python -X utf8 cozum/cozum.py"

# 1. Hata çıktı: önce ara
$COZUM ara "npm ERR network ETIMEDOUT registry.npmjs.org"

# 2. Kayıt yok, hatayı çözdün: kaydet
$COZUM ekle --belirti "npm install ETIMEDOUT registry" \
  --imza "ETIMEDOUT registry.npmjs.org|npm ERR network" \
  --kok "kurumsal vekil sunucusu" --cozum "npm proxy ayarını düzelt" --alan npm

# 3. Kayıtlı çözüm tutmadı: tekrar denenmesin diye not et
$COZUM basarisiz C003 "npm cache clean denendi, tutmadı"

# 4. Herhangi bir komutu sar: çıkış kodu sıfır değilse hafızada arar, eşleşmeyi stderr'e basar
$COZUM sar -- npm install
```

Eşleşme şöyle görünür; tutmayan denemeler de listelenir:

```text
[C003] (npm, eşleşme 1.00) npm install ETIMEDOUT registry
  kök: kurumsal vekil sunucusu
  ÇÖZÜM: npm proxy ayarını düzelt
  TUTMADI (tekrar deneme): npm cache clean denendi, tutmadı
```

Diğer komutlar: `alternatif <id> "..."` (yeni çözüm birincil olur, eskisi tutmayan not olur), `kullanildi <id> [ok|tutmadi]` (isabet sayacı), `imza <id> "a b|c d"` (imzayı sıkılaştırır, eskisi `eski_imza`'da kalır), `listele [alan]`, `obsidian-aktar`, `obsidian-oku`.

## Nasıl çalışır?

- **Kayıtlar** `kayitlar.jsonl` içinde satır satır durur: belirti, imza, kök neden, çözüm, doğrulama, tutmayan denemeler, isabet sayısı. Yazım atomiktir ve kilit dosyasıyla sıraya girer; bozuk satırlar atlanır.
- **Eşleştirme** önce imzaya bakar, sonra sözcük benzerliğine düşer. `|` ile ayrılan her imza parçası kelime sınırıyla eşleşir ve en az 8 karakter ya da 2 sözcük olmalıdır; daha kısa parça yalnız benzerlik puanına katkı verir, böylece genel sözcükler yanlış eşleşme üretmez.
- **Kanca** (`cozum/kanca.py`) araç yanıtında gerçek bir hata varsa arar: `is_error`, `Exit code N`, Python Traceback, satır başında `Error:` ya da HTTP 4xx/5xx. Hatasız çıktıda, hafızanın kendi dosyalarına bakan komutlarda ve aynı oturumda zaten gösterilmiş kayıtta sessiz kalır.
- **Sırlar**: anahtar, belirteç ya da parola gibi görünen metin kayda girmeden gizlenir. Yine de kayda ne yazacağınızı siz denetlersiniz.
- **Obsidian**: `obsidian-aktar --kasa <kasa>` her kayıt için YAML özellikli, bağlantılı bir not ve indeks notları üretir; `obsidian-oku` (`--yaz` verilmedikçe kuru çalışma) not düzenlemelerinizi JSONL'a geri alır. `## Notlar` bölümünden sonrası size aittir, korunur.
- **`ogrenen.js`** (isteğe bağlı, Node.js) `~/.claude` altındaki Claude Code oturum kayıtlarını okur; `kayit-adayi [gün]` tekrar eden hatalar için `ekle` önerileri üretir, hiçbir şey yazmaz. `node:sqlite` kullandığı için yeni bir Node.js sürümü ister.
- **Eski parçalar**: `hata-hatirlat.js` ve `hata-hatirlat-kur.py` eski Markdown defteri kancasıdır; `cozum/md_aktar.py` eski Markdown defterini JSONL'a çevirir.

## Sınırlamalar

- Kayıtlar tek makinede ve tek `COZUM_AGI_DIR` içinde yereldir; kendiliğinden eşitlenmez. Obsidian kasasını bulut eşitlemesi ya da git ile paylaşırsanız notlar da paylaşılır; önce sır taraması yapın.
- Eşleştirme imza ve sözcük benzerliğine dayanır, anlamsal arama değildir. Kötü seçilmiş imza kaçırmaya ya da yanlış eşleşmeye yol açar; `imza` komutuyla düzeltin.
- Otomatik kanca yalnız Claude Code, Codex CLI ve Gemini CLI için var. Diğer araçlarda `sar` ve `AGENTS.md` kullanılır.
- `sar` komutun çıktısını yakalar; etkileşimli komutlarda kullanmayın.
- `ogrenen.js` yalnız Claude Code kayıtlarını anlar.

## Sık sorulan sorular

**Hatalarım bir sunucuya ya da modele gidiyor mu?** Hayır. Ağ ya da model çağrısı yapılmaz; kayıtlar yerel bir JSONL dosyasında kalır.

**Ajanın işe yaramayan çözümü tekrar denemesini nasıl engellerim?** `basarisiz <id> "ne denendi, neden tutmadı"` ile kaydedin. Arama sonuçlarında `TUTMADI` olarak görünür; `AGENTS.md` ajana bu satırları tekrar denememesini söyler.

**Kanca desteği olmayan bir ajanla kullanabilir miyim?** Evet. `AGENTS.md` içindeki "Hata çıkınca" bölümünü projenin ajan talimatına kopyalayın ve komutları `sar` ile çalıştırın.

**Kayıtlar nerede durur, bir depoda tutabilir miyim?** `$COZUM_AGI_DIR/kayitlar.jsonl` içinde, varsayılan `~/.cozum-agi`. `--dosya docs/hata-cozumleri.jsonl` gibi bir yol verirseniz tüm komutlar depo içindeki dosyada çalışır. Commit etmeden önce kayıtlarda sır ve kişisel yol olmadığından emin olun.

**Testleri nasıl çalıştırırım?**

```bash
python -X utf8 -m unittest discover -s tests
node --test
```

## Lisans

MIT, bkz. [LICENSE](LICENSE).
