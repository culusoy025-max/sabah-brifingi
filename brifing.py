import os
import re
import glob
import html
import json
import math
import random
import shutil
import subprocess
from datetime import datetime, timezone, timedelta
import requests
from bs4 import BeautifulSoup

# --- AYARLAR ---
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
RAW_CHAT_IDS = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
VARSAYILAN_SEHIR = "Çerkezköy"
TR_TZ = timezone(timedelta(hours=3))
GECMIS_DOSYA = "kullanilan_sozler.json"

WIKI_HEADERS = {"User-Agent": "GunlukBrifingBot/3.0 (Personal Daily Briefing)"}
WEB_HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"}

AYLAR = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
         "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]

VIKISOZ_YAZARLAR = [
    "Gazzâlî", "İbnü'l-Arabî", "Mevlânâ Celâleddîn-i Rûmî", "Yunus Emre",
    "Carl Gustav Jung", "Ahmed Arif", "Marcus Aurelius", "Genç Seneca",
    "Epiktetos", "Sokrates", "Aristoteles", "Friedrich Nietzsche",
    "Fyodor Dostoyevski", "Victor Hugo", "Mustafa Kemal Atatürk", "Konfüçyüs",
    "Şeyh Edebali", "Hacı Bektaş-ı Veli", "İbn Haldun", "İbn-i Sînâ",
    "Albert Einstein", "Sabahattin Ali", "Özdemir Asaf", "Cemal Süreya",
    "Nâzım Hikmet", "Stefan Zweig", "Franz Kafka", "Albert Camus",
    "Platon", "Arthur Schopenhauer", "Ömer Hayyam", "Oğuz Atay",
    "Baruch Spinoza", "Jean-Paul Sartre", "Lev Tolstoy", "Montaigne",
]

NEGUZEL_SAYFALAR = [
    "https://www.neguzelsozler.com/guzel-sozler/filozof-sozleri.html",
    "https://www.neguzelsozler.com/guzel-sozler/felsefi-sozler.html",
    "https://www.neguzelsozler.com/ozlu-sozler/friedrich-nietzsche-sozleri.html",
    "https://www.neguzelsozler.com/ozlu-sozler/konfucyus-sozleri.html",
]

YEDEK_SOZLER = [
    ("Bilgi amelsiz delilik, amel ise bilgisiz olmaz.", "İmam Gazâlî"),
    ("Dışarıya bakan rüya görür, içeriye bakan uyanır.", "Carl Gustav Jung"),
    ("Dün geçti cancağızım, bugün yeni şeyler söylemek lazım.", "Mevlânâ"),
    ("Nereye gittiğini bilmeyen gemiye hiçbir rüzgâr yardım edemez.", "Seneca"),
    ("Hayatının mutluluğu, düşüncelerinin kalitesine bağlıdır.", "Marcus Aurelius"),
    ("Olaylar değil, olaylara bakış açımız bizi rahatsız eder.", "Epiktetos"),
    ("Umutsuz durumlar yoktur, umutsuz insanlar vardır.", "Mustafa Kemal Atatürk"),
    ("İlim ilim bilmektir, ilim kendin bilmektir.", "Yunus Emre"),
    ("Kendini bilen, Rabbini bilir.", "İbnü'l-Arabî"),
    ("İnsanı yaşat ki devlet yaşasın.", "Şeyh Edebali"),
    ("İncinsen de incitme.", "Hacı Bektaş-ı Veli"),
    ("Engel, yolun ta kendisidir.", "Marcus Aurelius"),
    ("Zamanımız kısa değil, çoğunu boşa harcıyoruz.", "Seneca"),
    ("Ne kadar yavaş gittiğin önemli değildir, yeter ki durma.", "Konfüçyüs"),
    ("Sorgulanmamış bir hayat yaşamaya değmez.", "Sokrates"),
    ("Kendi kendisinin efendisi olmayan hiç kimse özgür değildir.", "Epiktetos"),
    ("Sabır, yüzünü ekşitmeden acıyı yudumlamaktır.", "Cüneyd-i Bağdâdî"),
    ("Bizi yok etmeyen şey, bizi daha güçlü kılar.", "Friedrich Nietzsche"),
    ("Hiçbir şey, zamanı gelmiş bir fikir kadar güçlü değildir.", "Victor Hugo"),
    ("Her zorluğun ortasında bir fırsat yatar.", "Albert Einstein"),
    ("Büyük işler güçle değil, sebatla başarılır.", "Samuel Johnson"),
    ("Akıl, insanın elindeki en keskin pusuladır.", "İbn-i Sînâ"),
    ("Ölçülü yaşamak, en büyük zenginliktir.", "Seneca"),
    ("Gerçek güç, öfkelendiğinde kendine hâkim olabilmektir.", "Epiktetos"),
    ("Yola çıkan, menzile bir adım daha yakındır.", "Mevlânâ"),
]

# --- YARDIMCILAR ---
def tr_upper(metin):
    return metin.replace("i", "İ").replace("ı", "I").upper()

def tr_lower(metin):
    return metin.replace("İ", "i").replace("I", "ı").lower()

def vakit_basligi(saat):
    if 5 <= saat < 12:
        return "Sabah Brifingi"
    if 12 <= saat < 17:
        return "Öğle Brifingi"
    return "Akşam Brifingi"

