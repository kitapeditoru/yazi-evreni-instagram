#!/usr/bin/env python3
"""Yazı Evreni -> Instagram otomatik paylaşım.

bilgi.kitapeditoru.com.tr site haritasını okur, henüz paylaşılmamış bir yazı
seçer, onun için 1080x1350 bir kart görseli ve açıklama metni üretir, sonra
Instagram API (Instagram Login) ile yayınlar.

Kullanım:
  python paylas.py hazirla        # sıradaki yazı için görsel + bekleyen.json üretir
  python paylas.py yayinla        # bekleyen.json'daki gönderiyi Instagram'a gönderir
  python paylas.py dene [URL]     # sadece görsel ve metni üretir, hiçbir şey göndermez

Ortam değişkenleri (yayinla için):
  IG_TOKEN       Instagram uzun ömürlü erişim jetonu
  IG_USER_ID     Instagram hesap kimliği (sayısal)
  GORSEL_TABAN   Görsellerin herkese açık adres öneki,
                 ör. https://raw.githubusercontent.com/KULLANICI/REPO/main
"""
from __future__ import annotations

import html
import json
import os
import re
import sys
import textwrap
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

KOK = Path(__file__).resolve().parent
SITE = "https://bilgi.kitapeditoru.com.tr"
SITEMAP = SITE + "/sitemap.xml"
DURUM = KOK / "paylasilanlar.json"
BEKLEYEN = KOK / "bekleyen.json"
GORSEL_KLASORU = KOK / "gorseller"
API = "https://graph.instagram.com/" + os.environ.get("IG_API_VERSION", "v23.0")

# Paylaşılacak bölümler ve kartta görünecek etiketleri
BOLUMLER = {
    "rehber": "REHBER",
    "okut": "OKUMA LİSTESİ",
    "belgeler": "BELGE",
    "sozlukler": "SÖZLÜK",
    "secki": "SEÇKİ",
    "yarismalar": "YARIŞMA",
}

HASHTAGLER = {
    "rehber": "#editörlük #yazarlık #kitapeditörü #yayıncılık",
    "okut": "#okumalistesi #neokusam #kitapönerisi #okuryazarlık",
    "belgeler": "#yayıncılık #editörlük #kitapeditörü",
}
GENEL_HASHTAG = "#yazıevreni #kitap #edebiyat"

# Renkler (sitenin tema rengi #173f35 ve altın vurgu)
YESIL = (23, 63, 53)
YESIL_KOYU = (14, 42, 35)
ALTIN = (201, 162, 74)
KREM = (246, 239, 224)


# --------------------------------------------------------------------------
# Site okuma
# --------------------------------------------------------------------------
def getir(url: str) -> bytes:
    istek = urllib.request.Request(url, headers={"User-Agent": "YaziEvreniPaylasim/1.0"})
    with urllib.request.urlopen(istek, timeout=30) as yanit:
        return yanit.read()


def site_haritasi() -> list[dict]:
    kok = ET.fromstring(getir(SITEMAP))
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    sayfalar = []
    for u in kok.findall("s:url", ns):
        loc = (u.findtext("s:loc", default="", namespaces=ns) or "").strip()
        lastmod = (u.findtext("s:lastmod", default="", namespaces=ns) or "").strip()
        parcalar = [p for p in urllib.parse.urlparse(loc).path.split("/") if p]
        # Sadece /bolum/yazi/ biçimindeki asıl yazılar; bölüm ana sayfaları değil
        if len(parcalar) == 2 and parcalar[0] in BOLUMLER:
            sayfalar.append({"url": loc, "lastmod": lastmod, "bolum": parcalar[0]})
    return sayfalar


def meta(sayfa_html: str, ad: str) -> str:
    for desen in (
        rf'<meta\s+(?:name|property)="{re.escape(ad)}"\s+content="([^"]*)"',
        rf'<meta\s+content="([^"]*)"\s+(?:name|property)="{re.escape(ad)}"',
    ):
        m = re.search(desen, sayfa_html, re.I)
        if m:
            return html.unescape(m.group(1)).strip()
    return ""


def yazi_bilgisi(url: str) -> dict:
    sayfa = getir(url).decode("utf-8", "replace")
    baslik = ""
    m = re.search(r"<h1[^>]*>(.*?)</h1>", sayfa, re.S | re.I)
    if m:
        baslik = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
    if not baslik:
        baslik = meta(sayfa, "og:title") or ""
        if not baslik:
            t = re.search(r"<title>(.*?)</title>", sayfa, re.S | re.I)
            baslik = html.unescape(t.group(1)).strip() if t else url
        baslik = re.split(r"\s+\|\s+", baslik)[0]
    aciklama = meta(sayfa, "description") or meta(sayfa, "og:description")
    return {"baslik": re.sub(r"\s+", " ", baslik), "aciklama": re.sub(r"\s+", " ", aciklama)}


