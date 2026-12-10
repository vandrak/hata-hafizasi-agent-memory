"""normal.py - hata metnini karşılaştırılabilir hâle getirir (yalnız standart kütüphane).

Değişken parçalar (yol, adres, uuid, hex, zaman, sayı) yer tutucuya çevrilir; böylece aynı hata farklı
yol ya da sayıyla gelse de aynı imzaya iner. Sıra önemlidir: sayılar en sona kalır, yoksa uuid ve hex parçalanır.
"""
import re

NORM_SURUM = 1

_KURALLAR = [
    (re.compile(r"https?://[^\s\"'<>)]+", re.I), "<url>"),
    (re.compile(r"\b[A-Za-z]:[\\/][^\s\"'<>|)]*"), "<yol>"),
    (re.compile(r"(?<![\w:/.])(?:~|\.{1,2})?(?:/[\w.@+%-]+){2,}/?"), "<yol>"),
    (re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I), "<uuid>"),
    (re.compile(r"\b\d{4}-\d\d-\d\d(?:[T ]\d\d:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:?\d\d)?)?"), "<zaman>"),
    (re.compile(r"\b\d\d:\d\d:\d\d(?:\.\d+)?\b"), "<zaman>"),
    (re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b"), "<ip>"),
    (re.compile(r"\b0x[0-9a-f]+\b", re.I), "<hex>"),
    (re.compile(r"\b(?=[0-9a-f]*\d)[0-9a-f]{8,}\b", re.I), "<hex>"),
    (re.compile(r"\b\d+\b"), "<n>"),
]
YER_TUTUCU = re.compile(r"<(?:url|yol|uuid|zaman|ip|hex|n)>")


def maskele(metin):
    for rx, yer in _KURALLAR:
        metin = rx.sub(yer, metin or "")
    return metin


def yer_tutucusuz(metin):
    return YER_TUTUCU.sub(" ", metin)


_KISISEL = re.compile(r"(?:[A-Za-z]:[\\/]Users[\\/]|/Users/|/home/)[^\\/\s\"']+", re.I)


def kisisel_yol_gizle(metin):
    """Dışa aktarırken ev dizini ve kullanıcı adını `~`ye indirir."""
    return _KISISEL.sub("~", metin or "")


def imza_oner(metin, en_cok=3):
    """Değişken parçalar dışında kalan en uzun düz metin parçalarını (>= 8 karakter) önerir."""
    ham = yer_tutucusuz(maskele(metin))
    parcalar = [re.sub(r"\s+", " ", p).strip(" :-_.,;\t") for p in re.split(r"[|\"`'()\[\]{}]", ham)]
    parcalar = [p for p in parcalar if len(p) >= 8 and "REDACTED" not in p]
    gor, sonuc = set(), []
    for p in sorted(parcalar, key=len, reverse=True):
        if p.lower() not in gor:
            gor.add(p.lower())
            sonuc.append(p)
    return sonuc[:en_cok]
