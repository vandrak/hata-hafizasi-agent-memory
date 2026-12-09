"""cozum.py - error -> root cause -> fix memory. / Hata -> kok neden -> cozum hafizasi.

Each fix is learned once, then looked up first on every task. / Her cozum bir kez ogrenilir, sonra her isin basinda aranir.

Usage / Kullanim (python -X utf8 cozum.py ...):
  ara "<error text / belirti>"            search: exact signature first, then word similarity / imza, sonra sozcuk benzerligi
  ekle --belirti "..." --imza "a|b" --kok "..." --cozum "..." [--alan x] [--etiket a,b] [--dogrulama "..."]
                                          add a record / kayit ekle
  basarisiz <id> "<tried and failed + why>"   note a fix that did NOT work (do not retry) / tutmayan cozumu kaydet
  alternatif <id> "<new working fix>"      old fix becomes a failed note, new one is primary / yeni cozum birincil olur
  kullanildi <id> [ok|tutmadi]             hit counter / isabet sayaci
  imza <id> "<new|signature>"              replace signature; old one goes to `eski_imza` (nothing is deleted)
  --dosya <path>                           (any command) use another JSONL, e.g. an in-repo docs/hata-cozumleri.jsonl; new ids follow its prefix / baska jsonl
  listele [alan]                           list records / kayitlari listele

Signature rule / Imza kurali: each `|` part matches on word boundaries and must be >= 8 chars or >= 2 words;
shorter parts only add to the similarity score. / Daha kisa parca yalniz benzerlik puanina katki verir.

Data / Veri: $COZUM_AGI_DIR/kayitlar.jsonl (default ~/.cozum-agi). Bad lines are skipped; writes are atomic.
"""
import json, os, re, sys, datetime as dt, tempfile
from difflib import SequenceMatcher

D = os.environ.get("COZUM_AGI_DIR") or os.path.join(os.path.expanduser("~"), ".cozum-agi")
F = os.path.join(D, "kayitlar.jsonl")
TR = str.maketrans("çğıöşüâîÇĞİÖŞÜ", "cgiosuaicgiosu")


def norm(s):
    return re.sub(r"\s+", " ", (s or "").translate(TR).lower()).strip()


def oku():
    out = []
    if os.path.exists(F):
        for ln in open(F, encoding="utf-8"):
            ln = ln.strip()
            if ln:
                try:
                    out.append(json.loads(ln))
                except ValueError:
                    pass
    return out


def yaz(kayitlar):
    os.makedirs(os.path.dirname(os.path.abspath(F)), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(F)), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        for k in kayitlar:
            f.write(json.dumps(k, ensure_ascii=False) + "\n")
    os.replace(tmp, F)


def kelimeler(s):
    return {w for w in re.split(r"[^a-z0-9_]+", norm(s)) if len(w) > 2}


def etiket_metin(k):
    """`etiket` virgüllü metin (çözüm ağı) ya da liste (repo içi kayıtlar) olabilir."""
    e = k.get("etiket", "")
    return " ".join(str(x) for x in e) if isinstance(e, list) else str(e or "")


def yeni_id(ks):
    """Dosyadaki en sık id önekini (C/SPA/AK/MRK...) izler; boşsa C."""
    sayac = {}
    for k in ks:
        m = re.match(r"^([A-Za-z]+)-?(\d+)$", str(k.get("id", "")))
        if m:
            sayac.setdefault(m.group(1), []).append(int(m.group(2)))
    pre = max(sayac, key=lambda x: len(sayac[x])) if sayac else "C"
    return f"{pre}{max(sayac.get(pre, [0])) + 1:03d}"


def imza_gecerli(imza):
    """Kesin eşleşme için yeterince özgül mü: >= 8 karakter ya da >= 2 sözcük."""
    return len(imza) >= 8 or len(imza.split()) >= 2


def imza_var(imza, n):
    return re.search(r"(?<![a-z0-9])" + re.escape(imza) + r"(?![a-z0-9])", n) is not None


def puanla(k, metin):
    n = norm(metin)
    kisa = ""
    for imza in (k.get("imza") or "").split("|"):
        imza = norm(imza)
        if not imza:
            continue
        if imza_gecerli(imza):
            if imza_var(imza, n):
                return 1.0
        else:
            kisa += " " + imza
    a, b = kelimeler(metin), kelimeler(k.get("belirti", "") + " " + etiket_metin(k) + kisa)
    if not a or not b:
        return 0.0
    j = len(a & b) / len(a | b)
    return max(j, SequenceMatcher(None, n[:300], norm(k.get("belirti", ""))[:300]).ratio() * 0.6)


