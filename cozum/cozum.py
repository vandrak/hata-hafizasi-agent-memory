"""cozum.py - error -> root cause -> fix memory. / Hata -> kok neden -> cozum hafizasi.

Each fix is learned once, then looked up first on every task. / Her cozum bir kez ogrenilir, sonra her isin basinda aranir.
Tool-agnostic CLI (standard library only): works with any coding agent that can run a shell command.
Araçtan bağımsız CLI (yalnız standart kütüphane): kabuk komutu çalıştırabilen her ajanla kullanılır.

Usage / Kullanim (python -X utf8 cozum.py ...):
  ara [--json] "<error text / belirti>"   search: exact signature first, then FTS5 BM25 top-15 + word similarity
                                          / imza, sonra FTS5 BM25 ilk 15 aday + sozcuk benzerligi; --json makine-okur
  istatistik [--json]                     record counts, project/general split, top hits, stale and low-Wilson records
  ekle --belirti "..." --imza "a|b" --kok "..." --cozum "..." [--alan x] [--etiket a,b] [--dogrulama "..."]
                                          add a record / kayit ekle (secrets are redacted / sirlar gizlenir)
  basarisiz <id> "<tried and failed + why>"   note a fix that did NOT work (do not retry) / tutmayan cozumu kaydet
  alternatif <id> "<new working fix>"      old fix becomes a failed note, new one is primary / yeni cozum birincil olur
  kullanildi <id> [ok|tutmadi]             hit counter / isabet sayaci
  imza <id> "<new|signature>"              replace signature; old one goes to `eski_imza` (nothing is deleted)
  sar -- <command ...>                     run a command; on a non-zero exit search the memory for its error and print
                                          the match to stderr; exit code is preserved. Works in every tool, no hook needed.
                                          Komutu calistirir; hata cikarsa hafizada arar; cikis kodu korunur.
  obsidian-aktar --kasa <folder> [--alt Hata-Hafizasi]    one .md note per record (YAML properties, wikilinks, MOC notes)
  obsidian-oku   --kasa <folder> [--alt ...] [--yaz]      take edits from the notes back (dry run unless --yaz)
  --dosya <path>                           (any command) use another JSONL, e.g. an in-repo docs/hata-cozumleri.jsonl; new ids follow its prefix / baska jsonl
  listele [alan] [--eski [gun]]            list records; --eski: not used/added for N days (default 180) / kayitlari listele
  imza-oner "<hata metni>"                 suggest signature parts (paths, numbers, hex, uuid, time are masked)
  kullanildi <id> ok|tutmadi               counts feed ranking: Wilson lower bound x age decay / siralama
  disa-aktar [--bicim jsonl|md] [--cikti f]  export (secrets + home paths masked) / dışa aktar
  ice-aktar <dosya.jsonl>                  import; duplicates (same normalized symptom) skipped, id clashes renumbered
  yinelenen                                list near-duplicate record pairs / yinelenen kayit ciftleri
  birlestir <hedef-id> <kaynak-id>         merge source into target (signatures, failed notes, counters)
  surum                                    print version
  --proje                                  (write commands) use the project file .hata-hafizasi/kayitlar.jsonl in the
                                           current directory instead of the global one. `ara`/`sar`/hook search both;
                                           project records win ties / proje kaydi esitlikte one gecer

Signature rule / Imza kurali: each `|` part matches on word boundaries and must be >= 8 chars or >= 2 words;
shorter parts only add to the similarity score. / Daha kisa parca yalniz benzerlik puanina katki verir.

Data / Veri: $COZUM_AGI_DIR/kayitlar.jsonl (default ~/.cozum-agi). Bad lines are skipped; writes are atomic and
serialized with a lock file; secret-looking text is redacted before it is stored.
"""
import contextlib, json, os, re, shutil, subprocess, sys, time, datetime as dt, tempfile
from difflib import SequenceMatcher

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import indeks, normal, yonet

__version__ = "1.1.0"

D = os.environ.get("COZUM_AGI_DIR") or os.path.join(os.path.expanduser("~"), ".cozum-agi")
F = os.path.join(D, "kayitlar.jsonl")
PROJE_YOLU = os.path.join(".hata-hafizasi", "kayitlar.jsonl")
BIRLESIK = True  # --dosya / --proje verilince yalnız F okunur