def alicilari_coz():
    sonuc = []
    for parca in RAW_CHAT_IDS.split(","):
        p = parca.strip()
        if not p:
            continue
        if ":" in p:
            cid, sehir = p.split(":", 1)
            cid, sehir = cid.strip(), sehir.strip() or VARSAYILAN_SEHIR
        else:
            cid, sehir = p, VARSAYILAN_SEHIR
        if cid:
            sonuc.append((cid, sehir))
    return sonuc

def tl_yaz(deger, ondalik=2):
    if deger is None:
        return "—"
    if ondalik == 0:
        return f"{deger:,.0f} TL".replace(",", ".")
    return f"{deger:,.{ondalik}f} TL".replace(",", "X").replace(".", ",").replace("X", ".")

def sayi_coz(metin):
    if isinstance(metin, (int, float)):
        return float(metin)
    s = str(metin).replace("₺", "").replace("TL", "").replace("$", "").strip()
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    return float(s)

def soz_anahtari(metin):
    return re.sub(r"[^a-zçğıöşü0-9]", "", tr_lower(metin))

def gecmis_yukle():
    if os.path.exists(GECMIS_DOSYA):
        try:
            with open(GECMIS_DOSYA, "r", encoding="utf-8") as f:
                veri = json.load(f)
                if isinstance(veri, list):
                    return veri
        except Exception:
            pass
    return []

def gecmis_kaydet(liste):
    with open(GECMIS_DOSYA, "w", encoding="utf-8") as f:
        json.dump(liste, f, ensure_ascii=False, indent=2)

def soz_temizle(metin):
    s = re.sub(r"\s+", " ", metin).strip()
    s = s.strip("“”\"'«»„‚-–—•* ")
    s = re.sub(r"\[\d+\]", "", s).strip()
    return s

def soz_gecerli_mi(soz, yazar):
    if not (34 <= len(soz) <= 108):
        return False
    if not (3 <= len(yazar) <= 36):
        return False
    if any(k in tr_lower(soz) for k in ("http", "www.", "isbn", "vikisöz", "sayfa", "bölüm", "kaynak", "yönetmen", "oyuncu")):
        return False
    if any(c in soz for c in ("{", "}", "[", "]", "|", "=")):
        return False
    if not soz.endswith((".", "!", "?", "…")):
        return False
    return True

def vikisoz_sayfadan_cek(sayfa_adi):
    adaylar = []
    try:
        r = requests.get(
            "https://tr.wikiquote.org/w/api.php",
            params={"action": "parse", "page": sayfa_adi, "prop": "text", "redirects": 1, "format": "json"},
            headers=WIKI_HEADERS,
            timeout=12,
        ).json()
        html_icerik = r.get("parse", {}).get("text", {}).get("*", "")
        if not html_icerik:
            return []
        soup = BeautifulSoup(html_icerik, "html.parser")
        kok = soup.find("div", class_="mw-parser-output") or soup
        gorunen_ad = "Mevlânâ" if "Mevlânâ" in sayfa_adi else ("Seneca" if "Seneca" in sayfa_adi else sayfa_adi)

        for elem in kok.children:
            if not getattr(elem, "name", None):
                continue
            if elem.name in ("h2", "h3") or (elem.name == "div" and "mw-heading" in (elem.get("class") or [])):
                baslik_txt = tr_lower(elem.get_text(" ", strip=True))
                if any(yasak in baslik_txt for yasak in ("hakkında", "kaynak", "dış bağlantı", "ayrıca bakınız", "notlar", "eserleri")):
                    break
            if elem.name == "ul":
                for li in elem.find_all("li", recursive=False):
                    for alt in li.find_all(["ul", "dl", "sup", "style", "script"]):
                        alt.decompose()
                    metin = soz_temizle(li.get_text(" ", strip=True))
                    if soz_gecerli_mi(metin, gorunen_ad):
                        adaylar.append((metin, gorunen_ad))
    except Exception:
        pass
    return adaylar

# --- SÖZ KAYNAKLARI ---
def vikisoz_rastgele_arsiv_cek():
    adaylar = []
    try:
        r = requests.get(
            "https://tr.wikiquote.org/w/api.php",
            params={"action": "query", "list": "random", "rnnamespace": 0, "rnlimit": 12, "format": "json"},
            headers=WIKI_HEADERS,
            timeout=12,
        ).json()
        for s in r.get("query", {}).get("random", []):
            baslik = s.get("title", "").strip()
            if not baslik or any(c in baslik for c in ("(", ")", ":", "/")) or len(baslik) > 34:
                continue
            if any(k in tr_lower(baslik) for k in ("listesi", "atasöz", "deyim", "dizi", "film", "bölüm")):
                continue
            adaylar.extend(vikisoz_sayfadan_cek(baslik))
            if len(adaylar) >= 12:
                break
    except Exception:
        pass
    return adaylar

def vikisoz_yazar_cek():
    adaylar = []
    for yazar in random.sample(VIKISOZ_YAZARLAR, min(6, len(VIKISOZ_YAZARLAR))):
        adaylar.extend(vikisoz_sayfadan_cek(yazar))
        if len(adaylar) >= 15:
            break
    return adaylar