def ara(metin, esik=0.34, en_cok=3):
    r = sorted(((puanla(k, metin), k) for k in oku()), key=lambda x: -x[0])
    return [(p, k) for p, k in r if p >= esik][:en_cok]


def bicim(p, k):
    s = f"[{k['id']}] ({k.get('alan','genel')}, eşleşme {p:.2f}) {k['belirti']}\n  kök: {k.get('kok','')}\n  ÇÖZÜM: {k['cozum']}"
    if k.get("dogrulama"):
        s += f"\n  doğrula: {k['dogrulama']}"
    for b in k.get("basarisiz", []):
        s += f"\n  TUTMADI (tekrar deneme): {b['not']}"
    return s


def main(a):
    if not a:
        print(__doc__); return 0
    global F
    a = list(a)
    if "--dosya" in a:
        i = a.index("--dosya")
        if i + 1 >= len(a):
            print("--dosya <yol> gerekli"); return 2
        F = os.path.abspath(a[i + 1])
        del a[i:i + 2]
        if not a:
            print(__doc__); return 0
    cmd = a[0]
    if cmd == "ara":
        r = ara(" ".join(a[1:]), esik=0.2, en_cok=5)
        print("\n".join(bicim(p, k) for p, k in r) or "no match / eşleşme yok — after solving, record it with `ekle`")
        return 0
    ks = oku()
    if cmd == "ekle":
        o = {}
        i = 1
        while i < len(a):
            if a[i].startswith("--") and i + 1 < len(a):
                o[a[i][2:]] = a[i + 1]; i += 2
            else:
                i += 1
        for z in ("belirti", "cozum"):
            if not o.get(z):
                print(f"--{z} required / zorunlu"); return 2
        kisa = [x for x in (norm(p) for p in o.get("imza", "").split("|")) if x and not imza_gecerli(x)]
        if kisa:
            print(f"imza reddedildi: çok kısa/genel parça {kisa} — >= 8 karakter ya da >= 2 sözcük kullan"); return 2
        k = {"id": yeni_id(ks), "tarih": dt.date.today().isoformat(), "alan": o.get("alan", "genel"),
             "belirti": o["belirti"], "imza": o.get("imza", ""), "kok": o.get("kok", ""), "cozum": o["cozum"],
             "dogrulama": o.get("dogrulama", ""), "etiket": o.get("etiket", ""), "basarisiz": [], "isabet": 0}
        benzer = ara(k["belirti"] + " " + k["imza"], esik=0.6, en_cok=1)
        if benzer:
            print(f"uyarı: benzer kayıt var {benzer[0][1]['id']} — gerekirse `alternatif` kullan")
        ks.append(k); yaz(ks); print("eklendi", k["id"]); return 0
    if cmd == "imza" and len(a) >= 3:
        k = next((x for x in ks if x["id"] == a[1]), None)
        if not k:
            print("kayıt yok"); return 2
        yeni = a[2].strip()
        kisa = [x for x in (norm(p) for p in yeni.split("|")) if x and not imza_gecerli(x)]
        if kisa or not yeni:
            print(f"imza reddedildi: çok kısa/genel parça {kisa} — >= 8 karakter ya da >= 2 sözcük kullan"); return 2
        if k.get("imza") and k["imza"] != yeni:
            k.setdefault("eski_imza", []).append(k["imza"])
        k["imza"] = yeni
        yaz(ks); print("güncellendi", k["id"], "->", yeni); return 0
    if cmd in ("basarisiz", "alternatif", "kullanildi") and len(a) >= 2:
        k = next((x for x in ks if x["id"] == a[1]), None)
        if not k:
            print("kayıt yok"); return 2
        not_ = " ".join(a[2:])
        if cmd == "basarisiz":
            k.setdefault("basarisiz", []).append({"tarih": dt.date.today().isoformat(), "not": not_})
        elif cmd == "alternatif":
            k.setdefault("basarisiz", []).append({"tarih": dt.date.today().isoformat(), "not": "eski çözüm: " + k["cozum"]})
            k["cozum"] = not_
        else:
            k["isabet"] = k.get("isabet", 0) + (1 if not_ != "tutmadi" else 0)
        yaz(ks); print("güncellendi", k["id"]); return 0
    if cmd == "listele":
        for k in ks:
            if len(a) < 2 or k.get("alan") == a[1]:
                print(f"{k['id']} [{k.get('alan')}] {k['belirti'][:110]}")
        return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