# --------------------------------------------------------------------------
# Durum
# --------------------------------------------------------------------------
def durum_oku() -> dict:
    if DURUM.exists():
        return json.loads(DURUM.read_text(encoding="utf-8"))
    return {"paylasilanlar": {}}


def durum_yaz(durum: dict) -> None:
    DURUM.write_text(json.dumps(durum, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def siradaki(sayfalar: list[dict], durum: dict) -> dict | None:
    kalan = [s for s in sayfalar if s["url"] not in durum["paylasilanlar"]]
    # Önce rehberler, sonra en son güncellenenler
    oncelik = {"rehber": 0, "okut": 1}
    kalan.sort(key=lambda s: (oncelik.get(s["bolum"], 2), _ters(s["lastmod"]), s["url"]))
    return kalan[0] if kalan else None


def _ters(tarih: str) -> str:
    # Büyükten küçüğe sıralamak için tarihi ters çevirir
    return "".join(chr(255 - ord(c)) for c in tarih)


# --------------------------------------------------------------------------
# Görsel
# --------------------------------------------------------------------------
def yazi_tipi(dosya: str, boyut: int, agirlik: str = "Regular") -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(KOK / "fonts" / dosya), boyut)
    try:
        f.set_variation_by_name(agirlik)
    except Exception:
        pass
    return f


def sar(cizim: ImageDraw.ImageDraw, metin: str, font, genislik: int) -> list[str]:
    kelimeler = metin.split()
    satirlar, satir = [], ""
    for k in kelimeler:
        deneme = (satir + " " + k).strip()
        if cizim.textlength(deneme, font=font) <= genislik:
            satir = deneme
        else:
            if satir:
                satirlar.append(satir)
            satir = k
    if satir:
        satirlar.append(satir)
    return satirlar


def kart_uret(bilgi: dict, bolum: str, url: str, hedef: Path) -> None:
    G, Y = 1080, 1350
    kenar = 96
    genislik = G - 2 * kenar
    img = Image.new("RGB", (G, Y), YESIL)
    c = ImageDraw.Draw(img)

    # Hafif koyu alt bant ve altın çerçeve
    c.rectangle([0, Y - 190, G, Y], fill=YESIL_KOYU)
    c.rectangle([40, 40, G - 40, Y - 40], outline=ALTIN, width=3)

    ust = yazi_tipi("NotoSans.ttf", 34, "SemiBold")
    c.text((kenar, 110), "YAZI EVRENİ", font=ust, fill=ALTIN)
    etiket = BOLUMLER.get(bolum, "")
    if etiket:
        ef = yazi_tipi("NotoSans.ttf", 26, "Medium")
        w = c.textlength(etiket, font=ef)
        c.rounded_rectangle([G - kenar - w - 36, 104, G - kenar, 152], radius=24, outline=ALTIN, width=2)
        c.text((G - kenar - w - 18, 113), etiket, font=ef, fill=ALTIN)
    c.line([kenar, 180, kenar + 120, 180], fill=ALTIN, width=4)

    # Başlık: sığana kadar küçült
    for boyut in (92, 84, 76, 68, 60, 54):
        bf = yazi_tipi("NotoSerif.ttf", boyut, "Bold")
        bsat = sar(c, bilgi["baslik"], bf, genislik)
        if len(bsat) <= 5:
            break
    satir_y = int(boyut * 1.22)

    af = yazi_tipi("NotoSans.ttf", 38, "Regular")
    asat = sar(c, bilgi["aciklama"], af, genislik)[:5] if bilgi["aciklama"] else []
    if len(sar(c, bilgi["aciklama"], af, genislik)) > 5:
        asat[-1] = asat[-1].rstrip(".,;:") + "…"

    toplam = len(bsat) * satir_y + (60 + len(asat) * 54 if asat else 0)
    y = max(250, 250 + (Y - 190 - 250 - 60 - toplam) // 2)
    for s in bsat:
        c.text((kenar, y), s, font=bf, fill=KREM)
        y += satir_y
    if asat:
        y += 40
        for s in asat:
            c.text((kenar, y), s, font=af, fill=(214, 222, 214))
            y += 54

    alt = yazi_tipi("NotoSans.ttf", 30, "Medium")
    alan = urllib.parse.urlparse(url).netloc
    c.text((kenar, Y - 128), alan, font=alt, fill=ALTIN)
    kucuk = yazi_tipi("NotoSans.ttf", 26, "Regular")
    c.text((kenar, Y - 86), "Bağlantı profilde · ücretsiz, üyeliksiz", font=kucuk, fill=(180, 196, 188))

    hedef.parent.mkdir(parents=True, exist_ok=True)
    img.save(hedef, "JPEG", quality=90, optimize=True)


def aciklama_metni(bilgi: dict, bolum: str, url: str) -> str:
    parcalar = [bilgi["baslik"]]
    if bilgi["aciklama"]:
        parcalar.append(bilgi["aciklama"])
    parcalar.append("Devamı Yazı Evreni'nde, ücretsiz ve üyelik gerektirmeden:\n" + url.replace("https://", ""))
    parcalar.append((HASHTAGLER.get(bolum, "") + " " + GENEL_HASHTAG).strip())
    return "\n\n".join(parcalar)[:2200]


# --------------------------------------------------------------------------
# Instagram
# --------------------------------------------------------------------------
def api(yol: str, veri: dict | None = None, yontem: str = "POST") -> dict:
    veri = dict(veri or {})
    veri["access_token"] = os.environ["IG_TOKEN"]
    kodlu = urllib.parse.urlencode(veri)
    if yontem == "GET":
        istek = urllib.request.Request(f"{API}/{yol}?{kodlu}")
    else:
        istek = urllib.request.Request(f"{API}/{yol}", data=kodlu.encode(), method="POST")
    try:
        with urllib.request.urlopen(istek, timeout=60) as yanit:
            return json.loads(yanit.read())
    except urllib.error.HTTPError as e:
        govde = e.read().decode("utf-8", "replace")
        raise SystemExit(f"Instagram API hatası ({e.code}): {govde}") from None


def instagrama_gonder(gorsel_url: str, aciklama: str) -> str:
    kullanici = os.environ["IG_USER_ID"]
    kap = api(f"{kullanici}/media", {"image_url": gorsel_url, "caption": aciklama})["id"]
    for _ in range(30):
        durum = api(kap, {"fields": "status_code"}, "GET").get("status_code")
        if durum == "FINISHED":
            break
        if durum in ("ERROR", "EXPIRED"):
            raise SystemExit(f"Instagram görseli işleyemedi: {durum}")
        time.sleep(5)
    return api(f"{kullanici}/media_publish", {"creation_id": kap})["id"]


# --------------------------------------------------------------------------
# Komutlar
# --------------------------------------------------------------------------
def hazirla(tek_url: str | None = None, sadece_dene: bool = False) -> int:
    if tek_url:
        bolum = [p for p in urllib.parse.urlparse(tek_url).path.split("/") if p][0]
        secilen = {"url": tek_url, "bolum": bolum}
    else:
        secilen = siradaki(site_haritasi(), durum_oku())
        if not secilen:
            print("Paylaşılacak yeni yazı yok.")
            return 0
    bilgi = yazi_bilgisi(secilen["url"])
    ad = secilen["url"].rstrip("/").split("/")[-1]
    gorsel = GORSEL_KLASORU / f"{ad}.jpg"
    kart_uret(bilgi, secilen["bolum"], secilen["url"], gorsel)
    metin = aciklama_metni(bilgi, secilen["bolum"], secilen["url"])
    print(f"Yazı:   {secilen['url']}\nGörsel: {gorsel}\n\n{metin}\n")
    if not sadece_dene:
        BEKLEYEN.write_text(json.dumps({
            "url": secilen["url"], "gorsel": f"gorseller/{gorsel.name}", "aciklama": metin,
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


def yayinla() -> int:
    if not BEKLEYEN.exists():
        print("Bekleyen gönderi yok.")
        return 0
    b = json.loads(BEKLEYEN.read_text(encoding="utf-8"))
    taban = os.environ["GORSEL_TABAN"].rstrip("/")
    medya = instagrama_gonder(f"{taban}/{b['gorsel']}", b["aciklama"])
    durum = durum_oku()
    durum["paylasilanlar"][b["url"]] = {"medya_id": medya, "tarih": time.strftime("%Y-%m-%d")}
    durum_yaz(durum)
    BEKLEYEN.unlink()
    print(f"Yayınlandı: {b['url']} -> {medya}")
    return 0


if __name__ == "__main__":
    komut = sys.argv[1] if len(sys.argv) > 1 else ""
    if komut == "hazirla":
        sys.exit(hazirla())
    if komut == "yayinla":
        sys.exit(yayinla())
    if komut == "dene":
        sys.exit(hazirla(sys.argv[2] if len(sys.argv) > 2 else None, sadece_dene=True))
    print(textwrap.dedent(__doc__))
    sys.exit(1)
