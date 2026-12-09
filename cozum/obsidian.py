"""obsidian.py - cozum kayitlari <-> Obsidian notlari. Yalniz standart kutuphane.

Her kayit `<kasa>/<alt>/<id>.md` olur:
  - YAML ozellikleri (Properties; Dataview ile sorgulanir): id, tags, alan, tarih, isabet, durum, imza, aliases, hh_ozet
  - baslik = belirti; bolumler: Kök neden / Çözüm / Doğrulama / Tutmayanlar / İlişkili
  - `[[...]]` baglantilari: alan indeks notu (MOC <alan>), ayni etiketi paylasan kayitlar
  - `## Notlar` bolumu ve sonrasi kullanicinindir; yeniden aktarimda korunur.
`hh_ozet` aktarim anindaki kayit ozetidir (3 yonlu karsilastirma tabani): not ve JSONL'dan yalniz biri degistiyse
degisiklik uygulanir; ikisi de degistiyse JSONL esas alinir ve fark raporlanir.
"""
import hashlib, json, os, re, datetime as dt

BOS = "_(yok)_"
NOT_BASLIK = "## Notlar"
BOLUMLER = (("kok", "## Kök neden"), ("cozum", "## Çözüm"), ("dogrulama", "## Doğrulama"), ("basarisiz", "## Tutmayanlar"))
ALANLAR = ("belirti", "imza", "kok", "cozum", "dogrulama")


def _bir_satir(s):
    return " ".join(str(s or "").split())


def _kanon(k):
    """Karşılaştırmada kullanılan, biçimden bağımsız kayıt içeriği."""
    bas = []
    for b in k.get("basarisiz", []) or []:
        if isinstance(b, dict):
            bas.append([str(b.get("tarih", "")).strip(), _bir_satir(b.get("not", ""))])
    return {"belirti": _bir_satir(k.get("belirti")), "imza": str(k.get("imza") or "").strip(),
            "kok": str(k.get("kok") or "").strip(), "cozum": str(k.get("cozum") or "").strip(),
            "dogrulama": str(k.get("dogrulama") or "").strip(), "basarisiz": bas}


