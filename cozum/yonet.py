"""yonet.py - kayıt yönetimi: güven puanı, yaşlanma, dışa/içe aktarım, yinelenen birleştirme. Yalnız standart kütüphane."""
import datetime as dt
import json
import math

YARI_OMUR_GUN = 180


def _tarih(s):
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except ValueError:
        return None


def son_etkinlik(k):
    """Kaydın son kullanıldığı (yoksa eklendiği) gün; bilinmiyorsa None."""
    return _tarih(k.get("son_kullanim")) or _tarih(k.get("tarih"))


def yas_gun(k, bugun=None):
    t = son_etkinlik(k)
    if not t:
        return None
    return max(0, ((bugun or dt.date.today()) - t).days)


def wilson(basari, basarisiz, z=1.2816):
    """Wilson alt sınırı. Hiç olay yoksa tarafsız 0,5 (sıfır olay başarısızlık sayılmaz)."""
    n = basari + basarisiz
    if n == 0:
        return 0.5
    p = basari / n
    return (p + z * z / (2 * n) - z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)) / (1 + z * z / n)


def guven(k, bugun=None):
    """0..1: Wilson(isabet, tutmadı) x yaşlanma (yarı ömür 180 gün, alt sınır 0,25).
    Sayaçlar `kullanildi ok|tutmadi` ve `basarisiz` komutlarıyla artar; `alternatif` yeni çözüm için sıfırlar."""
    kotu = int(k.get("tutmadi") or 0)
    iyi = int(k.get("isabet") or 0)
    gun = yas_gun(k, bugun)
    yas = 1.0 if gun is None else max(0.25, 0.5 ** (gun / YARI_OMUR_GUN))
    return wilson(iyi, kotu) * yas


def eski_mi(k, gun=YARI_OMUR_GUN, bugun=None):
    g = yas_gun(k, bugun)
    return g is not None and g > gun


# ---------- dışa / içe aktarım ----------
def disa_jsonl(ks, temizle):
    return "".join(json.dumps(temizle(k), ensure_ascii=False) + "\n" for k in ks)


def disa_md(ks, temizle):
    satir = ["# Hata hafızası", ""]
    for k in ks:
        k = temizle(k)
        satir += [f"## {k.get('id', '?')} — {k.get('belirti', '')}", ""]
        for baslik, alan in (("Kök neden", "kok"), ("Çözüm", "cozum"), ("Doğrulama", "dogrulama")):
            if k.get(alan):
                satir += [f"**{baslik}:** {k[alan]}", ""]
        if k.get("imza"):
            satir += [f"**İmza:** `{k['imza']}`", ""]
        for b in k.get("basarisiz") or []:
            satir.append(f"- TUTMADI ({b.get('tarih', '')}): {b.get('not', '')}")
        if k.get("basarisiz"):
            satir.append("")
    return "\n".join(satir).rstrip() + "\n"


def icerik_anahtari(k, norm, maskele):
    return norm(maskele(str(k.get("belirti", ""))))


def ice_al(mevcut, gelen, gizle_kayit, norm, maskele, yeni_id):
    """Gelen kayıtları mevcut listeye ekler. Döner: (eklenen, atlanan_yinelenen, id_cakisan)."""
    var = {icerik_anahtari(k, norm, maskele) for k in mevcut}
    idler = {str(k.get("id")) for k in mevcut}
    eklenen = atlanan = cakisan = 0
    for k in gelen:
        if not isinstance(k, dict) or not k.get("belirti") or not k.get("cozum"):
            atlanan += 1
            continue
        a = icerik_anahtari(k, norm, maskele)
        if a in var:
            atlanan += 1
            continue
        k = dict(k)
        gizle_kayit(k)
        if str(k.get("id")) in idler or not k.get("id"):
            k["onceki_id"] = k.get("id", "")
            k["id"] = yeni_id(mevcut)
            cakisan += 1
        k.setdefault("basarisiz", [])
        mevcut.append(k)
        var.add(a)
        idler.add(str(k["id"]))
        eklenen += 1
    return eklenen, atlanan, cakisan


# ---------- yinelenen ----------
def _kume(k, norm, maskele, yer_tutucusuz):
    import re
    return {w for w in re.split(r"[^a-z0-9_]+", norm(yer_tutucusuz(maskele(str(k.get("belirti", ""))))))
            if len(w) > 2}


def yinelenenler(ks, norm, maskele, yer_tutucusuz, esik=0.7):
    kumeler = [_kume(k, norm, maskele, yer_tutucusuz) for k in ks]
    cift = []
    for i in range(len(ks)):
        for j in range(i + 1, len(ks)):
            a, b = kumeler[i], kumeler[j]
            if not a or not b:
                continue
            s = len(a & b) / len(a | b)
            ortak_imza = bool(set(filter(None, (ks[i].get("imza") or "").split("|"))) &
                              set(filter(None, (ks[j].get("imza") or "").split("|"))))
            if s >= esik or ortak_imza:
                cift.append((max(s, 1.0 if ortak_imza else 0), ks[i]["id"], ks[j]["id"]))
    return sorted(cift, reverse=True)


def birlestir(hedef, kaynak):
    """kaynak kaydını hedefe katar: imzalar birleşir, tutmayanlar ve sayaçlar toplanır."""
    parcalar = [p for p in (hedef.get("imza") or "").split("|") if p]
    for p in (kaynak.get("imza") or "").split("|"):
        if p and p not in parcalar:
            parcalar.append(p)
    hedef["imza"] = "|".join(parcalar)
    hedef.setdefault("basarisiz", []).extend(kaynak.get("basarisiz") or [])
    if kaynak.get("cozum") and kaynak["cozum"] != hedef.get("cozum"):
        hedef["basarisiz"].append({"tarih": dt.date.today().isoformat(),
                                   "not": "birleştirilen kaydın çözümü: " + str(kaynak["cozum"])})
    for a in ("isabet", "tutmadi"):
        hedef[a] = int(hedef.get(a) or 0) + int(kaynak.get(a) or 0)
    hedef.setdefault("birlesen", []).append(kaynak.get("id"))
    return hedef
