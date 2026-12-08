"""Editorial product pipeline: creates image-led discovery posts from sourced product records.
No price/savings claims are added unless a future price adapter verifies them independently.
"""
from datetime import datetime, timezone
from pathlib import Path
from io import BytesIO
from urllib.request import Request, urlopen
from urllib.parse import urlparse
import json, re
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SOURCE = DATA / "editorial_products.json"
DESIGNS = DATA / "design_results.json"
DRAFTS = DATA / "content_drafts.json"
POSTS = DATA / "generated_posts"
SIZE = (1080, 1350)
ALLOWED_IMAGE_HOSTS = ("images.migrosone.com",)

def load(path, fallback):
    try: return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError): return fallback

def font(size, bold=False):
    paths = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"]
    for path in paths:
        try: return ImageFont.truetype(path, size)
        except OSError: pass
    return ImageFont.load_default()

def safe_name(value):
    return re.sub(r"[^A-Za-z0-9_-]+", "_", value)[:64] or "product"

def fetch_image(url):
    parsed = urlparse(url)
    if parsed.scheme != "https" or not any(parsed.hostname == h or (parsed.hostname or "").endswith("." + h) for h in ALLOWED_IMAGE_HOSTS):
        raise ValueError("Image host is not allowlisted")
    req = Request(url, headers={"User-Agent":"DailyScopeEditorial/1.0","Accept":"image/*"})
    with urlopen(req, timeout=20) as response:
        ctype = response.headers.get("Content-Type","").lower()
        raw = response.read(8_000_001)
    if not ctype.startswith("image/") or len(raw) > 8_000_000: raise ValueError("Invalid bounded image response")
    image = Image.open(BytesIO(raw)).convert("RGB")
    if image.width < 250 or image.height < 250: raise ValueError("Product image resolution too small")
    return image

def wrapped(draw, text, x, y, fnt, fill, width, max_lines=3, spacing=8):
    lines=[]; line=""
    for word in str(text).split():
        trial=(line+" "+word).strip()
        if line and draw.textbbox((0,0),trial,font=fnt)[2] > width:
            lines.append(line); line=word
        else: line=trial
    if line: lines.append(line)
    for line in lines[:max_lines]:
        draw.text((x,y),line,font=fnt,fill=fill); y += fnt.size+spacing
    return y

def make_post(p, output):
    image=Image.new("RGB",SIZE,"#F7E6EC"); draw=ImageDraw.Draw(image)
    draw.rounded_rectangle((42,42,1038,1308),radius=42,fill="#FFF9FB")
    draw.text((82,78),"DAILY SCOPE SEÇTİ",font=font(42,True),fill="#71334E")
    draw.text((84,132),"Yapay Zeka fırsat radarı kullanılmıştır",font=font(22),fill="#86576A")
    draw.text((82,205),"GÜNÜN ÜRÜN KEŞFİ",font=font(30,True),fill="#B24D76")
    photo=ImageOps.contain(fetch_image(p["image_url"]),(790,650),method=Image.Resampling.LANCZOS)
    frame=(145,265,935,905); draw.rounded_rectangle(frame,radius=30,fill="#F2E3E8")
    px=frame[0]+(frame[2]-frame[0]-photo.width)//2; py=frame[1]+(frame[3]-frame[1]-photo.height)//2
    image.paste(photo,(px,py))
    y=wrapped(draw,p["title"],82,950,font(44,True),"#4F2639",900,2,8)
    draw.text((84,y+8),f'{p["brand"]}  ·  {p["variant"]}',font=font(26),fill="#86576A")
    draw.rounded_rectangle((82,1110,998,1225),radius=24,fill="#F7E6EC")
    wrapped(draw,p["description"],108,1132,font(23),"#5D3A4A",860,3,5)
    draw.text((84,1260),"Fiyat ve stok: mağaza sayfasında kontrol edin.",font=font(18),fill="#86576A")
    image.save(output,format="PNG",optimize=True)
    return output

def main():
    source=load(SOURCE,{"products":[]}); designs=load(DESIGNS,{"designs":[]}); drafts=load(DRAFTS,{"drafts":[]})
    design_items=[x for x in designs.get("designs",[]) if not str(x.get("id","")).startswith("DS-GLISS-")]
    draft_items=[x for x in drafts.get("drafts",[]) if not str(x.get("id","")).startswith("DS-GLISS-")]
    POSTS.mkdir(parents=True,exist_ok=True); created=[]
    for p in source.get("products",[]):
        if not all([p.get("id"),p.get("title"),p.get("image_url"),p.get("product_url"),p.get("identity_sources")]): continue
        stem=safe_name(p["id"]); make_post(p,POSTS/f"{stem}.png")
        with Image.open(POSTS/f"{stem}.png") as check:
            if check.size != SIZE: raise RuntimeError("Wrong image dimensions")
        design_items.append({"id":p["id"],"title":p["title"],"image_file_png":f"generated_posts/{stem}.png","image_size":"1080x1350","status":"editorial_discovery_ready","product_url":p["product_url"],"image_source":p.get("image_source",""),"verification_level":"product_identity_and_image"})
        sources="\n".join(f'• {s["name"]}: {s["url"]}' for s in p["identity_sources"])
        caption=(f'💗 Günün ürün keşfi: {p["title"]}\n\n{p.get("description","")}\n\nÜrün: {p["brand"]} · {p["variant"]}\nKategori: {p.get("category","")}\n\nÜrün kaynakları:\n{sources}\n\nFiyat ve stok mağazaya ve zamana göre değişebilir; satın almadan önce mağaza sayfasından kontrol edin.\n\n#DailyScope #ÜrünKeşfi #Alışveriş #KişiselBakım #SaçBakımı #Gliss')
        draft_items.append({"id":p["id"],"title":p["title"],"caption":caption,"product_url":p["product_url"],"image_file_png":f"generated_posts/{stem}.png","image_status":"design_ready","approval_status":"pending_human_approval","post_type":"product_discovery","verification_level":"product_identity_and_image","price_status":p.get("price_status","Fiyat bilgisi kullanılmıyor."),"sources":p["identity_sources"],"note":"Ürün kimliği ve görsel kaynağı araştırıldı. Fiyat/indirim iddiası içermez; paylaşım öncesi ürün ve bağlantılar yeniden kontrol edilmelidir."})
        created.append(p["id"])
    designs.update({"designs":design_items,"checked_at_utc":datetime.now(timezone.utc).isoformat(),"design_count":len(design_items),"editorial_pipeline":"enabled"})
    drafts.update({"drafts":draft_items,"checked_at_utc":datetime.now(timezone.utc).isoformat(),"draft_count":len(draft_items),"editorial_pipeline":"enabled"})
    DESIGNS.write_text(json.dumps(designs,ensure_ascii=False,indent=2),encoding="utf-8")
    DRAFTS.write_text(json.dumps(drafts,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"editorial_posts_created":created,"design_count":len(design_items),"draft_count":len(draft_items),"size":"1080x1350"},ensure_ascii=False))

if __name__=="__main__": main()
