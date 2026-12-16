import os, re, glob, json, math, random
from datetime import datetime, timezone, timedelta
import requests
from bs4 import BeautifulSoup

RAW_TOPICS = os.environ.get("NTFY_TOPIC", "").strip()
WEB_URL = "https://culusoy025-max.github.io/sabah-brifingi/"
VARSAYILAN_SEHIR = "Çerkezköy"
TR_TZ = timezone(timedelta(hours=3))
GECMIS_DOSYA = "kullanilan_sozler.json"
WIKI_H = {"User-Agent": "GunlukBrifingBot/5.4"}
WEB_H = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"}
AYLAR = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]

YAZARLAR = [
    "Gazzâlî", "İbnü'l-Arabî", "Mevlânâ Celâleddîn-i Rûmî", "Yunus Emre", "Carl Gustav Jung",
    "Ahmed Arif", "Marcus Aurelius", "Genç Seneca", "Epiktetos", "Sokrates", "Aristoteles",
    "Friedrich Nietzsche", "Fyodor Dostoyevski", "Victor Hugo", "Mustafa Kemal Atatürk", "Konfüçyüs",
    "Şeyh Edebali", "Hacı Bektaş-ı Veli", "İbn Haldun", "İbn-i Sînâ", "Albert Einstein",
    "Sabahattin Ali", "Özdemir Asaf", "Cemal Süreya", "Nâzım Hikmet", "Stefan Zweig",
    "Franz Kafka", "Albert Camus", "Platon", "Arthur Schopenhauer", "Ömer Hayyam", "Oğuz Atay",
    "Baruch Spinoza", "Jean-Paul Sartre", "Lev Tolstoy", "Montaigne",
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
    ("Engel, yolun ta kendisidir.", "Marcus Aurelius"),
    ("Zamanımız kısa değil, çoğunu boşa harcıyoruz.", "Seneca"),
    ("Ne kadar yavaş gittiğin önemli değildir, yeter ki durma.", "Konfüçyüs"),
    ("Sorgulanmamış bir hayat yaşamaya değmez.", "Sokrates"),
    ("Bizi yok etmeyen şey, bizi daha güçlü kılar.", "Friedrich Nietzsche"),
    ("Hiçbir şey, zamanı gelmiş bir fikir kadar güçlü değildir.", "Victor Hugo"),
    ("Her zorluğun ortasında bir fırsat yatar.", "Albert Einstein"),
    ("Akıl, insanın elindeki en keskin pusuladır.", "İbn-i Sînâ"),
    ("Ölçülü yaşamak, en büyük zenginliktir.", "Seneca"),
]

tr_up = lambda s: s.replace("i", "İ").replace("ı", "I").upper()
tr_lo = lambda s: s.replace("İ", "i").replace("I", "ı").lower()

def vakit_basligi(saat):
    return "Sabah Brifingi" if 5 <= saat < 12 else ("Öğle Brifingi" if 12 <= saat < 17 else "Akşam Brifingi")

def alicilari_coz():
    sonuc = []
    for p in RAW_TOPICS.split(","):
        p = re.sub(r"^https?://[^/]+/", "", p.strip()).strip("/")
        if p.startswith("ntfy.sh/"):
            p = p[8:].strip("/")
        if not p:
            continue
        topic, sehir = (p.split(":", 1) + [VARSAYILAN_SEHIR])[:2]
        if topic.strip():
            sonuc.append((topic.strip(), sehir.strip() or VARSAYILAN_SEHIR))
    return sonuc

def tl_yaz(v, d=2):
    if v is None:
        return "—"
    if d == 0:
        return f"{v:,.0f} TL".replace(",", ".")
    return f"{v:,.{d}f} TL".replace(",", "X").replace(".", ",").replace("X", ".")

def sayi_coz(m):
    if isinstance(m, (int, float)):
        return float(m)
    s = str(m).replace("₺", "").replace("TL", "").replace("$", "").strip()
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    return float(s)

def soz_anahtari(m):
    return re.sub(r"[^a-zçğıöşü0-9]", "", tr_lo(m))

def soz_temizle(m):
    s = re.sub(r"\[\d+\]", "", re.sub(r"\s+", " ", m).strip())
    return s.strip("“”\"'«»„‚-–—•* ")