def proje_dosyasi(bas=None):
    """Çalışma dizininden yukarı doğru `.hata-hafizasi/kayitlar.jsonl` arar (COZUM_PROJE_DOSYASI önceliklidir)."""
    ortam = os.environ.get("COZUM_PROJE_DOSYASI")
    if ortam:
        return os.path.abspath(ortam) if os.path.exists(ortam) else None
    d = os.path.abspath(bas or os.getcwd())
    while True:
        yol = os.path.join(d, PROJE_YOLU)
        if os.path.isfile(yol):
            return yol
        ust = os.path.dirname(d)
        if ust == d:
            return None
        d = ust
TR = str.maketrans("çğıöşüâîÇĞİÖŞÜ", "cgiosuaicgiosu")
SIR_YERI = "***REDACTED***"


def norm(s):
    return re.sub(r"\s+", " ", (s or "").translate(TR).lower()).strip()


def oku(yol=None):
    """JSONL'u okur. BOM'u, bozuk satırı ve sözlük olmayan satırı atlar."""
    yol = yol or F
    out = []
    if os.path.exists(yol):
        with open(yol, encoding="utf-8-sig", errors="replace") as f:
            for ln in f:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    k = json.loads(ln)
                except ValueError:
                    continue
                if isinstance(k, dict):
                    out.append(k)
    return out


def oku_tum():
    """Arama için: genel dosya + (varsa) proje dosyası. Proje kayıtları `_kapsam: proje` taşır (diske yazılmaz)."""
    ks = oku()
    pf = proje_dosyasi() if BIRLESIK else None
    if pf and os.path.abspath(pf) != os.path.abspath(F):
        ks += [dict(k, _kapsam="proje") for k in oku(pf)]
    return ks


_OKU_TUM_OZGUN = oku_tum


def yaz(kayitlar):
    """Atomik yazım. Windows'ta da LF yazar; os.replace başka süreç dosyayı açıksa birkaç kez dener."""
    os.makedirs(os.path.dirname(os.path.abspath(F)), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(F)), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        for k in kayitlar:
            f.write(json.dumps(k, ensure_ascii=False) + "\n")
    for deneme in range(10):
        try:
            os.replace(tmp, F)
            return
        except PermissionError:
            time.sleep(0.1 * (deneme + 1))
    os.replace(tmp, F)


@contextlib.contextmanager
def kilit(sure=10.0, bayat=30.0):
    """oku-degistir-yaz döngüsünü süreçler arasında sıralar (kayıp güncellemeyi önler)."""
    yol = F + ".kilit"
    os.makedirs(os.path.dirname(os.path.abspath(F)), exist_ok=True)
    bitis = time.time() + sure
    while True:
        try:
            os.close(os.open(yol, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(yol) > bayat:
                    os.remove(yol)  # çöken süreçten kalan kilit
                    continue
            except OSError:
                pass
            if time.time() > bitis:
                raise TimeoutError("kayıt dosyası kilitli: " + yol)
            time.sleep(0.05)
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            os.remove(yol)


# Kayda sır girmesin (ogrenen.js SIR_DESENLERI'nin özü).
SIR = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)"), SIR_YERI),
    (re.compile(r"\b(?:sk|rk|pk)[-_][A-Za-z0-9_-]{16,}"), SIR_YERI),
    (re.compile(r"\b(?:gh[pousr]_|github_pat_|glpat-|hf_|npm_|atkn_)[A-Za-z0-9_-]{16,}"), SIR_YERI),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{20,}|\bAKIA[0-9A-Z]{16}\b|\bxox[abprs]-[A-Za-z0-9-]{10,}"), SIR_YERI),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]*"), SIR_YERI),
    (re.compile(r"\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{12,}", re.I), r"\1 " + SIR_YERI),
    (re.compile(r"(://[^\s/:@]+):[^\s/@]+@"), r"\1:" + SIR_YERI + "@"),
    (re.compile(r"((?:password|passwd|parola|[sş]ifre|token|api[_ -]?key|secret|pwd)[\"']?\s*[:=]\s*[\"']?)(?!\*\*\*)[^\s\"',;}]+", re.I),
     r"\1" + SIR_YERI),
]