def vikisoz_gunun_sozu_cek():
    adaylar = []
    aylar_tr = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
                "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
    for _ in range(3):
        sayfa = f"Vikisöz:Günün_sözü/Arşiv/{random.choice(aylar_tr)}_{random.choice([2021, 2022, 2023, 2024, 2025])}"
        try:
            r = requests.get(
                "https://tr.wikiquote.org/w/api.php",
                params={"action": "parse", "page": sayfa, "prop": "text", "redirects": 1, "format": "json"},
                headers=WIKI_HEADERS,
                timeout=12,
            ).json()
            html_icerik = r.get("parse", {}).get("text", {}).get("*", "")
            if not html_icerik:
                continue
            soup = BeautifulSoup(html_icerik, "html.parser")
            for tbl in soup.find_all("table"):
                metin = re.sub(r"\s+", " ", tbl.get_text(" ", strip=True))
                m = re.search(r"[“\"]([^“”\"„]{34,108})[”\"„]\s*[—–\-]+\s*([A-ZÇĞİÖŞÜ][A-Za-zÇĞİÖŞÜçğıöşü\.\'\-\s]{2,34})", metin)
                if m:
                    s = soz_temizle(m.group(1))
                    y = m.group(2).strip(" -–—.,")
                    if soz_gecerli_mi(s, y):
                        adaylar.append((s, y))
            if adaylar:
                break
        except Exception:
            continue
    return adaylar

def neguzelsozler_cek():
    adaylar = []
    desen = re.compile(r"[“\"]([^“”\"]{34,108})[”\"]\s*[–—\-]\s*([A-ZÇĞİÖŞÜ][A-Za-zÇĞİÖŞÜçğıöşü\.\'\-\s]{2,34})")
    for url in random.sample(NEGUZEL_SAYFALAR, 2):
        try:
            r = requests.get(url, headers=WEB_HEADERS, timeout=12)
            if r.status_code != 200:
                continue
            r.encoding = "utf-8"
            soup = BeautifulSoup(r.text, "html.parser")
            for tag in soup.find_all(["p", "li"]):
                txt = re.sub(r"\s+", " ", tag.get_text(" ", strip=True))
                for m in desen.finditer(txt):
                    s = soz_temizle(m.group(1))
                    y = m.group(2).strip(" -–—.,")
                    if soz_gecerli_mi(s, y):
                        adaylar.append((s, y))
            if adaylar:
                break
        except Exception:
            continue
    return adaylar

def gunun_sozunu_sec():
    gecmis = gecmis_yukle()
    gecmis_set = set(gecmis)

    kaynaklar = [
        vikisoz_rastgele_arsiv_cek,
        vikisoz_yazar_cek,
        vikisoz_gunun_sozu_cek,
        neguzelsozler_cek,
    ]
    random.shuffle(kaynaklar)

    for kaynak in kaynaklar:
        try:
            adaylar = kaynak()
            random.shuffle(adaylar)
            for soz, yazar in adaylar:
                anahtar = soz_anahtari(soz)
                if anahtar not in gecmis_set:
                    gecmis.append(anahtar)
                    gecmis_kaydet(gecmis)
                    print(f"Soz kaynagi: {kaynak.__name__} -> {yazar}")
                    return soz, yazar
        except Exception as e:
            print(f"Soz kaynagi hatasi ({kaynak.__name__}): {e}")

    yedekler = list(YEDEK_SOZLER)
    random.shuffle(yedekler)
    for soz, yazar in yedekler:
        anahtar = soz_anahtari(soz)
        if anahtar not in gecmis_set:
            gecmis.append(anahtar)
            gecmis_kaydet(gecmis)
            return soz, yazar

    gecmis_kaydet(gecmis)
    return random.choice(YEDEK_SOZLER)

# --- KONUM, HAVA VE PİYASA ---
def sehir_koordinat_bul(sehir_adi):
    temiz = tr_lower(sehir_adi.strip())
    if temiz in ("çerkezköy", "cerkezkoy", "tekirdağ çerkezköy", "tekirdag cerkezkoy"):
        return 41.2856, 28.0003, "TEKİRDAĞ • ÇERKEZKÖY", "Çerkezköy"
    try:
        r = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": sehir_adi, "count": 5, "language": "tr", "format": "json"},
            timeout=10,
        ).json()
        sonuclar = r.get("results") or []
        tr_eslesme = [x for x in sonuclar if x.get("country_code") == "TR"]
        sec = tr_eslesme[0] if tr_eslesme else (sonuclar[0] if sonuclar else None)
        if sec:
            ad = sec.get("name", sehir_adi)
            il = sec.get("admin1", "")
            baslik = f"{tr_upper(il)} • {tr_upper(ad)}" if (il and tr_lower(il) != tr_lower(ad)) else f"TÜRKİYE • {tr_upper(ad)}"
            return sec["latitude"], sec["longitude"], baslik, ad
    except Exception:
        pass
    return 41.2856, 28.0003, "TEKİRDAĞ • ÇERKEZKÖY", "Çerkezköy"