def soz_gecerli(soz, yazar):
    if not (34 <= len(soz) <= 108 and 3 <= len(yazar) <= 36):
        return False
    if any(k in tr_lo(soz) for k in ("http", "www.", "isbn", "vikisöz", "sayfa", "bölüm", "kaynak", "yönetmen", "oyuncu")):
        return False
    return not any(c in soz for c in "{}[]|=") and soz.endswith((".", "!", "?", "…"))

def vikisoz_sayfa(sayfa):
    out = []
    try:
        r = requests.get("https://tr.wikiquote.org/w/api.php",
            params={"action": "parse", "page": sayfa, "prop": "text", "redirects": 1, "format": "json"},
            headers=WIKI_H, timeout=12).json()
        raw = r.get("parse", {}).get("text", {}).get("*", "")
        if not raw:
            return []
        soup = BeautifulSoup(raw, "html.parser")
        kok = soup.find("div", class_="mw-parser-output") or soup
        ad = "Mevlânâ" if "Mevlânâ" in sayfa else ("Seneca" if "Seneca" in sayfa else sayfa)
        for el in kok.children:
            if not getattr(el, "name", None):
                continue
            if el.name in ("h2", "h3") or (el.name == "div" and "mw-heading" in (el.get("class") or [])):
                if any(y in tr_lo(el.get_text(" ", strip=True)) for y in ("hakkında", "kaynak", "dış bağlantı", "ayrıca bakınız", "notlar", "eserleri")):
                    break
            if el.name == "ul":
                for li in el.find_all("li", recursive=False):
                    for alt in li.find_all(["ul", "dl", "sup", "style", "script"]):
                        alt.decompose()
                    m = soz_temizle(li.get_text(" ", strip=True))
                    if soz_gecerli(m, ad):
                        out.append((m, ad))
    except Exception:
        pass
    return out

def vikisoz_rastgele():
    out = []
    try:
        r = requests.get("https://tr.wikiquote.org/w/api.php",
            params={"action": "query", "list": "random", "rnnamespace": 0, "rnlimit": 12, "format": "json"},
            headers=WIKI_H, timeout=12).json()
        for s in r.get("query", {}).get("random", []):
            b = s.get("title", "").strip()
            if not b or len(b) > 34 or any(c in b for c in "():/"):
                continue
            if any(k in tr_lo(b) for k in ("listesi", "atasöz", "deyim", "dizi", "film", "bölüm")):
                continue
            out.extend(vikisoz_sayfa(b))
            if len(out) >= 12:
                break
    except Exception:
        pass
    return out

def vikisoz_yazar():
    out = []
    for y in random.sample(YAZARLAR, 6):
        out.extend(vikisoz_sayfa(y))
        if len(out) >= 15:
            break
    return out

def vikisoz_arsiv():
    out = []
    for _ in range(3):
        sayfa = f"Vikisöz:Günün_sözü/Arşiv/{random.choice(AYLAR[1:])}_{random.choice([2021, 2022, 2023, 2024, 2025])}"
        try:
            r = requests.get("https://tr.wikiquote.org/w/api.php",
                params={"action": "parse", "page": sayfa, "prop": "text", "redirects": 1, "format": "json"},
                headers=WIKI_H, timeout=12).json()
            raw = r.get("parse", {}).get("text", {}).get("*", "")
            if not raw:
                continue
            for tbl in BeautifulSoup(raw, "html.parser").find_all("table"):
                txt = re.sub(r"\s+", " ", tbl.get_text(" ", strip=True))
                m = re.search(r"[“\"]([^“”\"„]{34,108})[”\"„]\s*[—–\-]+\s*([A-ZÇĞİÖŞÜ][A-Za-zÇĞİÖŞÜçğıöşü\.\'\-\s]{2,34})", txt)
                if m and soz_gecerli(soz_temizle(m.group(1)), m.group(2).strip(" -–—.,")):
                    out.append((soz_temizle(m.group(1)), m.group(2).strip(" -–—.,")))
            if out:
                break
        except Exception:
            pass
    return out