PRIVATE = re.compile(r"<private>[\s\S]*?(?:</private>|$)", re.I)  # <private>...</private> arası kayda girmez


def gizle(metin):
    metin = PRIVATE.sub(SIR_YERI, metin)
    for rx, yeni in SIR:
        metin = rx.sub(yeni, metin)
    return metin


def kayit_gizle(k):
    """Kaydın metin alanlarındaki sırları gizler; değişen alan adlarını döndürür."""
    degisen = []
    for alan in ("belirti", "imza", "kok", "cozum", "dogrulama"):
        if isinstance(k.get(alan), str):
            yeni = gizle(k[alan])
            if yeni != k[alan]:
                k[alan] = yeni
                degisen.append(alan)
    for b in k.get("basarisiz", []) or []:
        if isinstance(b, dict) and isinstance(b.get("not"), str):
            yeni = gizle(b["not"])
            if yeni != b["not"]:
                b["not"] = yeni
                degisen.append("basarisiz")
    return degisen


def kelimeler(s):
    """Yol/sayı/hex gibi değişken parçalar maskelendikten sonra sözcük kümesi."""
    return {w for w in re.split(r"[^a-z0-9_]+", norm(normal.yer_tutucusuz(normal.maskele(s)))) if len(w) > 2}


def etiket_metin(k):
    """`etiket` virgüllü metin (çözüm ağı) ya da liste (repo içi kayıtlar) olabilir."""
    e = k.get("etiket", "")
    return " ".join(str(x) for x in e) if isinstance(e, list) else str(e or "")


def _proje_dosyasi_mi():
    return os.path.normpath(F).endswith(os.path.normpath(PROJE_YOLU))


def yeni_id(ks, varsayilan="C"):
    """Dosyadaki en sık id önekini (C/SPA/AK/MRK...) izler; boşsa C (proje dosyasında P)."""
    sayac = {}
    for k in ks:
        m = re.match(r"^([A-Za-z]+)-?(\d+)$", str(k.get("id", "")))
        if m:
            sayac.setdefault(m.group(1), []).append(int(m.group(2)))
    pre = max(sayac, key=lambda x: len(sayac[x])) if sayac else varsayilan
    return f"{pre}{max(sayac.get(pre, [0])) + 1:03d}"


def imza_gecerli(imza):
    """Kesin eşleşme için yeterince özgül mü: >= 8 karakter ya da >= 2 sözcük."""
    return len(imza) >= 8 or len(imza.split()) >= 2


def imza_var(imza, n):
    return re.search(r"(?<![a-z0-9])" + re.escape(imza) + r"(?![a-z0-9])", n) is not None


def puanla(k, metin):
    n = norm(metin)
    kisa = ""
    imzalar = k.get("imza") or ""
    for imza in (imzalar if isinstance(imzalar, str) else "").split("|"):
        imza = norm(imza)
        if not imza:
            continue
        if imza_gecerli(imza):
            if imza_var(imza, n):
                return 1.0
        else:
            kisa += " " + imza
    a, b = kelimeler(metin), kelimeler(str(k.get("belirti", "")) + " " + etiket_metin(k) + kisa)
    if not a or not b:
        return 0.0
    j = len(a & b) / len(a | b)
    nm = norm(normal.maskele(metin))
    bm = norm(normal.maskele(str(k.get("belirti", ""))))
    return max(j, SequenceMatcher(None, nm[:300], bm[:300]).ratio() * 0.6)


def _sirala(puanli):
    return sorted(puanli, key=lambda x: (-round(x[0], 2), x[1].get("_kapsam") != "proje", -yonet.guven(x[1])))


def _arama_kaynaklari():
    ks = [(F, None)]
    pf = proje_dosyasi() if BIRLESIK else None
    if pf and os.path.abspath(pf) != os.path.abspath(F):
        ks.append((pf, "proje"))
    return ks


def lineer_ara(metin, esik=0.34, en_cok=3):
    """Eski davranış: tüm kayıtları okuyup puanlar (FTS5 yokken ya da oku_tum değiştirilmişken kullanılır)."""
    r = _sirala((puanla(k, metin), k) for k in oku_tum())
    return [(p, k) for p, k in r if p >= esik][:en_cok]