def hava_durumu_getir(sehir_adi):
    lat, lon, baslik, kisa_ad = sehir_koordinat_bul(sehir_adi)
    kod_tablo = {
        0: ("Açık ve Güneşli", "☀️", "gunesli"),
        1: ("Az Bulutlu", "🌤️", "gunesli"),
        2: ("Parçalı Bulutlu", "⛅", "bulutlu"),
        3: ("Kapalı", "☁️", "bulutlu"),
        45: ("Sisli", "🌫️", "sisli"),
        48: ("Kırağılı Sis", "🌫️", "sisli"),
        51: ("Hafif Çiseleme", "🌦️", "yagmurlu"),
        53: ("Çiseleme", "🌦️", "yagmurlu"),
        55: ("Yoğun Çiseleme", "🌧️", "yagmurlu"),
        61: ("Hafif Yağmurlu", "🌧️", "yagmurlu"),
        63: ("Yağmurlu", "🌧️", "yagmurlu"),
        65: ("Şiddetli Yağmur", "🌧️", "yagmurlu"),
        71: ("Hafif Karlı", "❄️", "karli"),
        73: ("Karlı", "❄️", "karli"),
        75: ("Yoğun Karlı", "❄️", "karli"),
        77: ("Kar Yağışlı", "❄️", "karli"),
        80: ("Sağanak Yağışlı", "🌧️", "yagmurlu"),
        81: ("Sağanak Yağışlı", "🌧️", "yagmurlu"),
        82: ("Kuvvetli Sağanak", "🌧️", "yagmurlu"),
        85: ("Kar Sağanağı", "❄️", "karli"),
        86: ("Yoğun Kar Sağanağı", "❄️", "karli"),
        95: ("Gök Gürültülü", "⛈️", "yagmurlu"),
    }
    try:
        url = (
            f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
            "&current=temperature_2m,apparent_temperature,weather_code"
            "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max"
            "&timezone=Europe%2FIstanbul"
        )
        v = requests.get(url, timeout=12).json()
        an = v["current"]
        gn = v["daily"]
        durum, ikon, tip = kod_tablo.get(an["weather_code"], ("Değişken", "🌤️", "bulutlu"))
        return {
            "baslik": baslik,
            "kisa_ad": kisa_ad,
            "sicak": round(an["temperature_2m"]),
            "hissedilen": round(an["apparent_temperature"]),
            "en_az": round(gn["temperature_2m_min"][0]),
            "en_cok": round(gn["temperature_2m_max"][0]),
            "yagis": gn["precipitation_probability_max"][0],
            "durum": durum,
            "ikon": ikon,
            "tip": tip,
        }
    except Exception:
        return {
            "baslik": baslik, "kisa_ad": kisa_ad,
            "sicak": 0, "hissedilen": 0, "en_az": 0, "en_cok": 0,
            "yagis": 0, "durum": "Veri Alınamadı", "ikon": "🌤️", "tip": "bulutlu"
        }

def piyasa_getir():
    usd = eur = gram = yarim = tam = None

    for url in ("https://finans.truncgil.com/v4/today.json", "https://finans.truncgil.com/today.json"):
        if usd and gram:
            break
        try:
            r = requests.get(url, headers=WEB_HEADERS, timeout=10).json()
            def cek(*anahtarlar):
                for a in anahtarlar:
                    o = r.get(a)
                    if isinstance(o, dict):
                        val = o.get("Satış") or o.get("Selling") or o.get("Alış") or o.get("Buying")
                        if val:
                            return sayi_coz(val)
                return None
            usd = usd or cek("USD")
            eur = eur or cek("EUR")
            gram = gram or cek("gram-altin", "GRA")
            yarim = yarim or cek("yarim-altin", "YAR")
            tam = tam or cek("tam-altin", "TAM")
        except Exception:
            pass

    if not usd or not eur:
        try:
            u = requests.get("https://open.er-api.com/v6/latest/USD", timeout=10).json()
            e = requests.get("https://open.er-api.com/v6/latest/EUR", timeout=10).json()
            usd = usd or u["rates"]["TRY"]
            eur = eur or e["rates"]["TRY"]
        except Exception:
            pass

    if not gram:
        try:
            xau = requests.get(
                "https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/xau.json",
                timeout=10
            ).json()
            gram = xau["xau"]["try"] / 31.1034768
        except Exception:
            pass

    if not gram and usd:
        try:
            g = requests.get("https://api.gold-api.com/price/XAU", timeout=10).json()
            gram = (float(g["price"]) * usd) / 31.1034768
        except Exception:
            pass

    if gram:
        yarim = yarim or (gram * 3.28)
        tam = tam or (gram * 6.56)

    return {"usd": usd, "eur": eur, "gram": gram, "yarim": yarim, "tam": tam}

# --- FULL HD (1920x1080) 24 FPS CAM GİBİ KART ---
def ffmpeg_hazirla():
    if shutil.which("ffmpeg"):
        return True
    try:
        subprocess.run(["sudo", "apt-get", "update", "-qq"], check=False, timeout=60)
        subprocess.run(["sudo", "apt-get", "install", "-y", "-qq", "ffmpeg"], check=False, timeout=120)
    except Exception:
        pass
    return bool(shutil.which("ffmpeg"))

def font_bul(kalin=False):
    tum = glob.glob("/usr/share/fonts/**/*.ttf", recursive=True)
    hedefler = (
        ["roboto-bold.ttf", "liberationsans-bold.ttf", "dejavusans-bold.ttf"]
        if kalin else
        ["roboto-regular.ttf", "liberationsans-regular.ttf", "dejavusans.ttf"]
    )
    for h in hedefler:
        for y in tum:
            if os.path.basename(y).lower() == h:
                return y
    for y in sorted(tum):
        ad = os.path.basename(y).lower()
        if any(k in ad for k in ("roboto", "liberation", "dejavu", "noto")) and not any(
            x in ad for x in ("italic", "oblique", "mono", "serif", "condensed", "emoji")
        ):
            if kalin and "bold" in ad:
                return y
            if not kalin and "bold" not in ad:
                return y
    return None