def ozet(k):
    return hashlib.sha1(json.dumps(_kanon(k), sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]


def _dosya_adi(s):
    return re.sub(r"[\\/:*?\"<>|#^\[\]]+", "-", str(s)).strip(" .-") or "genel"


def _etiket(s):
    t = re.sub(r"[^\w/-]+", "", str(s).strip().lower().replace(" ", "-"), flags=re.U).strip("-/")
    return ("e-" + t) if t.isdigit() else t


def _etiketler(k):
    e = k.get("etiket", "")
    parcalar = e if isinstance(e, list) else str(e or "").split(",")
    return [t for t in (_etiket(p) for p in parcalar) if t]


def _baglanti(k):
    ad = _bir_satir(k.get("belirti"))[:60].replace("|", "/").replace("[", "(").replace("]", ")")
    return f"[[{_dosya_adi(k.get('id', '?'))}|{ad}]]"


def _durum(k):
    return "tutmadi-var" if k.get("basarisiz") else "aktif"


def _yaml(v):
    return json.dumps(v, ensure_ascii=False)


def _not_kuyrugu(eski):
    """Önceki dosyada `## Notlar` ve sonrası (kullanıcının eklediği); yoksa boş başlık."""
    if eski:
        m = re.search(r"(?m)^## Notlar[ \t]*$", eski)
        if m:
            return eski[m.start():].rstrip("\n") + "\n"
    return NOT_BASLIK + "\n"


def _benzerler(k, hepsi, en_cok=8):
    mine = set(_etiketler(k))
    if not mine:
        return []
    skor = []
    for o in hepsi:
        if o is k or o.get("id") == k.get("id"):
            continue
        ortak = len(mine & set(_etiketler(o)))
        if ortak:
            skor.append((-ortak, str(o.get("id")), o))
    return [o for _, _, o in sorted(skor, key=lambda x: x[:2])[:en_cok]]


def kayit_notu(k, hepsi, eski=None):
    alan = str(k.get("alan") or "genel")
    tags = ["hata-hafizasi", "alan/" + (_etiket(alan) or "genel")] + [t for t in _etiketler(k) if t != "hata-hafizasi"]
    ust = ["---", 'type: "hata-cozumu"', f"id: {_yaml(str(k.get('id', '')))}", f"tags: {_yaml(tags)}", f"alan: {_yaml(alan)}"]
    if k.get("tarih"):
        ust.append(f"tarih: {k['tarih']}")
    ust += [f"isabet: {int(k.get('isabet', 0) or 0)}", f"durum: {_yaml(_durum(k))}",
            f"imza: {_yaml(str(k.get('imza') or ''))}", f"aliases: {_yaml([_bir_satir(k.get('belirti'))])}",
            f"hh_ozet: {_yaml(ozet(k))}", "---", ""]
    c = _kanon(k)
    govde = ["# " + (c["belirti"] or str(k.get("id", ""))), ""]
    for anahtar, baslik in BOLUMLER:
        govde.append(baslik)
        if anahtar == "basarisiz":
            govde += [f"- {t}: {n}" if t else f"- {n}" for t, n in c["basarisiz"]] or [BOS]
        else:
            govde.append(c[anahtar] or BOS)
        govde.append("")
    iliskili = ["## İlişkili", f"- İndeks: [[MOC {_dosya_adi(alan)}]]"]
    ben = _benzerler(k, hepsi)
    if ben:
        iliskili.append("- Benzer: " + ", ".join(_baglanti(o) for o in ben))
    return "\n".join(ust + govde + iliskili) + "\n\n" + _not_kuyrugu(eski)


def moc_alan(alan, uyeler, eski=None):
    satir = ["---", f"tags: {_yaml(['hata-hafizasi/moc'])}", f"alan: {_yaml(alan)}", f"kayit_sayisi: {len(uyeler)}", "---", "",
             f"# MOC {alan}", "", "Bu not aktarımda yeniden üretilir; kendi notların `## Notlar` altında kalır.", "",
             "## Kayıtlar"]
    for k in sorted(uyeler, key=lambda x: str(x.get("id"))):
        satir.append(f"- {_baglanti(k)} — {_durum(k)}, isabet {int(k.get('isabet', 0) or 0)}")
    return "\n".join(satir) + "\n\n" + _not_kuyrugu(eski)


def moc_ana(alanlar, eski=None):
    satir = ["---", f"tags: {_yaml(['hata-hafizasi/moc'])}", "---", "", "# MOC Hata Hafızası", "", "## Alanlar"]
    satir += [f"- [[MOC {_dosya_adi(a)}]] ({n})" for a, n in sorted(alanlar.items())]
    satir += ["", "## Sorgular (Dataview eklentisi gerekir)", "", "```dataview",
              "TABLE alan, isabet, durum FROM #hata-hafizasi WHERE id SORT isabet DESC", "```", "",
              "```dataview", 'LIST FROM #hata-hafizasi WHERE durum = "tutmadi-var"', "```"]
    return "\n".join(satir) + "\n\n" + _not_kuyrugu(eski)


def _oku_metin(yol):
    try:
        with open(yol, encoding="utf-8-sig", errors="replace", newline="") as f:
            return f.read().replace("\r\n", "\n")
    except OSError:
        return None


def _yaz_degisen(yol, metin):
    """Yalnız içerik değiştiyse yazar; True döndürür."""
    if _oku_metin(yol) == metin:
        return False
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "w", encoding="utf-8", newline="\n") as f:
        f.write(metin)
    return True


def klasor(kasa, alt):
    kasa = os.path.abspath(kasa)
    if not os.path.isdir(kasa):
        raise SystemExit(f"kasa klasörü yok: {kasa} (Obsidian kasasının kök klasörünü ver)")
    hedef = os.path.abspath(os.path.join(kasa, alt or "."))
    if os.path.commonpath([kasa, hedef]) != kasa:
        raise SystemExit("--alt kasa dışına çıkamaz")
    return hedef


def aktar(kayitlar, kasa, alt="Hata-Hafizasi"):
    from cozum import gizle  # sırlar kasaya (ve onu eşleyen buluta) gitmesin
    hedef = klasor(kasa, alt)
    kayitlar = [k for k in kayitlar if isinstance(k, dict) and k.get("id")]
    yazilan = ayni = gizlenen = 0
    gorulen = set()
    alanlar = {}
    uyeler = {}
    for k in kayitlar:
        alan = str(k.get("alan") or "genel")
        alanlar[alan] = alanlar.get(alan, 0) + 1
        uyeler.setdefault(alan, []).append(k)

    def yaz(ad, metin_uret):
        nonlocal yazilan, ayni, gizlenen
        yol = os.path.join(hedef, _dosya_adi(ad) + ".md")
        gorulen.add(os.path.basename(yol))
        metin = metin_uret(_oku_metin(yol))
        temiz = gizle(metin)
        if temiz != metin:
            gizlenen += 1
        if _yaz_degisen(yol, temiz):
            yazilan += 1
        else:
            ayni += 1

    for k in kayitlar:
        yaz(k["id"], lambda eski, k=k: kayit_notu(k, kayitlar, eski))
    for alan, grup in uyeler.items():
        yaz("MOC " + alan, lambda eski, alan=alan, grup=grup: moc_alan(alan, grup, eski))
    yaz("MOC", lambda eski: moc_ana(alanlar, eski))
    yetim = 0
    if os.path.isdir(hedef):
        yetim = sum(1 for f in os.listdir(hedef) if f.endswith(".md") and f not in gorulen)
    return {"yazilan": yazilan, "ayni": ayni, "yetim": yetim, "gizlenen": gizlenen, "klasor": hedef}