def gunun_sozunu_sec():
    gecmis = []
    if os.path.exists(GECMIS_DOSYA):
        try:
            with open(GECMIS_DOSYA, encoding="utf-8") as f:
                gecmis = json.load(f)
        except Exception:
            gecmis = []
    gset = set(gecmis)
    kaynaklar = [vikisoz_rastgele, vikisoz_yazar, vikisoz_arsiv]
    random.shuffle(kaynaklar)
    for k in kaynaklar:
        adaylar = k()
        random.shuffle(adaylar)
        for soz, yazar in adaylar:
            ana = soz_anahtari(soz)
            if ana not in gset:
                gecmis.append(ana)
                with open(GECMIS_DOSYA, "w", encoding="utf-8") as f:
                    json.dump(gecmis, f, ensure_ascii=False, indent=2)
                return soz, yazar
    yedek = list(YEDEK_SOZLER)
    random.shuffle(yedek)
    for soz, yazar in yedek:
        ana = soz_anahtari(soz)
        if ana not in gset:
            gecmis.append(ana)
            with open(GECMIS_DOSYA, "w", encoding="utf-8") as f:
                json.dump(gecmis, f, ensure_ascii=False, indent=2)
            return soz, yazar
    return random.choice(YEDEK_SOZLER)

def sehir_bul(sehir):
    if tr_lo(sehir.strip()) in ("çerkezköy", "cerkezkoy", "tekirdağ çerkezköy", "tekirdag cerkezkoy"):
        return 41.2856, 28.0003, "TEKİRDAĞ • ÇERKEZKÖY", "Çerkezköy"
    try:
        res = requests.get("https://geocoding-api.open-meteo.com/v1/search",
            params={"name": sehir, "count": 5, "language": "tr", "format": "json"}, timeout=10).json().get("results") or []
        tr = [x for x in res if x.get("country_code") == "TR"]
        s = tr[0] if tr else (res[0] if res else None)
        if s:
            ad, il = s.get("name", sehir), s.get("admin1", "")
            baslik = f"{tr_up(il)} • {tr_up(ad)}" if (il and tr_lo(il) != tr_lo(ad)) else f"TÜRKİYE • {tr_up(ad)}"
            return s["latitude"], s["longitude"], baslik, ad
    except Exception:
        pass
    return 41.2856, 28.0003, "TEKİRDAĞ • ÇERKEZKÖY", "Çerkezköy"

def hava_getir(sehir):
    lat, lon, baslik, kisa = sehir_bul(sehir)
    tablo = {
        0: ("Açık ve Güneşli", "☀️", "gunesli"), 1: ("Az Bulutlu", "🌤️", "gunesli"),
        2: ("Parçalı Bulutlu", "⛅", "bulutlu"), 3: ("Kapalı", "☁️", "bulutlu"),
        45: ("Sisli", "🌫️", "sisli"), 48: ("Kırağılı Sis", "🌫️", "sisli"),
        51: ("Hafif Çiseleme", "🌦️", "yagmurlu"), 53: ("Çiseleme", "🌦️", "yagmurlu"),
        55: ("Yoğun Çiseleme", "🌧️", "yagmurlu"), 61: ("Hafif Yağmurlu", "🌧️", "yagmurlu"),
        63: ("Yağmurlu", "🌧️", "yagmurlu"), 65: ("Şiddetli Yağmur", "🌧️", "yagmurlu"),
        71: ("Hafif Karlı", "❄️", "karli"), 73: ("Karlı", "❄️", "karli"),
        75: ("Yoğun Karlı", "❄️", "karli"), 77: ("Kar Yağışlı", "❄️", "karli"),
        80: ("Sağanak Yağışlı", "🌧️", "yagmurlu"), 81: ("Sağanak Yağışlı", "🌧️", "yagmurlu"),
        82: ("Kuvvetli Sağanak", "🌧️", "yagmurlu"), 85: ("Kar Sağanağı", "❄️", "karli"),
        86: ("Yoğun Kar Sağanağı", "❄️", "karli"), 95: ("Gök Gürültülü", "⛈️", "yagmurlu"),
    }
    try:
        v = requests.get(
            f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
            "&current=temperature_2m,apparent_temperature,weather_code"
            "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max&timezone=Europe%2FIstanbul",
            timeout=12).json()
        an, gn = v["current"], v["daily"]
        durum, ikon, tip = tablo.get(an["weather_code"], ("Değişken", "🌤️", "bulutlu"))
        return {"baslik": baslik, "kisa": kisa, "sicak": round(an["temperature_2m"]),
                "his": round(an["apparent_temperature"]), "min": round(gn["temperature_2m_min"][0]),
                "max": round(gn["temperature_2m_max"][0]), "yagis": gn["precipitation_probability_max"][0],
                "durum": durum, "ikon": ikon, "tip": tip}
    except Exception:
        return {"baslik": baslik, "kisa": kisa, "sicak": 0, "his": 0, "min": 0, "max": 0,
                "yagis": 0, "durum": "Veri Alınamadı", "ikon": "🌤️", "tip": "bulutlu"}