def ara(metin, esik=0.34, en_cok=3):
    """Önce kesin imza + FTS5 BM25 ilk 15 aday, sonra eşleşme puanı (2 hane), eşitlikte proje kaydı,
    sonra güven (Wilson x yaşlanma). FTS5 yoksa lineer taramaya sessiz düşer."""
    if oku_tum is not _OKU_TUM_OZGUN:
        return lineer_ara(metin, esik, en_cok)
    adaylar = indeks.ara_adaylari(metin, _arama_kaynaklari())
    if adaylar is None:
        return lineer_ara(metin, esik, en_cok)
    r = _sirala((puanla(k, metin), k) for k in adaylar)
    return [(p, k) for p, k in r if p >= esik][:en_cok]


DUSUK_WILSON = 0.30


def istatistik(kayitlar=None):
    """Kayıt dağılımı, en sık vuran 5 kayıt, 180+ gün bayat ve düşük Wilson puanlı kayıtlar."""
    ks = oku_tum() if kayitlar is None else kayitlar
    alan, kapsam = {}, {"genel": 0, "proje": 0}
    bayat, dusuk = [], []
    for k in ks:
        a = str(k.get("alan") or "genel")
        alan[a] = alan.get(a, 0) + 1
        kapsam["proje" if k.get("_kapsam") == "proje" else "genel"] += 1
        if yonet.eski_mi(k, 180):
            bayat.append(str(k.get("id", "?")))
        iyi, kotu = int(k.get("isabet") or 0), int(k.get("tutmadi") or 0)
        if iyi + kotu > 0 and yonet.wilson(iyi, kotu) < DUSUK_WILSON:
            dusuk.append(str(k.get("id", "?")))
    kullananlar = [k for k in ks if int(k.get("isabet") or 0) > 0]
    en_sik = sorted(kullananlar, key=lambda k: (-int(k.get("isabet") or 0), -int(k.get("tutmadi") or 0),
                                                 str(k.get("id", ""))))[:5]
    return {
        "toplam": len(ks),
        "alan": dict(sorted(alan.items())),
        "kapsam": kapsam,
        "en_sik": [{"id": str(k.get("id", "?")), "isabet": int(k.get("isabet") or 0),
                    "tutmadi": int(k.get("tutmadi") or 0), "belirti": str(k.get("belirti", ""))[:120]}
                   for k in en_sik],
        "bayat_180": bayat,
        "dusuk_wilson": dusuk,
        "dusuk_wilson_esigi": DUSUK_WILSON,
    }


def istatistik_metni(st):
    satir = [f"toplam: {st['toplam']} kayıt",
             f"kapsam: genel {st['kapsam']['genel']}, proje {st['kapsam']['proje']}",
             "alan: " + (", ".join(f"{a} {n}" for a, n in st["alan"].items()) or "yok"),
             "en sık vuran 5:"]
    satir += [f"  [{x['id']}] isabet {x['isabet']}/tutmadı {x['tutmadi']} — {x['belirti']}" for x in st["en_sik"]] or ["  yok"]
    satir.append(f"180+ gün bayat ({len(st['bayat_180'])}): " + (", ".join(st["bayat_180"]) or "yok"))
    satir.append(f"düşük Wilson < {st['dusuk_wilson_esigi']:.2f} ({len(st['dusuk_wilson'])}): " + (", ".join(st["dusuk_wilson"]) or "yok"))
    return "\n".join(satir)


def bicim(p, k):
    ek = ""
    if k.get("isabet") or k.get("tutmadi"):
        ek += f", işe yaradı {int(k.get('isabet') or 0)}/tutmadı {int(k.get('tutmadi') or 0)}"
    if k.get("_kapsam") == "proje":
        ek += ", proje"
    s = f"[{k.get('id', '?')}] ({k.get('alan','genel')}, eşleşme {p:.2f}{ek}) {k.get('belirti', '')}\n  kök: {k.get('kok','')}\n  ÇÖZÜM: {k.get('cozum', '')}"
    if k.get("dogrulama"):
        s += f"\n  doğrula: {k['dogrulama']}"
    for b in k.get("basarisiz", []):
        s += f"\n  TUTMADI (tekrar deneme): {b.get('not', '')}"
    return s


