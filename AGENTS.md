# AGENTS.md — hata hafızası kullanımı (araçtan bağımsız)

Bu depo bir hata -> kök neden -> çözüm hafızası içerir. Ajan olarak şu döngüyü uygula; araç adı fark etmez (yalnız kabuk komutu gerekir).

`COZUM` = `python -X utf8 <bu deponun yolu>/cozum/cozum.py`

## Hata çıkınca

1. Hata ya da takılmada ÖNCE ara: `COZUM ara "<hata metni>"`. Her araçta çalışan sarmalayıcı: `COZUM sar -- <komut ...>` (hata çıkarsa kendisi arar, çıkış kodunu korur).
2. Kayıt varsa çözümü uygula. `TUTMADI` satırlarını tekrar deneme.
3. İşe yaradıysa `COZUM kullanildi <id>`. Yaramadıysa başka çözüm bul ve `COZUM alternatif <id> "..."` ya da `COZUM basarisiz <id> "ne denendi, neden tutmadı"` ile kaydet.
4. Yeni bir hatayı çözdüysen kaydet: `COZUM ekle --belirti "..." --imza "belirgin metin|ikinci parça" --kok "..." --cozum "..."`. İmza parçası en az 8 karakter ya da 2 sözcük olmalı.
5. Kayda sır, parola, belirteç, kişisel yol ya da kişi adı yazma (araç sırları gizler, ama kontrol sende).

## Kurallar

- Kayıt dosyasını elle düzenleme; komutları kullan. Bozuk satırlar atlanır, yazım atomiktir.
- Kanca kuruluysa (`kur.py`) hata bağlamına kayıt kendiliğinden eklenir; yine de çözümü doğrula.
- Testler: `python -X utf8 -m unittest discover -s tests`, `node --test`.