def piyasa_getir():
    usd = eur = gram = yarim = tam = None
    for u in ("https://finans.truncgil.com/v4/today.json", "https://finans.truncgil.com/today.json"):
        if usd and gram:
            break
        try:
            r = requests.get(u, headers=WEB_H, timeout=10).json()
            def cek(*ks):
                for k in ks:
                    o = r.get(k)
                    if isinstance(o, dict):
                        val = o.get("Satış") or o.get("Selling") or o.get("Alış") or o.get("Buying")
                        if val:
                            return sayi_coz(val)
            usd = usd or cek("USD")
            eur = eur or cek("EUR")
            gram = gram or cek("gram-altin", "GRA")
            yarim = yarim or cek("yarim-altin", "YAR")
            tam = tam or cek("tam-altin", "TAM")
        except Exception:
            pass
    if not usd or not eur:
        try:
            usd = usd or requests.get("https://open.er-api.com/v6/latest/USD", timeout=10).json()["rates"]["TRY"]
            eur = eur or requests.get("https://open.er-api.com/v6/latest/EUR", timeout=10).json()["rates"]["TRY"]
        except Exception:
            pass
    if not gram:
        try:
            xau = requests.get("https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/xau.json", timeout=10).json()
            gram = xau["xau"]["try"] / 31.1034768
        except Exception:
            pass
    if not gram and usd:
        try:
            gram = (float(requests.get("https://api.gold-api.com/price/XAU", timeout=10).json()["price"]) * usd) / 31.1034768
        except Exception:
            pass
    if gram:
        yarim = yarim or gram * 3.28
        tam = tam or gram * 6.56
    return {"usd": usd, "eur": eur, "gram": gram, "yarim": yarim, "tam": tam}

def font_yukle(boyut, kalin=False):
    from PIL import ImageFont
    tum = glob.glob("/usr/share/fonts/**/*.ttf", recursive=True)
    hedef = ["roboto-bold.ttf", "liberationsans-bold.ttf", "dejavusans-bold.ttf"] if kalin else ["roboto-regular.ttf", "liberationsans-regular.ttf", "dejavusans.ttf"]
    for h in hedef:
        for y in tum:
            if os.path.basename(y).lower() == h:
                try:
                    return ImageFont.truetype(y, boyut)
                except Exception:
                    pass
    return ImageFont.load_default()

def mw(d, m, f):
    b = d.textbbox((0, 0), m, font=f)
    return b[2] - b[0]

def gy(d, pos, m, f, col, of=3):
    d.text((pos[0] + of, pos[1] + of), m, font=f, fill=(0, 0, 0, 175))
    d.text(pos, m, font=f, fill=col)

def sar(d, m, f, lim):
    sat, cur = [], ""
    for k in m.split():
        t = (cur + " " + k).strip()
        if mw(d, t, f) <= lim:
            cur = t
        else:
            if cur:
                sat.append(cur)
            cur = k
    if cur:
        sat.append(cur)
    return sat

