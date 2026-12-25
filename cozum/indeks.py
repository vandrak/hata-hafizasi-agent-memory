"""indeks.py - kayitlar.jsonl yaninda SQLite FTS5 (BM25) arama indeksi. Yalniz standart kütüphane.

Kanonik kaynak JSONL dosyasidir; yanindaki `.kayitlar.fts.sqlite` turetilmis onbellektir. JSONL'in
mtime/boyutu degisince ilk aramada otomatik yeniden kurulur. FTS5 derlemede yoksa ya da sqlite hata
verirse cagiran taraf sessizce lineer taramaya duser (`ara_adaylari` None dondurur).
"""
import json
import os
import re
import sqlite3
import time

SURUM = 1
SINIR = 15

TR = str.maketrans("çğıöşüâîÇĞİÖŞÜ", "cgiosuaicgiosu")


def norm(s):
    return re.sub(r"\s+", " ", (s or "").translate(TR).lower()).strip()


def kelimeler(s):
    import normal
    return {w for w in re.split(r"[^a-z0-9_]+", norm(normal.yer_tutucusuz(normal.maskele(s)))) if len(w) > 2}


def etiket_metin(k):
    e = k.get("etiket", "")
    return " ".join(str(x) for x in e) if isinstance(e, list) else str(e or "")


def _imza_gecerli(imza):
    return len(imza) >= 8 or len(imza.split()) >= 2


def _imza_var(imza, n):
    return re.search(r"(?<![a-z0-9])" + re.escape(imza) + r"(?![a-z0-9])", n) is not None


def _imza_parcalari(k):
    """(gecerli normalize imza parcalari, kisa parcalardan olusan metin) dondurur."""
    gecerli, kisa = [], ""
    imzalar = k.get("imza") or ""
    for imza in (imzalar if isinstance(imzalar, str) else "").split("|"):
        imza = norm(imza)
        if not imza:
            continue
        if _imza_gecerli(imza):
            gecerli.append(imza)
        else:
            kisa += " " + imza
    return gecerli, kisa


def indeks_yolu(jsonl_yolu):
    """kayitlar.jsonl -> ayni dizinde .kayitlar.fts.sqlite"""
    d, b = os.path.split(os.path.abspath(jsonl_yolu))
    kok = b[:-6] if b.lower().endswith(".jsonl") else os.path.splitext(b)[0]
    return os.path.join(d, "." + kok + ".fts.sqlite")


_FTS5 = None


def fts5_var():
    """Bu Python/sqlite derlemesi FTS5 destekliyor mu (bir kez olculur)."""
    global _FTS5
    if _FTS5 is None:
        try:
            con = sqlite3.connect(":memory:")
            try:
                con.execute("CREATE VIRTUAL TABLE t USING fts5(x)")
            finally:
                con.close()
            _FTS5 = True
        except sqlite3.Error:
            _FTS5 = False
    return _FTS5


def _oku_jsonl(yol):
    out = []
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


