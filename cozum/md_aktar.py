"""md_aktar.py - HATA-COZUMLERI.md (eski hata-hatirlat.js defteri) -> cozum.py JSONL kayitlari.

Kullanim / Usage:
  python -X utf8 md_aktar.py HATA-COZUMLERI.md            # JSONL'u stdout'a yazar (kuru calisma)
  python -X utf8 md_aktar.py HATA-COZUMLERI.md --yaz      # $COZUM_AGI_DIR/kayitlar.jsonl dosyasina ekler (yedek alir)

Beklenen bicim: `## Baslik` blogu ve altinda `Belirti:`, `Kok Neden:` (ya da `Kök`), `Cozum:`, `Dogrulama:`, `Imza:` satirlari.
Belirti yoksa baslik kullanilir. Imza yoksa bos kalir (yalniz sozcuk benzerligiyle eslesir) - sonra `cozum.py imza <id> "..."` ile ekle.
"""
import json, os, re, shutil, sys, datetime as dt

ETIKET = {"belirti": "belirti", "kok neden": "kok", "kok": "kok", "cozum": "cozum", "dogrulama": "dogrulama", "imza": "imza"}
SATIR = re.compile(r"^\s*(?:[-*]\s*)?\**\s*(Belirti|Kök Neden|Kok Neden|Kök|Kok|Çözüm|Cozum|Doğrulama|Dogrulama|İmza|Imza)\s*\**\s*[:：]\**\s*(.*)$", re.I)
TR = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def anahtar(ad):
    return ETIKET[ad.translate(TR).lower()]


def ayristir(metin):
    kayitlar = []
    for blok in re.split(r"^(?=## )", metin, flags=re.M):
        if not blok.startswith("## "):
            continue
        baslik, _, govde = blok.partition("\n")
        alan = {}
        son = None
        for ln in govde.splitlines():
            m = SATIR.match(ln)
            if m:
                son = anahtar(m.group(1))
                alan[son] = m.group(2).strip()
            elif son and ln.strip():
                alan[son] += " " + ln.strip()
        if "cozum" not in alan:
            continue
        kayitlar.append({"belirti": alan.get("belirti") or baslik[3:].strip(), "imza": alan.get("imza", ""),
                         "kok": alan.get("kok", ""), "cozum": alan["cozum"], "dogrulama": alan.get("dogrulama", ""),
                         "etiket": "md-aktarim"})
    return kayitlar


def numarala(kayitlar, mevcut):
    n = max([int(k["id"][1:]) for k in mevcut if str(k.get("id", "")).startswith("C") and k["id"][1:].isdigit()] or [0])
    out = []
    for k in kayitlar:
        n += 1
        out.append({"id": f"C{n:03d}", "tarih": dt.date.today().isoformat(), "alan": "genel", **k, "basarisiz": [], "isabet": 0})
    return out


def main(a):
    if not a:
        print(__doc__)
        return 2
    with open(a[0], encoding="utf-8-sig") as f:
        kayitlar = ayristir(f.read())
    hedef_dizin = os.environ.get("COZUM_AGI_DIR") or os.path.join(os.path.expanduser("~"), ".cozum-agi")
    hedef = os.path.join(hedef_dizin, "kayitlar.jsonl")
    mevcut = []
    if os.path.exists(hedef):
        with open(hedef, encoding="utf-8-sig") as f:
            for ln in f:
                try:
                    k = json.loads(ln)
                except ValueError:
                    continue
                if isinstance(k, dict):
                    mevcut.append(k)
    yeni = numarala(kayitlar, mevcut)
    satirlar = [json.dumps(k, ensure_ascii=False) for k in yeni]
    if "--yaz" not in a:
        print("\n".join(satirlar))
        print(f"# {len(yeni)} kayit (kuru calisma; --yaz ile {hedef} dosyasina eklenir)", file=sys.stderr)
        return 0
    os.makedirs(hedef_dizin, exist_ok=True)
    if os.path.exists(hedef):
        shutil.copy2(hedef, hedef + ".bak")
    with open(hedef, "a", encoding="utf-8", newline="\n") as f:
        for s in satirlar:
            f.write(s + "\n")
    print(f"{len(yeni)} kayit eklendi -> {hedef}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
