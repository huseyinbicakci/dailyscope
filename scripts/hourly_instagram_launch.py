import os, io, time, textwrap, hashlib
from datetime import datetime, timezone
from PIL import Image, ImageDraw, ImageFont
import requests
from supabase import create_client

TOKEN = os.environ["INSTAGRAM_ACCESS_TOKEN"].strip()
IG_ID = os.environ.get("INSTAGRAM_USER_ID", "").strip() or "17841411996389216"
VERSION = os.environ.get("META_GRAPH_VERSION", "").strip() or "v24.0"
SUPABASE_URL = os.environ["SUPABASE_URL"].strip()
SUPABASE_KEY = os.environ["SUPABASE_KEY"].strip()
BUCKET = "ds-social-media"

POSTS = [
    ("AKILLI ALIŞVERİŞİN 3 KURALI", "İhtiyacını belirle. Alternatifleri karşılaştır. Son kararı toplam maliyet ve kullanım ömrüne göre ver.", "İyi alışveriş en ucuz ürünü değil, ihtiyacını en doğru karşılayanı bulmaktır."),
    ("SEPETE ATMADAN ÖNCE", "Ürün ölçülerini, içerik listesini ve satıcı puanını kontrol et. Yorumlarda özellikle son kullanıcı deneyimlerine bak.", "Bir dakikalık kontrol, yanlış alışverişin önüne geçebilir."),
    ("İNDİRİM Mİ, GERÇEK FIRSAT MI?", "Etiketteki indirim oranına değil, ürünün geçmiş fiyatına ve farklı mağazalardaki güncel fiyatına bak.", "İndirim yüzdesi tek başına tasarruf anlamına gelmez."),
    ("ÜRÜN YORUMLARINI OKUMA TAKTİĞİ", "En yeni yorumları incele. Fotoğraflı değerlendirmeleri oku. Tekrarlanan şikâyetleri özellikle not et.", "Yorumların ortak noktası, tek bir yüksek puandan daha fazla şey anlatır."),
    ("AYNI ÜRÜNÜ MÜ KIYASLIYORSUN?", "Model kodu, hacim, beden, renk ve paket adedini karşılaştır. Benzer görünen ürünler aynı ürün olmayabilir.", "Doğru fiyat karşılaştırması, doğru ürün eşleşmesiyle başlar."),
    ("SATIN ALMADAN ÖNCE SATICI KONTROLÜ", "Satıcının unvanını, iade koşullarını, teslimat bilgisini ve ürünün orijinalliğine ilişkin açıklamaları kontrol et.", "Ürün kadar satıcı da alışveriş deneyiminin parçasıdır."),
    ("KOZMETİK ALIŞVERİŞİNDE", "Cilt tipini ve ürünün içerik listesini dikkate al. Sana uygunluğu konusunda emin değilsen uzman görüşü al.", "Popüler olan her ürün herkes için uygun olmayabilir."),
    ("TEKNOLOJİDE GİZLİ MALİYET", "Garanti süresi, servis ağı, aksesuar ihtiyacı ve enerji tüketimini de hesaba kat.", "Etiket fiyatı, toplam sahip olma maliyetinin tamamı değildir."),
    ("MODADA DOĞRU KIYAS", "Beden tablosunu ürün ölçüleriyle karşılaştır. Kumaş içeriğini ve iade şartlarını siparişten önce oku.", "Doğru beden ve malzeme, fiyat kadar önemli."),
    ("EV ALIŞVERİŞİNDE ÖLÇÜ AL", "Ürünün en, boy ve derinliğini kontrol et. Kapı, merdiven ve yerleşim alanını da hesaba kat.", "Ölçmeden alınan büyük ürün, büyük sürpriz olabilir."),
    ("KAMPANYA TAKVİMİNE DİKKAT", "Acele karar verme. Kampanya bitiş saatini, kupon koşullarını, minimum sepet tutarını ve kargo ücretini incele.", "Koşulları okumadan verilen sipariş, beklenen tasarrufu sağlamayabilir."),
    ("DAILY SCOPE ALIŞVERİŞ NOTU", "Daha çok seçenek gör. Bilgiyi karşılaştır. İhtiyacına uygun kararı ver.", "See More. Spend Smarter. Daily Scope ile bilinçli alışveriş.")
]

