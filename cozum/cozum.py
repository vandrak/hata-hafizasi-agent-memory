"""cozum.py - error -> root cause -> fix memory. / Hata -> kok neden -> cozum hafizasi.

Each fix is learned once, then looked up first on every task. / Her cozum bir kez ogrenilir, sonra her isin basinda aranir.
Tool-agnostic CLI (standard library only): works with any coding agent that can run a shell command.
Araçtan bağımsız CLI (yalnız standart kütüphane): kabuk komutu çalıştırabilen her ajanla kullanılır.

Usage / Kullanim (python -X utf8 cozum.py ...):
  ara "<error text / belirti>"            search: exact signature first, then word similarity / imza, sonra sozcuk benzerligi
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
  listele [alan]                           list records / kayitlari listele

Signature rule / Imza kurali: each `|` part matches on word boundaries and must be >= 8 chars or >= 2 words;
shorter parts only add to the similarity score. / Daha kisa parca yalniz benzerlik puanina katki verir.

Data / Veri: $COZUM_AGI_DIR/kayitlar.jsonl (default ~/.cozum-agi). Bad lines are skipped; writes are atomic and
serialized with a lock file; secret-looking text is redacted before it is stored.
"""
import contextlib, json, os, re, shutil, subprocess, sys, time, datetime as dt, tempfile
from difflib import SequenceMatcher

D = os.environ.get("COZUM_AGI_DIR") or os.path.join(os.path.expanduser("~"), ".cozum-agi")
F = os.path.join(D, "kayitlar.jsonl")
TR = str.maketrans("çğıöşüâîÇĞİÖŞÜ", "cgiosuaicgiosu")
SIR_YERI = "***REDACTED***"


def norm(s):
    return re.sub(r"\s+", " ", (s or "").translate(TR).lower()).strip()


def oku():
    """JSONL'u okur. BOM'u, bozuk satırı ve sözlük olmayan satırı atlar."""
    out = []
    if os.path.exists(F):
        with open(F, encoding="utf-8-sig", errors="replace") as f:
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


PRIVATE = re.compile(r"<private>[\s\S]*?(?:</private>|$)", re.I)  # claude-mem'deki <private> blok kuralı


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
    return max(j, SequenceMatcher(None, n[:300], norm(str(k.get("belirti", "")))[:300]).ratio() * 0.6)


def ara(metin, esik=0.34, en_cok=3):
    r = sorted(((puanla(k, metin), k) for k in oku()), key=lambda x: -x[0])
    return [(p, k) for p, k in r if p >= esik][:en_cok]


def bicim(p, k):
    s = f"[{k.get('id', '?')}] ({k.get('alan','genel')}, eşleşme {p:.2f}) {k.get('belirti', '')}\n  kök: {k.get('kok','')}\n  ÇÖZÜM: {k.get('cozum', '')}"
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
    global F
    a = list(a)
    if "--dosya" in a:
        i = a.index("--dosya")
        if i + 1 >= len(a):
            print("--dosya <yol> gerekli")
            return 2
        F = os.path.abspath(a[i + 1])
        del a[i:i + 2]
        if not a:
            print(__doc__)
            return 0
    cmd = a[0]
    if cmd == "ara":
        r = ara(" ".join(a[1:]), esik=0.2, en_cok=5)
        print("\n".join(bicim(p, k) for p, k in r) or "no match / eşleşme yok — after solving, record it with `ekle`")
        return 0
    if cmd == "sar":
        komut = a[1:]
        if komut[:1] == ["--"]:
            komut = komut[1:]
        if not komut:
            print("kullanım: cozum.py sar -- <komut ...>")
            return 2
        return sar(komut)
    if cmd == "listele":
        ks = oku()
        for k in ks:
            if len(a) < 2 or k.get("alan") == a[1]:
                print(f"{k.get('id')} [{k.get('alan')}] {str(k.get('belirti', ''))[:110]}")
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
    if cmd not in ("ekle", "imza", "basarisiz", "alternatif", "kullanildi"):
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
        k = {"id": yeni_id(ks), "tarih": dt.date.today().isoformat(), "alan": o.get("alan", "genel"),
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
        elif cmd == "alternatif":
            k.setdefault("basarisiz", []).append({"tarih": dt.date.today().isoformat(), "not": "eski çözüm: " + str(k.get("cozum", ""))})
            k["cozum"] = not_
        else:
            k["isabet"] = k.get("isabet", 0) + (1 if not_ != "tutmadi" else 0)
        yaz(ks)
        print("güncellendi", k["id"])
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