def ikon_ciz(tip):
    from PIL import Image, ImageDraw, ImageFilter
    img = Image.new("RGBA", (320, 320), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if tip == "gunesli":
        p = Image.new("RGBA", (320, 320), (0, 0, 0, 0))
        ImageDraw.Draw(p).ellipse([40, 40, 280, 280], fill=(255, 195, 55, 130))
        img = Image.alpha_composite(img, p.filter(ImageFilter.GaussianBlur(24)))
        d = ImageDraw.Draw(img)
        d.ellipse([96, 96, 224, 224], fill=(255, 214, 70, 255))
        d.ellipse([112, 112, 208, 208], fill=(255, 240, 155, 255))
        for i in range(8):
            a = i * math.pi / 4
            d.line([(160 + math.cos(a) * 86, 160 + math.sin(a) * 86), (160 + math.cos(a) * 124, 160 + math.sin(a) * 124)], fill=(255, 230, 125, 255), width=16)
    elif tip == "bulutlu":
        d.ellipse([48, 122, 174, 244], fill=(226, 236, 248, 245))
        d.ellipse([104, 76, 244, 218], fill=(248, 251, 255, 255))
        d.ellipse([172, 126, 280, 244], fill=(226, 236, 248, 245))
        d.rectangle([108, 174, 226, 244], fill=(238, 244, 252, 250))
    elif tip in ("yagmurlu", "karli"):
        c1, c2 = ((203, 218, 236, 245), (236, 244, 252, 255)) if tip == "yagmurlu" else ((226, 238, 250, 245), (250, 253, 255, 255))
        d.ellipse([48, 82, 170, 194], fill=c1)
        d.ellipse([102, 42, 238, 176], fill=c2)
        d.ellipse([172, 86, 276, 194], fill=c1)
        d.rectangle([106, 132, 222, 194], fill=c2)
        if tip == "yagmurlu":
            for rx in (104, 164, 224):
                d.line([(rx, 216), (rx - 24, 278)], fill=(56, 189, 248, 255), width=16)
        else:
            for sx, sy in [(100, 246), (164, 266), (228, 238)]:
                d.ellipse([sx - 14, sy - 14, sx + 14, sy + 14], fill=(224, 242, 254, 255))
    else:
        for y, x1, x2 in [(104, 46, 268), (156, 74, 286), (208, 38, 244)]:
            d.rounded_rectangle([x1, y, x2, y + 24], radius=12, fill=(216, 228, 242, 245))
    return img.resize((168, 168), getattr(Image, "Resampling", Image).LANCZOS)

def kart_olustur(hava, piyasa, soz, yazar, tarih_uzun, yol):
    from PIL import Image, ImageDraw, ImageFilter
    W, H = 1500, 1200
    lanczos = getattr(Image, "Resampling", Image).LANCZOS
    bilinear = getattr(Image, "Resampling", Image).BILINEAR
    tip = hava["tip"]
    pal = {
        "gunesli": ((10, 32, 84), (196, 104, 28), (253, 224, 118)),
        "bulutlu": ((11, 22, 52), (38, 72, 118), (147, 197, 253)),
        "yagmurlu": ((7, 18, 42), (18, 62, 104), (103, 232, 249)),
        "karli": ((10, 28, 64), (36, 86, 138), (186, 230, 253)),
        "sisli": ((16, 26, 44), (58, 78, 104), (226, 232, 240)),
    }
    ust, alt, vurgu = pal.get(tip, pal["bulutlu"])
    taban = Image.new("RGBA", (W, H))
    td = ImageDraw.Draw(taban)
    for y in range(H):
        t = y / (H - 1)
        td.line([(0, y), (W, y)], fill=tuple(int(ust[i] + (alt[i] - ust[i]) * t) for i in range(3)) + (255,))

    ek = Image.new("RGBA", (450, 360), (0, 0, 0, 0))
    ed = ImageDraw.Draw(ek)
    if tip == "gunesli":
        ed.ellipse([190, -140, 560, 240], fill=(255, 190, 60, 110))
        ed.ellipse([290, -50, 480, 150], fill=(255, 240, 165, 150))
        ed.polygon([(310, 0), (410, 0), (190, 360), (65, 360)], fill=(255, 225, 135, 36))
        efekt = ek.filter(ImageFilter.GaussianBlur(18)).resize((W, H), bilinear)
    elif tip == "bulutlu":
        for bx, by, bw, bh, a in [(15, 12, 240, 90, 72), (190, 85, 260, 100, 58), (300, 24, 210, 80, 66)]:
            ed.ellipse([bx, by, bx + bw, by + bh], fill=(195, 222, 255, a))
        efekt = ek.filter(ImageFilter.GaussianBlur(22)).resize((W, H), bilinear)
    elif tip == "sisli":
        for i in range(4):
            ed.ellipse([-60, 24 + i * 84, 510, 98 + i * 84], fill=(218, 230, 245, 55))
        efekt = ek.filter(ImageFilter.GaussianBlur(22)).resize((W, H), bilinear)
    else:
        efekt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        fd = ImageDraw.Draw(efekt)
        if tip == "yagmurlu":
            for i in range(72):
                x, y, uz = (i * 137) % W, (i * 89) % H, 54 + (i % 3) * 18
                fd.line([(x, y), (x - int(uz * 0.45), y + uz)], fill=(165, 220, 255, 115), width=3)
        else:
            for i in range(64):
                x, y, r = (i * 151) % W, (i * 97) % H, 4 + (i % 5)
                fd.ellipse([x - r, y - r, x + r, y + r], fill=(240, 248, 255, 165))

    kare = Image.alpha_composite(taban, efekt)
    ui = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ui)

    f_seh, f_dur, f_tar = font_yukle(40, True), font_yukle(44, True), font_yukle(34)
    f_his, f_sic, f_kb = font_yukle(32, True), font_yukle(148, True), font_yukle(34, True)
    f_roz, f_et, f_db = font_yukle(52, True), font_yukle(54, True), font_yukle(68, True)
    f_dk, f_soz, f_yaz = font_yukle(64, True), font_yukle(46), font_yukle(38, True)

    gy(d, (44, 34), hava["baslik"], f_seh, vurgu + (255,), 2)
    gy(d, (44, 90), f"{hava['durum']}  •  {hava['min']}°/{hava['max']}°  •  Yağış %{hava['yagis']}", f_dur, (255, 255, 255, 255), 3)
    gy(d, (44, 154), tarih_uzun, f_tar, (226, 232, 240, 245), 2)

    s_str = f"{hava['sicak']}°"
    sw = mw(d, s_str, f_sic)
    gy(d, (1456 - sw, 20), s_str, f_sic, (255, 255, 255, 255), 4)
    h_str = f"Hissedilen {hava['his']}°"
    gy(d, (1456 - mw(d, h_str, f_his), 184), h_str, f_his, (241, 245, 249, 255), 3)
    ui.alpha_composite(ikon_ciz(tip), (max(910, 1456 - sw - 188), 32))

    # DOVIZ
    d.rounded_rectangle([36, 235, 736, 845], radius=38, fill=(8, 14, 28, 188), outline=(255, 255, 255, 68), width=3)
    d.line([(82, 237), (690, 237)], fill=(255, 255, 255, 115), width=2)
    d.text((72, 266), "DÖVİZ KURLARI", font=f_kb, fill=(148, 163, 184, 255))
    d.line([(72, 322), (702, 322)], fill=(255, 255, 255, 38), width=2)
    for sem, ad, val, yy, renk in [("$", "Dolar", tl_yaz(piyasa["usd"], 2), 376, (16, 185, 129, 250)), ("€", "Euro", tl_yaz(piyasa["eur"], 2), 594, (59, 130, 246, 250))]:
        d.rounded_rectangle([72, yy, 168, yy + 96], radius=26, fill=renk)
        d.text((120 - mw(d, sem, f_roz) // 2, yy + 15), sem, font=f_roz, fill=(255, 255, 255, 255))
        d.text((192, yy + 16), ad, font=f_et, fill=(241, 245, 249, 255))
        d.text((702 - mw(d, val, f_db), yy + 8), val, font=f_db, fill=(255, 255, 255, 255))
    d.line([(72, 536), (702, 536)], fill=(255, 255, 255, 32), width=2)

    # ALTIN
    d.rounded_rectangle([764, 235, 1464, 845], radius=38, fill=(8, 14, 28, 188), outline=(251, 191, 36, 90), width=3)
    d.line([(810, 237), (1418, 237)], fill=(253, 224, 71, 135), width=2)
    d.text((800, 266), "ALTIN PİYASASI", font=f_kb, fill=(251, 191, 36, 255))
    d.line([(800, 322), (1430, 322)], fill=(255, 255, 255, 38), width=2)
    for i, (ad, val, yy) in enumerate([("Gram", tl_yaz(piyasa["gram"], 0), 364), ("Yarım", tl_yaz(piyasa["yarim"], 0), 516), ("Tam", tl_yaz(piyasa["tam"], 0), 668)]):
        d.ellipse([800, yy + 24, 832, yy + 56], fill=(245, 158, 11, 255))
        d.text((856, yy + 8), ad, font=f_et, fill=(241, 245, 249, 255))
        d.text((1430 - mw(d, val, f_dk), yy + 2), val, font=f_dk, fill=(254, 243, 199, 255))
        if i < 2:
            d.line([(800, yy + 116), (1430, yy + 116)], fill=(255, 255, 255, 28), width=2)

    # GUNUN SOZU
    d.rounded_rectangle([36, 874, 1464, 1164], radius=34, fill=(6, 11, 22, 205), outline=(255, 255, 255, 58), width=3)
    d.line([(82, 876), (1418, 876)], fill=(255, 255, 255, 92), width=2)
    d.rounded_rectangle([66, 906, 80, 1132], radius=7, fill=(245, 158, 11, 255))
    sat = sar(d, f"“{soz}”", f_soz, 1320)
    if len(sat) > 2:
        f_soz = font_yukle(40)
        sat = sar(d, f"“{soz}”", f_soz, 1320)[:2]
    if len(sat) == 1:
        d.text((108, 938), sat[0], font=f_soz, fill=(248, 250, 252, 255))
        yy = 1076
    else:
        d.text((108, 906), sat[0], font=f_soz, fill=(248, 250, 252, 255))
        d.text((108, 976), sat[1], font=f_soz, fill=(248, 250, 252, 255))
        yy = 1084
    y_str = f"— {yazar}"
    d.text((1428 - mw(d, y_str, f_yaz), yy), y_str, font=f_yaz, fill=(251, 191, 36, 255))

    Image.alpha_composite(kare, ui).convert("RGB").resize((1200, 960), lanczos).save(yol, "JPEG", quality=88, optimize=True)
    return True

def brifing_gonder():
    alicilar = alicilari_coz()
    if not alicilar:
        raise RuntimeError("NTFY_TOPIC eksik!")
    simdi = datetime.now(TR_TZ)
    saat = simdi.strftime("%H:%M")
    tarih_kisa = f"{simdi.day} {AYLAR[simdi.month]} {simdi.year}, {GUNLER[simdi.weekday()]}"
    tarih_uzun = f"{tarih_kisa}  •  {saat}"
    vakit = vakit_basligi(simdi.hour)
    piyasa = piyasa_getir()
    soz, yazar = gunun_sozunu_sec()
    cache, ok = {}, 0

    for idx, (topic, sehir) in enumerate(alicilar):
        key = tr_lo(sehir)
        if key not in cache:
            hava = hava_getir(sehir)
            yol, bayt = f"kart_{idx}.jpg", None
            try:
                if kart_olustur(hava, piyasa, soz, yazar, tarih_uzun, yol) and os.path.exists(yol):
                    bayt = open(yol, "rb").read()
            except Exception as e:
                print(f"Kart hatasi: {e}")
            cache[key] = (hava, bayt)
        hava, bayt = cache[key]

        if idx == 0:
            with open("veri.json", "w", encoding="utf-8") as f:
                json.dump({
                    "vakit": vakit, "saat": saat, "tarih": tarih_kisa, "hava": hava,
                    "piyasa": {
                        "usd": tl_yaz(piyasa["usd"], 2), "eur": tl_yaz(piyasa["eur"], 2),
                        "gram": tl_yaz(piyasa["gram"], 0), "yarim": tl_yaz(piyasa["yarim"], 0),
                        "tam": tl_yaz(piyasa["tam"], 0),
                    },
                    "soz": soz, "yazar": yazar,
                }, f, ensure_ascii=False, indent=2)

        baslik = f"{hava['ikon']} {vakit} • {hava['kisa']} {hava['sicak']}°C"
        mesaj = f"Dolar {tl_yaz(piyasa['usd'], 2)} • Euro {tl_yaz(piyasa['eur'], 2)} • Gram {tl_yaz(piyasa['gram'], 0)}\n“{soz}” — {yazar}"
        url, gitti = f"https://ntfy.sh/{topic}", False
        if bayt:
            try:
                r = requests.put(url, params={"title": "\u200b", "message": "\u200b", "priority": "high", "click": WEB_URL},
                    headers={"Filename": "gunluk_brifing.jpg", "Content-Type": "image/jpeg"}, data=bayt, timeout=45)
                gitti = r.ok
                if not r.ok:
                    print(f"ntfy gorsel hatasi: {r.status_code} {r.text}")
            except Exception as e:
                print(f"ntfy baglanti hatasi: {e}")
        if not gitti:
            r = requests.post(url, params={"title": baslik, "priority": "high", "click": WEB_URL}, data=mesaj.encode("utf-8"), timeout=20)
            gitti = r.ok
        if gitti:
            ok += 1
    if ok == 0:
        raise RuntimeError("ntfy gonderimi basarisiz!")
    print(f"[{saat}] {vakit} {ok}/{len(alicilar)} kanala gonderildi.")

if __name__ == "__main__":
    brifing_gonder()