def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()

def make_image(index, title, body, takeaway):
    im = Image.new("RGB", (1080, 1350), (8, 13, 27))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((42, 42, 1038, 1308), radius=42, outline=(46, 91, 160), width=3)
    d.text((92, 92), "DAILY SCOPE", font=font( thirty:=32, True), fill=(125, 177, 255))
    d.text((92, 158), f"AKILLI ALIŞVERİŞ NOTLARI  /  {index:02d}", font=font(24), fill=(160, 177, 202))
    d.rounded_rectangle((92, 260, 988, 1050), radius=30, fill=(16, 29, 51))
    y = 340
    for line in textwrap.wrap(title, width=22):
        d.text((142, y), line, font=font(58, True), fill=(247, 249, 253))
        y += 82
    y += 45
    for line in textwrap.wrap(body, width=34):
        d.text((142, y), line, font=font(34), fill=(210, 222, 241))
        y += 58
    d.line((142, 880, 930, 880), fill=(49, 86, 137), width=2)
    for line in textwrap.wrap(takeaway, width=48):
        d.text((142, 920), line, font=font(27, True), fill=(127, 185, 255))
        # keep short takeaway on one/two lines
        break
    d.text((92, 1160), "SEE MORE. SPEND SMARTER.", font=font(28, True), fill=(125, 177, 255))
    d.text((92, 1220), "@dailyscope.world", font=font(25), fill=(171, 190, 218))
    out = io.BytesIO()
    im.save(out, "JPEG", quality=92, optimize=True)
    return out.getvalue()

def wait_ready(base, container_id):
    for _ in range(30):
        r = requests.get(f"{base}/{container_id}", params={"fields":"status_code", "access_token":TOKEN}, timeout=20)
        r.raise_for_status()
        state = r.json().get("status_code")
        if state == "FINISHED":
            return
        if state == "ERROR":
            raise RuntimeError(f"Media processing error: {r.text[:500]}")
        time.sleep(2)
    raise TimeoutError("Instagram media processing timed out")

def publish(index):
    title, body, takeaway = POSTS[index-1]
    client = create_client(SUPABASE_URL, SUPABASE_KEY)
    try:
        client.storage.create_bucket(BUCKET, options={"public": True})
    except Exception:
        pass
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    path = f"instagram/hourly-burst/{stamp}-{index:02d}.jpg"
    data = make_image(index, title, body, takeaway)
    client.storage.from_(BUCKET).upload(path, data, file_options={"content-type":"image/jpeg", "upsert":"true"})
    url = client.storage.from_(BUCKET).get_public_url(path)
    if isinstance(url, dict):
        url = url.get("publicUrl") or url.get("publicURL") or url.get("public_url")
    if not url or not str(url).startswith("https://"):
        raise RuntimeError("Public image URL could not be created")
    base = f"https://graph.facebook.com/{VERSION}"
    r = requests.post(f"{base}/{IG_ID}/media", data={
        "image_url": str(url),
        "caption": f"{title}\n\n{body}\n\n{takeaway}\n\nSee More. Spend Smarter.\n\n#DailyScope #AkıllıAlışveriş #AlışverişRehberi #FiyatKarşılaştırma",
        "access_token": TOKEN
    }, timeout=45)
    if not r.ok:
        try:
            details = r.json()
        except Exception:
            details = r.text[:1500]
        raise RuntimeError(f"Instagram media creation failed ({r.status_code}): {details}")
    creation_id = r.json()["id"]
    wait_ready(base, creation_id)
    r = requests.post(f"{base}/{IG_ID}/media_publish", data={"creation_id":creation_id, "access_token":TOKEN}, timeout=60)
    r.raise_for_status()
    media_id = r.json()["id"]
    print(f"PUBLISHED index={index} media_id={media_id} title={title}")

if __name__ == "__main__":
    start = int(os.environ.get("POST_START", "1"))
    end = int(os.environ.get("POST_END", "6"))
    for index in range(start, end+1):
        if index > start:
            print(f"Waiting 60 minutes before post {index}", flush=True)
            time.sleep(3600)
        publish(index)