def font_yukle(boyut, kalin=False):
    from PIL import ImageFont
    yol = font_bul(kalin)
    if yol:
        try:
            return ImageFont.truetype(yol, boyut)
        except Exception:
            pass
    return ImageFont.load_default()

def metin_genislik(draw, metin, font):
    b = draw.textbbox((0, 0), metin, font=font)
    return b[2] - b[0]

def golgeli_yazi(draw, pos, metin, font, fill, golge_ofset=3):
    x, y = pos
    draw.text((x + golge_ofset, y + golge_ofset), metin, font=font, fill=(0, 0, 0, 120))
    draw.text((x, y), metin, font=font, fill=fill)

def metin_sar(draw, metin, font, max_w):
    kelimeler = metin.split()
    satirlar, mevcut = [], ""
    for k in kelimeler:
        test = (mevcut + " " + k).strip()
        if metin_genislik(draw, test, font) <= max_w:
            mevcut = test
        else:
            if mevcut:
                satirlar.append(mevcut)
            mevcut = k
    if mevcut:
        satirlar.append(mevcut)
    return satirlar[:2]

def vektor_ikon_ciz(tip):
    from PIL import Image, ImageDraw, ImageFilter
    S = 320
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    if tip == "gunesli":
        cx, cy = 160, 160
        parlak = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        pd = ImageDraw.Draw(parlak)
        pd.ellipse([cx - 115, cy - 115, cx + 115, cy + 115], fill=(255, 195, 55, 120))
        img = Image.alpha_composite(img, parlak.filter(ImageFilter.GaussianBlur(24)))
        d = ImageDraw.Draw(img)
        d.ellipse([cx - 64, cy - 64, cx + 64, cy + 64], fill=(255, 214, 70, 255))
        d.ellipse([cx - 48, cy - 48, cx + 48, cy + 48], fill=(255, 238, 145, 255))
        for i in range(8):
            a = i * math.pi / 4
            x1, y1 = cx + math.cos(a) * 86, cy + math.sin(a) * 86
            x2, y2 = cx + math.cos(a) * 124, cy + math.sin(a) * 124
            d.line([(x1, y1), (x2, y2)], fill=(255, 228, 120, 255), width=16)
    elif tip == "bulutlu":
        d.ellipse([48, 122, 174, 244], fill=(226, 236, 248, 245))
        d.ellipse([104, 76, 244, 218], fill=(248, 251, 255, 255))
        d.ellipse([172, 126, 280, 244], fill=(226, 236, 248, 245))
        d.rectangle([108, 174, 226, 244], fill=(238, 244, 252, 250))
    elif tip == "yagmurlu":
        d.ellipse([48, 82, 170, 194], fill=(203, 218, 236, 245))
        d.ellipse([102, 42, 238, 176], fill=(236, 244, 252, 255))
        d.ellipse([172, 86, 276, 194], fill=(203, 218, 236, 245))
        d.rectangle([106, 132, 222, 194], fill=(220, 232, 246, 250))
        for rx in (104, 164, 224):
            d.line([(rx, 216), (rx - 24, 278)], fill=(56, 189, 248, 255), width=16)
    elif tip == "karli":
        d.ellipse([48, 82, 170, 194], fill=(226, 238, 250, 245))
        d.ellipse([102, 42, 238, 176], fill=(250, 253, 255, 255))
        d.ellipse([172, 86, 276, 194], fill=(226, 238, 250, 245))
        d.rectangle([106, 132, 222, 194], fill=(238, 246, 255, 250))
        for sx, sy in [(100, 246), (164, 266), (228, 238)]:
            d.ellipse([sx - 14, sy - 14, sx + 14, sy + 14], fill=(224, 242, 254, 255))
    else:
        for y, x1, x2 in [(104, 46, 268), (156, 74, 286), (208, 38, 244)]:
            d.rounded_rectangle([x1, y, x2, y + 24], radius=12, fill=(216, 228, 242, 245))

    lanczos = getattr(Image, "Resampling", Image).LANCZOS
    return img.resize((152, 152), lanczos)