# ---------- ters yon ----------

def _on_madde(metin):
    m = re.match(r"---\n(.*?)\n---\n", metin, re.S)
    if not m:
        return {}, metin
    ozellik = {}
    for ln in m.group(1).split("\n"):
        p = re.match(r"([A-Za-z_][\w-]*):\s*(.*)$", ln)
        if p:
            try:
                ozellik[p.group(1)] = json.loads(p.group(2))
            except ValueError:
                ozellik[p.group(1)] = p.group(2).strip().strip("\"'")
    return ozellik, metin[m.end():]


def not_ayristir(metin):
    """(ozellikler, kayit_alanlari). Bölüm başlıkları satır başında tam eşleşmelidir."""
    oz, govde = _on_madde(metin)
    govde = re.split(r"(?m)^## Notlar[ \t]*$", govde)[0]
    h1 = re.match(r"\s*# (.*)", govde)
    kayit = {"belirti": _bir_satir(h1.group(1)) if h1 else "", "imza": str(oz.get("imza") or "")}
    basliklar = {b: a for a, b in BOLUMLER}
    basliklar["## İlişkili"] = None
    parcalar, simdiki = {}, None
    for ln in govde.split("\n"):
        if ln.rstrip() in basliklar:
            simdiki = basliklar[ln.rstrip()]
            if simdiki is not None:
                parcalar[simdiki] = []
        elif simdiki is not None:
            parcalar[simdiki].append(ln)
    for a in ("kok", "cozum", "dogrulama"):
        t = "\n".join(parcalar.get(a, [])).strip()
        kayit[a] = "" if t == BOS else t
    bas = []
    for ln in parcalar.get("basarisiz", []):
        ln = ln.strip()
        if not ln or ln == BOS:
            continue
        m = re.match(r"^-\s*(\d{4}-\d\d-\d\d):\s*(.*)$", ln)
        if m:
            bas.append({"tarih": m.group(1), "not": m.group(2)})
        else:
            bas.append({"tarih": dt.date.today().isoformat(), "not": re.sub(r"^-\s*", "", ln)})
    kayit["basarisiz"] = bas
    return oz, kayit


def oku_notlar(kayitlar, kasa, alt="Hata-Hafizasi"):
    """Not düzenlemelerini kayıtlara taşır. (yeni_kayitlar, rapor_satirlari) döner; dosya yazmaz."""
    from cozum import gizle, imza_gecerli, norm
    hedef = klasor(kasa, alt)
    rapor, yeni = [], []
    for k in kayitlar:
        k = json.loads(json.dumps(k))
        yeni.append(k)
        yol = os.path.join(hedef, _dosya_adi(k.get("id", "")) + ".md")
        metin = _oku_metin(yol)
        if metin is None:
            continue
        oz, n = not_ayristir(metin)
        taban, kayit_oz = oz.get("hh_ozet"), ozet(k)
        n_oz = ozet(n)
        if not taban:
            rapor.append(f"atlandı {k['id']}: notta hh_ozet yok (önce obsidian-aktar)")
            continue
        if n_oz == taban:
            continue  # notta değişiklik yok
        if kayit_oz == n_oz:
            continue  # ikisi zaten aynı
        degisen = [a for a in ALANLAR + ("basarisiz",) if _kanon(n)[a] != _kanon(k)[a]]
        if kayit_oz != taban:
            rapor.append(f"çakışma {k['id']}: JSONL esas, not değişikliği atlandı (alanlar: {', '.join(degisen)})")
            for a in degisen:
                rapor.append(f"  {a}: JSONL={str(_kanon(k)[a])[:80]!r} not={str(_kanon(n)[a])[:80]!r}")
            continue
        uygulanan = []
        for a in degisen:
            if a == "imza":
                kisa = [x for x in (norm(p) for p in n["imza"].split("|")) if x and not imza_gecerli(x)]
                if kisa:
                    rapor.append(f"atlandı {k['id']}: imza çok kısa/genel {kisa}")
                    continue
                if k.get("imza") and k["imza"] != n["imza"]:
                    k.setdefault("eski_imza", []).append(k["imza"])
            if a == "basarisiz":
                k["basarisiz"] = [{"tarih": b["tarih"], "not": gizle(b["not"])} for b in n["basarisiz"]]
            else:
                k[a] = gizle(n[a])
            uygulanan.append(a)
        if uygulanan:
            rapor.append(f"uygulandı {k['id']}: {', '.join(uygulanan)}")
    if any(s.startswith("uygulandı") for s in rapor):
        rapor.append("not: notların hh_ozet değeri eskidi; --yaz sonrası `obsidian-aktar` ile tazele")
    if not rapor:
        rapor.append("notlarda uygulanacak değişiklik yok")
    return yeni, rapor