def _kur(yol, db_yolu):
    """JSONL'dan yan indeksi sifirdan kurar ve atomik olarak yerine koyar."""
    kayitlar = _oku_jsonl(yol)
    st = os.stat(yol)
    os.makedirs(os.path.dirname(os.path.abspath(db_yolu)), exist_ok=True)
    tmp = "%s.%d.%d.tmp" % (db_yolu, os.getpid(), time.time_ns())
    con = None
    try:
        con = sqlite3.connect(tmp)
        con.execute("CREATE TABLE meta(anahtar TEXT PRIMARY KEY, deger TEXT)")
        con.execute("CREATE TABLE kayitlar(sira INTEGER PRIMARY KEY, veri TEXT NOT NULL, imzalar TEXT NOT NULL)")
        con.execute("CREATE VIRTUAL TABLE kayitlar_fts USING fts5(tokens, content='', tokenize='unicode61')")
        for sira, k in enumerate(kayitlar, 1):
            gecerli, kisa = _imza_parcalari(k)
            tokenler = kelimeler(str(k.get("belirti", "")) + " " + etiket_metin(k) + kisa)
            con.execute("INSERT INTO kayitlar(sira, veri, imzalar) VALUES (?, ?, ?)",
                        (sira, json.dumps(k, ensure_ascii=False), "\n".join(gecerli)))
            con.execute("INSERT INTO kayitlar_fts(rowid, tokens) VALUES (?, ?)", (sira, " ".join(sorted(tokenler))))
        con.executemany("INSERT INTO meta(anahtar, deger) VALUES (?, ?)", [
            ("kaynak", os.path.abspath(yol)),
            ("mtime_ns", str(st.st_mtime_ns)),
            ("boyut", str(st.st_size)),
            ("surum", str(SURUM)),
        ])
        con.commit()
        con.close()
        con = None
        for deneme in range(5):
            try:
                os.replace(tmp, db_yolu)
                break
            except PermissionError:
                if deneme == 4:
                    raise
                time.sleep(0.02 * (deneme + 1))
    finally:
        if con is not None:
            con.close()
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def _taze_mi(con, yol):
    try:
        meta = dict(con.execute("SELECT anahtar, deger FROM meta"))
    except sqlite3.Error:
        return False
    try:
        st = os.stat(yol)
    except OSError:
        return False
    return (meta.get("kaynak") == os.path.abspath(yol)
            and meta.get("mtime_ns") == str(st.st_mtime_ns)
            and meta.get("boyut") == str(st.st_size)
            and meta.get("surum") == str(SURUM))


def _hazir_baglan(yol):
    """Guncel indekse acik baglanti dondurur; gerekirse yeniden kurar. Basarisizsa None."""
    db = indeks_yolu(yol)
    if os.path.exists(db):
        try:
            con = sqlite3.connect(db)
        except sqlite3.Error:
            con = None
        if con is not None:
            if _taze_mi(con, yol):
                return con
            con.close()
    _kur(yol, db)
    con = sqlite3.connect(db)
    if _taze_mi(con, yol):
        return con
    con.close()
    return None


def kaynak_adaylari(yol, kapsam, metin, sinir=SINIR):
    """Tek JSONL icin aday kayitlari dondurur: kesin imza eslesmeleri + FTS5 BM25 ilk `sinir` kayit.
    FTS5 yoksa ya da hata olursa None (cagiran lineer taramaya duser)."""
    if not fts5_var():
        return None
    if not os.path.isfile(yol):
        return []
    try:
        con = _hazir_baglan(yol)
        if con is None:
            return None
        try:
            nm = norm(metin)
            sirali = set()
            for sira, imzalar in con.execute("SELECT sira, imzalar FROM kayitlar"):
                for parca in (imzalar or "").split("\n"):
                    if parca and _imza_var(parca, nm):
                        sirali.add(sira)
                        break
            tokenler = sorted(t for t in kelimeler(metin) if re.search(r"[a-z0-9]", t))
            if tokenler:
                sorgu = " OR ".join('"' + t + '"' for t in tokenler)
                for (sira,) in con.execute(
                        "SELECT rowid FROM kayitlar_fts WHERE kayitlar_fts MATCH ? "
                        "ORDER BY bm25(kayitlar_fts) LIMIT ?", (sorgu, int(sinir))):
                    sirali.add(sira)
            out = []
            if sirali:
                yer = ",".join("?" * len(sirali))
                for (veri,) in con.execute("SELECT veri FROM kayitlar WHERE sira IN (%s)" % yer, tuple(sirali)):
                    k = json.loads(veri)
                    if kapsam:
                        k["_kapsam"] = kapsam
                    out.append(k)
            return out
        finally:
            con.close()
    except (sqlite3.Error, OSError, ValueError):
        return None


def ara_adaylari(metin, kaynaklar, sinir=SINIR):
    """kaynaklar: [(jsonl_yolu, kapsam_ya_da_None), ...]. Tum kaynaklar adaylarini uretemezse None."""
    if not fts5_var():
        return None
    if not any(yol and os.path.isfile(yol) for yol, _ in kaynaklar):
        return []
    out = []
    for yol, kapsam in kaynaklar:
        kayitlar = kaynak_adaylari(yol, kapsam, metin, sinir)
        if kayitlar is None:
            return None
        out.extend(kayitlar)
    return out