def kart_olustur(hava, piyasa, soz, yazar, tarih_uzun, mp4_yol, png_yol):
    from PIL import Image, ImageDraw, ImageFilter
    W, H, FPS, N = 1920, 1080, 24, 48
    bilinear = getattr(Image, "Resampling", Image).BILINEAR

    tip = hava["tip"]
    paletler = {
        "gunesli":  ((10, 32, 84),  (196, 104, 28), (253, 224, 118)),
        "bulutlu":  ((11, 22, 52),  (38, 72, 118),  (147, 197, 253)),
        "yagmurlu": ((7, 18, 42),   (18, 62, 104),  (103, 232, 249)),
        "karli":    ((10, 28, 64),  (36, 86, 138),  (186, 230, 253)),
        "sisli":    ((16, 26, 44),  (58, 78, 104),  (226, 232, 240)),
    }
    ust, alt, vurgu = paletler.get(tip, paletler["bulutlu"])

    # 1) Canli Full HD gradyan arka plan
    taban = Image.new("RGBA", (W, H))
    td = ImageDraw.Draw(taban)
    for y in range(H):
        t = y / (H - 1)
        c = (
            int(ust[0] + (alt[0] - ust[0]) * t),
            int(ust[1] + (alt[1] - ust[1]) * t),
            int(ust[2] + (alt[2] - ust[2]) * t),
            255,
        )
        td.line([(0, y), (W, y)], fill=c)

    # 2) Buzlu Cam UI katmani (1920x1080 keskin tipografi)
    ui = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ui)

    f_sehir = font_yukle(36, kalin=True)
    f_durum = font_yukle(46, kalin=True)
    f_tarih = font_yukle(32, kalin=False)
    f_sicak = font_yukle(136, kalin=True)
    f_his = font_yukle(32, kalin=False)
    f_kart_baslik = font_yukle(30, kalin=True)
    f_rozet = font_yukle(46, kalin=True)
    f_etiket = font_yukle(48, kalin=True)
    f_deger_b = font_yukle(62, kalin=True)
    f_deger_k = font_yukle(58, kalin=True)
    f_soz = font_yukle(40, kalin=False)
    f_yazar = font_yukle(34, kalin=True)

    # Ust baslik sol (Telegram GIF rozeti ustte boslukta kalir, yaziyi ortmez)
    golgeli_yazi(d, (72, 108), hava["baslik"], f_sehir, vurgu + (255,), 2)
    ozet_satir = f"{hava['durum']}  •  {hava['en_az']}° / {hava['en_cok']}°  •  Yağış %{hava['yagis']}"
    golgeli_yazi(d, (72, 158), ozet_satir, f_durum, (255, 255, 255, 255), 3)
    golgeli_yazi(d, (72, 222), tarih_uzun, f_tarih, (226, 232, 240, 245), 2)

    # Ust baslik sag (Sicaklik + Vektor Ikon)
    sicak_str = f"{hava['sicak']}°"
    sw = metin_genislik(d, sicak_str, f_sicak)
    golgeli_yazi(d, (1848 - sw, 82), sicak_str, f_sicak, (255, 255, 255, 255), 4)
    his_str = f"Hissedilen {hava['hissedilen']}°"
    hw = metin_genislik(d, his_str, f_his)
    golgeli_yazi(d, (1848 - hw, 232), his_str, f_his, (226, 232, 240, 245), 2)

    ikon_img = vektor_ikon_ciz(tip)
    ikon_x = max(1120, 1848 - sw - 180)
    ui.alpha_composite(ikon_img, (ikon_x, 94))

    # Orta Kart 1: DOVIZ KURLARI
    d.rounded_rectangle([64, 304, 926, 772], radius=40, fill=(8, 14, 28, 178), outline=(255, 255, 255, 62), width=3)
    d.line([(120, 306), (870, 306)], fill=(255, 255, 255, 110), width=2)
    d.text((112, 336), "DÖVİZ KURLARI", font=f_kart_baslik, fill=(148, 163, 184, 255))
    d.line([(112, 392), (878, 392)], fill=(255, 255, 255, 36), width=2)

    # Dolar
    d.rounded_rectangle([112, 434, 198, 520], radius=24, fill=(16, 185, 129, 250))
    rw = metin_genislik(d, "$", f_rozet)
    d.text((155 - rw // 2, 448), "$", font=f_rozet, fill=(255, 255, 255, 255))
    d.text((228, 446), "Dolar", font=f_etiket, fill=(241, 245, 249, 255))
    usd_s = tl_yaz(piyasa["usd"], 2)
    uw = metin_genislik(d, usd_s, f_deger_b)
    d.text((878 - uw, 438), usd_s, font=f_deger_b, fill=(255, 255, 255, 255))

    d.line([(112, 574), (878, 574)], fill=(255, 255, 255, 30), width=2)

    # Euro
    d.rounded_rectangle([112, 620, 198, 706], radius=24, fill=(59, 130, 246, 250))
    rw = metin_genislik(d, "€", f_rozet)
    d.text((155 - rw // 2, 634), "€", font=f_rozet, fill=(255, 255, 255, 255))
    d.text((228, 632), "Euro", font=f_etiket, fill=(241, 245, 249, 255))
    eur_s = tl_yaz(piyasa["eur"], 2)
    ew = metin_genislik(d, eur_s, f_deger_b)
    d.text((878 - ew, 624), eur_s, font=f_deger_b, fill=(255, 255, 255, 255))

    # Orta Kart 2: ALTIN PIYASASI
    d.rounded_rectangle([962, 304, 1856, 772], radius=40, fill=(8, 14, 28, 178), outline=(251, 191, 36, 84), width=3)
    d.line([(1018, 306), (1800, 306)], fill=(253, 224, 71, 130), width=2)
    d.text((1010, 336), "ALTIN PİYASASI", font=f_kart_baslik, fill=(251, 191, 36, 255))
    d.line([(1010, 392), (1808, 392)], fill=(255, 255, 255, 36), width=2)

    altin_satirlar = [
        ("Gram",  tl_yaz(piyasa["gram"], 0),  422),
        ("Yarım", tl_yaz(piyasa["yarim"], 0), 542),
        ("Tam",   tl_yaz(piyasa["tam"], 0),   662),
    ]
    for idx, (ad, deger, yy) in enumerate(altin_satirlar):
        d.ellipse([1010, yy + 20, 1040, yy + 50], fill=(245, 158, 11, 255))
        d.text((1068, yy + 6), ad, font=f_etiket, fill=(241, 245, 249, 255))
        aw = metin_genislik(d, deger, f_deger_k)
        d.text((1808 - aw, yy), deger, font=f_deger_k, fill=(254, 243, 199, 255))
        if idx < 2:
            d.line([(1010, yy + 96), (1808, yy + 96)], fill=(255, 255, 255, 28), width=2)

    # Alt Bar: GUNUN SOZU
    d.rounded_rectangle([64, 804, 1856, 1028], radius=34, fill=(6, 11, 22, 198), outline=(255, 255, 255, 52), width=3)
    d.line([(116, 806), (1804, 806)], fill=(255, 255, 255, 90), width=2)
    d.rounded_rectangle([98, 836, 110, 996], radius=6, fill=(245, 158, 11, 255))

    satirlar = metin_sar(d, f"“{soz}”", f_soz, 1660)
    if len(satirlar) == 1:
        d.text((142, 850), satirlar[0], font=f_soz, fill=(248, 250, 252, 255))
        yazar_y = 944
    else:
        d.text((142, 830), satirlar[0], font=f_soz, fill=(248, 250, 252, 255))
        d.text((142, 888), satirlar[1], font=f_soz, fill=(248, 250, 252, 255))
        yazar_y = 958

    yazar_str = f"— {yazar}"
    yw = metin_genislik(d, yazar_str, f_yazar)
    d.text((1812 - yw, yazar_y), yazar_str, font=f_yazar, fill=(251, 191, 36, 255))

    # 3) Canli, akici, kesintisiz (seamless loop) HD animasyon kareleri
    BW, BH = 480, 270
    def kare_uret(f):
        t = f / N
        faz = 2 * math.pi * t
        efekt_k = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
        ed = ImageDraw.Draw(efekt_k)

        if tip == "gunesli":
            gx, gy = 415, 42
            p = math.sin(faz) * 14
            ed.ellipse([gx - 175 - p, gy - 175 - p, gx + 175 + p, gy + 175 + p], fill=(255, 185, 55, 105))
            ed.ellipse([gx - 95 - p * 0.6, gy - 95 - p * 0.6, gx + 95 + p * 0.6, gy + 95 + p * 0.6], fill=(255, 236, 150, 155))
            kay1 = int(math.sin(faz) * 28)
            kay2 = int(math.cos(faz) * 22)
            ed.polygon([(330 + kay1, 0), (430 + kay1, 0), (210 + kay1, BH), (90 + kay1, BH)], fill=(255, 224, 130, 38))
            ed.polygon([(220 + kay2, 0), (290 + kay2, 0), (80 + kay2, BH), (-10 + kay2, BH)], fill=(255, 210, 110, 24))
            efekt = efekt_k.filter(ImageFilter.GaussianBlur(18)).resize((W, H), bilinear)

        elif tip == "bulutlu":
            for bx, by, bw, bh, tur, a in [
                (20, 14, 240, 74, 1, 68),
                (210, 82, 280, 86, 1, 56),
                (350, 26, 220, 66, 1, 64),
                (90, 150, 300, 90, 1, 40),
            ]:
                span = BW + bw
                x = int((bx + t * span * tur) % span) - bw
                ed.ellipse([x, by, x + bw, by + bh], fill=(190, 220, 255, a))
            efekt = efekt_k.filter(ImageFilter.GaussianBlur(22)).resize((W, H), bilinear)

        elif tip == "sisli":
            for i in range(4):
                y = 18 + i * 64
                kay = int(math.sin(faz + i * 1.5) * 52)
                ed.ellipse([kay - 80, y, BW + kay + 80, y + 60], fill=(216, 228, 244, 54))
            efekt = efekt_k.filter(ImageFilter.GaussianBlur(22)).resize((W, H), bilinear)

        else:
            efekt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            fd = ImageDraw.Draw(efekt)
            if tip == "yagmurlu":
                for i in range(72):
                    x0 = (i * 137) % (W + 120)
                    y0 = (i * 89) % (H + 120)
                    x = (x0 - int(t * (W + 120))) % (W + 120) - 60
                    y = (y0 + int(t * (H + 120) * 3)) % (H + 120) - 60
                    uz = 52 + (i % 3) * 18
                    fd.line([(x, y), (x - int(uz * 0.45), y + uz)], fill=(165, 220, 255, 115), width=3)
            elif tip == "karli":
                for i in range(64):
                    x0 = (i * 151) % W
                    y0 = (i * 97) % (H + 80)
                    x = (x0 + int(math.sin(faz + i) * 38)) % W
                    y = (y0 + int(t * (H + 80))) % (H + 80) - 40
                    r = 4 + (i % 5)
                    a = 135 + (i % 4) * 25
                    fd.ellipse([x - r, y - r, x + r, y + r], fill=(240, 248, 255, a))

        kare = Image.alpha_composite(taban, efekt)
        kare = Image.alpha_composite(kare, ui)
        return kare.convert("RGB")

    # Ilk kareyi yedek HD PNG olarak da hazirla
    ilk_kare = kare_uret(0)
    ilk_kare.save(png_yol, "PNG", optimize=True)

    if ffmpeg_hazirla():
        cmd = [
            "ffmpeg", "-y",
            "-f", "rawvideo", "-vcodec", "rawvideo",
            "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
            "-i", "-",
            "-an",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-crf", "16", "-preset", "fast",
            "-movflags", "+faststart",
            mp4_yol,
        ]
        try:
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            proc.stdin.write(ilk_kare.tobytes())
            for f in range(1, N):
                proc.stdin.write(kare_uret(f).tobytes())
            proc.stdin.close()
            err = proc.stderr.read().decode("utf-8", errors="ignore")
            proc.wait(timeout=60)
            if proc.returncode == 0 and os.path.exists(mp4_yol) and os.path.getsize(mp4_yol) > 1000:
                return "mp4", mp4_yol
            print(f"ffmpeg uyari: {err[-300:]}")
        except Exception as e:
            print(f"MP4 kodlama hatasi: {e}")

    return "png", png_yol

# --- TELEGRAM GÖNDERİMİ (FULL HD MP4 + ÇOK ŞEHİRLİ) ---
def brifing_gonder():
    alicilar = alicilari_coz()
    if not BOT_TOKEN or not alicilar:
        raise RuntimeError("TELEGRAM_BOT_TOKEN veya TELEGRAM_CHAT_ID eksik! GitHub Secrets ayarlarini kontrol et.")

    simdi = datetime.now(TR_TZ)
    tarih_kisa = simdi.strftime("%d.%m.%Y")
    saat_kisa = simdi.strftime("%H:%M")
    tarih_uzun = f"{simdi.day} {AYLAR[simdi.month]} {simdi.year}, {GUNLER[simdi.weekday()]}  •  {saat_kisa}"
    baslik_turu = vakit_basligi(simdi.hour)

    piyasa = piyasa_getir()
    soz, yazar = gunun_sozunu_sec()
    soz_html = html.escape(soz)
    yazar_html = html.escape(yazar)

    sehir_onbellek = {}
    basarili = 0

    for idx, (cid, sehir) in enumerate(alicilar):
        sehir_anahtar = tr_lower(sehir)
        if sehir_anahtar not in sehir_onbellek:
            hava = hava_durumu_getir(sehir)
            mp4_yol = f"brifing_kart_{idx}.mp4"
            png_yol = f"brifing_kart_{idx}.png"
            medya_tur, medya_bayt = None, None
            try:
                tur, yol = kart_olustur(hava, piyasa, soz, yazar, tarih_uzun, mp4_yol, png_yol)
                if yol and os.path.exists(yol):
                    with open(yol, "rb") as f:
                        medya_bayt = f.read()
                    medya_tur = tur
            except Exception as e:
                print(f"Kart olusturma hatasi ({sehir}): {e}")
            sehir_onbellek[sehir_anahtar] = (hava, medya_tur, medya_bayt)

        hava, medya_tur, medya_bayt = sehir_onbellek[sehir_anahtar]
        ozet = (
            f"{hava['ikon']} <b>{baslik_turu} • {tarih_kisa}</b>\n"
            f"📍 {html.escape(hava['kisa_ad'])}: <b>{hava['sicak']}°C</b> ({html.escape(hava['durum'])}) | {hava['en_az']}°/{hava['en_cok']}°\n"
            f"💵 Dolar: <b>{tl_yaz(piyasa['usd'], 2)}</b>  •  💶 Euro: <b>{tl_yaz(piyasa['eur'], 2)}</b>\n"
            f"🪙 Gram: <b>{tl_yaz(piyasa['gram'], 0)}</b>  •  Yarım: <b>{tl_yaz(piyasa['yarim'], 0)}</b>  •  Tam: <b>{tl_yaz(piyasa['tam'], 0)}</b>\n\n"
            f"<i>“{soz_html}”</i>\n— <b>{yazar_html}</b>"
        )

        gonderildi = False
        if medya_bayt and medya_tur == "mp4":
            try:
                r = requests.post(
                    f"https://api.telegram.org/bot{BOT_TOKEN}/sendAnimation",
                    data={
                        "chat_id": cid,
                        "caption": ozet,
                        "parse_mode": "HTML",
                        "width": 1920,
                        "height": 1080,
                        "disable_notification": "false",
                    },
                    files={"animation": ("gunluk_brifing.mp4", medya_bayt, "video/mp4")},
                    timeout=60,
                )
                if r.ok and r.json().get("ok"):
                    gonderildi = True
                else:
                    print(f"Telegram MP4 hatasi ({cid}): {r.text}")
            except Exception as e:
                print(f"MP4 gonderim hatasi ({cid}): {e}")

        if not gonderildi and medya_bayt and medya_tur == "png":
            try:
                r = requests.post(
                    f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto",
                    data={
                        "chat_id": cid,
                        "caption": ozet,
                        "parse_mode": "HTML",
                        "disable_notification": "false",
                    },
                    files={"photo": ("gunluk_brifing.png", medya_bayt, "image/png")},
                    timeout=45,
                )
                if r.ok and r.json().get("ok"):
                    gonderildi = True
                else:
                    print(f"Telegram PNG hatasi ({cid}): {r.text}")
            except Exception as e:
                print(f"PNG gonderim hatasi ({cid}): {e}")

        if not gonderildi:
            try:
                r = requests.post(
                    f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                    data={"chat_id": cid, "text": ozet, "parse_mode": "HTML", "disable_notification": "false"},
                    timeout=15,
                )
                if r.ok and r.json().get("ok"):
                    gonderildi = True
                else:
                    print(f"Telegram metin hatasi ({cid}): {r.text}")
            except Exception as e:
                print(f"Metin gonderim hatasi ({cid}): {e}")

        if gonderildi:
            basarili += 1

    if basarili == 0:
        raise RuntimeError("Hicbir aliciya Telegram mesaji gonderilemedi!")

    print(f"[{saat_kisa}] {baslik_turu} ({medya_tur}) {basarili}/{len(alicilar)} kisiye gonderildi.")

if __name__ == "__main__":
    brifing_gonder()