def sar(komut, cikti=None, hata=None):
    """Komutu çalıştırır, çıktısını aynen geçirir; sıfır dışı çıkışta hafızada arar. Çıkış kodunu döndürür."""
    cikti = cikti or sys.stdout
    hata = hata or sys.stderr
    exe = shutil.which(komut[0]) or komut[0]
    try:
        r = subprocess.run([exe] + list(komut[1:]), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as e:
        print(f"sar: komut çalışmadı: {e}", file=hata)
        r = None
        rc, metin = 127, str(e)
    else:
        o, e = (x.decode("utf-8", errors="replace") for x in (r.stdout, r.stderr))
        cikti.write(o)
        hata.write(e)
        rc, metin = r.returncode, e + "\n" + o
    if rc != 0:
        bul = ara(metin[-6000:], esik=0.5, en_cok=2)
        if bul:
            print("Çözüm ağı bu hataya benzer kayıt buldu — önce bunu uygula, TUTMADI satırlarını tekrar deneme:", file=hata)
            print("\n".join(bicim(p, k) for p, k in bul), file=hata)
        else:
            print("Çözüm ağı: eşleşme yok — çözünce `cozum.py ekle` ile kaydet.", file=hata)
    return rc


def secenekler(a, bas=1):
    o, i = {}, bas
    while i < len(a):
        if a[i].startswith("--") and i + 1 < len(a):
            o[a[i][2:]] = a[i + 1]
            i += 2
        else:
            i += 1
    return o


def main(a):
    for akis in (sys.stdout, sys.stderr, sys.stdin):
        with contextlib.suppress(Exception):
            akis.reconfigure(encoding="utf-8", errors="replace")
    if not a:
        print(__doc__)
        return 0
    global F, BIRLESIK
    a = list(a)
    if "--proje" in a:
        a.remove("--proje")
        F = proje_dosyasi() or os.path.abspath(PROJE_YOLU)
        BIRLESIK = False
    if "--dosya" in a:
        i = a.index("--dosya")
        if i + 1 >= len(a):
            print("--dosya <yol> gerekli")
            return 2
        F = os.path.abspath(a[i + 1])
        BIRLESIK = False
        del a[i:i + 2]
        if not a:
            print(__doc__)
            return 0
    cmd = a[0]
    if cmd == "ara":
        arg = a[1:]
        json_cikti = "--json" in arg
        if json_cikti:
            arg = [x for x in arg if x != "--json"]
        r = ara(" ".join(arg), esik=0.2, en_cok=5)
        if json_cikti:
            print(json.dumps([{"id": str(k.get("id", "?")), "puan": round(p, 2),
                               "kapsam": k.get("_kapsam") or "genel", "cozum": k.get("cozum", ""),
                               "basarisiz": [b.get("not", "") if isinstance(b, dict) else str(b)
                                             for b in (k.get("basarisiz") or [])]}
                              for p, k in r], ensure_ascii=False))
        else:
            print("\n".join(bicim(p, k) for p, k in r) or "no match / eşleşme yok — after solving, record it with `ekle`")
        return 0
    if cmd == "istatistik":
        st = istatistik()
        if "--json" in a[1:]:
            print(json.dumps(st, ensure_ascii=False))
        else:
            print(istatistik_metni(st))
        return 0
    if cmd == "sar":
        komut = a[1:]
        if komut[:1] == ["--"]:
            komut = komut[1:]
        if not komut:
            print("kullanım: cozum.py sar -- <komut ...>")
            return 2
        return sar(komut)
    if cmd == "surum":
        print(__version__)
        return 0
    if cmd == "imza-oner":
        oneri = normal.imza_oner(" ".join(a[1:]))
        print("\n".join(oneri) or "uygun parça yok (>= 8 karakter, değişken parçalar dışında)")
        return 0
    if cmd == "listele":
        eski = None
        if "--eski" in a:
            i = a.index("--eski")
            eski = 180
            if i + 1 < len(a) and a[i + 1].isdigit():
                eski = int(a[i + 1])
                del a[i + 1]
            del a[i]
        for k in oku_tum():
            if len(a) >= 2 and k.get("alan") != a[1]:
                continue
            if eski is not None and not yonet.eski_mi(k, eski):
                continue
            gun = yonet.yas_gun(k)
            ek = f" ({gun} gün)" if eski is not None and gun is not None else ""
            print(f"{k.get('id')} [{k.get('alan')}] {str(k.get('belirti', ''))[:110]}{ek}")
        return 0
    if cmd == "disa-aktar":
        o = secenekler(a)
        fmt = o.get("bicim", "jsonl")
        if fmt not in ("jsonl", "md"):
            print("--bicim jsonl|md")
            return 2

        def temizle(k):
            k = json.loads(json.dumps(k, ensure_ascii=False))
            k.pop("_kapsam", None)
            kayit_gizle(k)
            for alan in ("belirti", "imza", "kok", "cozum", "dogrulama"):
                if isinstance(k.get(alan), str):
                    k[alan] = normal.kisisel_yol_gizle(k[alan])
            for b in k.get("basarisiz") or []:
                if isinstance(b, dict) and isinstance(b.get("not"), str):
                    b["not"] = normal.kisisel_yol_gizle(b["not"])
            return k
        ks = oku_tum()
        metin = (yonet.disa_jsonl if fmt == "jsonl" else yonet.disa_md)(ks, temizle)
        if o.get("cikti") and o["cikti"] != "-":
            with open(o["cikti"], "w", encoding="utf-8", newline="\n") as f:
                f.write(metin)
            print(f"disa-aktar: {len(ks)} kayıt -> {o['cikti']}")
        else:
            sys.stdout.write(metin)
        return 0
    if cmd == "yinelenen":
        cift = yonet.yinelenenler(oku_tum(), norm, normal.maskele, normal.yer_tutucusuz)
        for s, x, y in cift:
            print(f"{x} ~ {y} (benzerlik {s:.2f})  birleştirmek için: cozum.py birlestir {x} {y}")
        if not cift:
            print("yinelenen aday yok")
        return 0
    if cmd in ("obsidian-aktar", "obsidian-oku"):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import obsidian
        o = secenekler(a)
        if not o.get("kasa"):
            print("--kasa <klasör> gerekli")
            return 2
        alt = o.get("alt", "Hata-Hafizasi")
        if cmd == "obsidian-aktar":
            r = obsidian.aktar(oku(), o["kasa"], alt)
            print(f"obsidian-aktar: {r['yazilan']} not yazıldı, {r['ayni']} değişmedi, {r['yetim']} yetim not, {r['gizlenen']} sır gizlendi -> {r['klasor']}")
            return 0
        with kilit():
            yeni, rapor = obsidian.oku_notlar(oku(), o["kasa"], alt)
            for s in rapor:
                print(s)
            if "--yaz" in a and any(s.startswith("uygulandı") for s in rapor):
                yaz(yeni)
                print("kayıtlar.jsonl güncellendi")
            elif any(s.startswith("uygulandı") for s in rapor):
                print("(kuru çalışma: --yaz ile uygulanır)")
        return 0
    if cmd not in ("ekle", "imza", "basarisiz", "alternatif", "kullanildi", "ice-aktar", "birlestir"):
        print(__doc__)
        return 2
    try:
        with kilit():
            return degistir(cmd, a)
    except TimeoutError as e:
        print(e)
        return 3


def degistir(cmd, a):
    ks = oku()
    if cmd == "ice-aktar":
        if len(a) < 2 or not os.path.isfile(a[1]):
            print("kullanım: cozum.py ice-aktar <dosya.jsonl>")
            return 2
        gelen = []
        with open(a[1], encoding="utf-8-sig", errors="replace") as f:
            for ln in f:
                with contextlib.suppress(ValueError):
                    k = json.loads(ln)
                    if isinstance(k, dict):
                        gelen.append(k)
        e, at, ck = yonet.ice_al(ks, gelen, kayit_gizle, norm, normal.maskele, yeni_id)
        yaz(ks)
        print(f"ice-aktar: {e} eklendi, {at} atlandı (yinelenen ya da eksik alan), {ck} kaydın id'si çakıştığı için yeniden numaralandı")
        return 0
    if cmd == "birlestir" and len(a) >= 3:
        hedef = next((x for x in ks if x.get("id") == a[1]), None)
        kaynak = next((x for x in ks if x.get("id") == a[2]), None)
        if not hedef or not kaynak or hedef is kaynak:
            print("kayıt yok ya da aynı kayıt")
            return 2
        yonet.birlestir(hedef, kaynak)
        ks.remove(kaynak)
        yaz(ks)
        print(f"birleştirildi: {a[2]} -> {a[1]}")
        return 0
    if cmd == "ekle":
        o = secenekler(a)
        for z in ("belirti", "cozum"):
            if not o.get(z):
                print(f"--{z} required / zorunlu")
                return 2
        kisa = [x for x in (norm(p) for p in o.get("imza", "").split("|")) if x and not imza_gecerli(x)]
        if kisa:
            print(f"imza reddedildi: çok kısa/genel parça {kisa} — >= 8 karakter ya da >= 2 sözcük kullan")
            return 2
        if not o.get("imza"):
            oneri = normal.imza_oner(o["belirti"], en_cok=2)
            if oneri:
                o["imza"] = "|".join(oneri)
                print(f"imza verilmedi, belirtiden türetildi: {o['imza']}")
        k = {"id": yeni_id(ks, "P" if _proje_dosyasi_mi() else "C"), "tarih": dt.date.today().isoformat(), "alan": o.get("alan", "genel"),
             "belirti": o["belirti"], "imza": o.get("imza", ""), "kok": o.get("kok", ""), "cozum": o["cozum"],
             "dogrulama": o.get("dogrulama", ""), "etiket": o.get("etiket", ""), "basarisiz": [], "isabet": 0}
        gizlenen = kayit_gizle(k)
        if gizlenen:
            print(f"uyarı: sır gibi görünen metin gizlendi ({', '.join(gizlenen)})", file=sys.stderr)
        benzer = ara(k["belirti"] + " " + k["imza"], esik=0.6, en_cok=1)
        if benzer:
            print(f"uyarı: benzer kayıt var {benzer[0][1]['id']} — gerekirse `alternatif` kullan")
        ks.append(k)
        yaz(ks)
        print("eklendi", k["id"])
        return 0
    if cmd == "imza" and len(a) >= 3:
        k = next((x for x in ks if x.get("id") == a[1]), None)
        if not k:
            print("kayıt yok")
            return 2
        yeni = a[2].strip()
        kisa = [x for x in (norm(p) for p in yeni.split("|")) if x and not imza_gecerli(x)]
        if kisa or not yeni:
            print(f"imza reddedildi: çok kısa/genel parça {kisa} — >= 8 karakter ya da >= 2 sözcük kullan")
            return 2
        if k.get("imza") and k["imza"] != yeni:
            k.setdefault("eski_imza", []).append(k["imza"])
        k["imza"] = yeni
        yaz(ks)
        print("güncellendi", k["id"], "->", yeni)
        return 0
    if cmd in ("basarisiz", "alternatif", "kullanildi") and len(a) >= 2:
        k = next((x for x in ks if x.get("id") == a[1]), None)
        if not k:
            print("kayıt yok")
            return 2
        not_ = gizle(" ".join(a[2:]))
        if cmd == "basarisiz":
            k.setdefault("basarisiz", []).append({"tarih": dt.date.today().isoformat(), "not": not_})
            k["tutmadi"] = int(k.get("tutmadi") or 0) + 1
        elif cmd == "alternatif":
            k.setdefault("basarisiz", []).append({"tarih": dt.date.today().isoformat(), "not": "eski çözüm: " + str(k.get("cozum", ""))})
            k["cozum"] = not_
            k["isabet"], k["tutmadi"] = 0, 0  # yeni çözüm sıfırdan ölçülür
        else:
            if not_.strip().lower() == "tutmadi":
                k["tutmadi"] = int(k.get("tutmadi") or 0) + 1
            else:
                k["isabet"] = int(k.get("isabet") or 0) + 1
            k["son_kullanim"] = dt.date.today().isoformat()
        if cmd in ("basarisiz", "alternatif"):
            k["son_kullanim"] = dt.date.today().isoformat()
        yaz(ks)
        print("güncellendi", k["id"])
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
