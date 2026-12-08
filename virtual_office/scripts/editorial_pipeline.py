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
    # Daily Scope premium pink price-comparison template (1080x1350).
    image=Image.new('RGB',SIZE,'#FCEAF0'); draw=ImageDraw.Draw(image)
    # soft blush background and editorial canvas
    for y in range(SIZE[1]):
        t=y/(SIZE[1]-1); c=(int(255-8*t),int(239-34*t),int(245-25*t)); draw.line((0,y,1080,y),fill=c)
    draw.rounded_rectangle((34,28,1046,1320),radius=46,fill='#FFF9FB')
    draw.text((72,58),'Daily Scope',font=font(54,True),fill='#9B164F')
    draw.text((76,119),'✦ Yapay Zeka fırsat radarı kullanılmıştır',font=font(22),fill='#6C3650')
    draw.rounded_rectangle((742,42,1000,142),radius=36,fill='#C60058')
    draw.text((780,66),'Günün',font=font(28,True),fill='white'); draw.text((765,101),'Bakım Fırsatı',font=font(27,True),fill='white')
    draw.text((72,205),p.get('brand','').replace('Schwarzkopf ',''),font=font(31,True),fill='#142A50')
    wrapped(draw,p['title'],72,250,font(47,True),'#142A50',430,3,2)
    draw.rounded_rectangle((72,420,435,475),radius=26,fill='#F5B5D0')
    draw.text((96,431),'Nemlendirici Bakım',font=font(27,True),fill='#71163D')
    # product photography in a clean studio frame
    draw.rounded_rectangle((470,175,1005,795),radius=34,fill='#F8E7ED')
    photo=ImageOps.contain(fetch_image(p['image_url']),(490,570),method=Image.Resampling.LANCZOS)
    px=470+(535-photo.width)//2; py=185+(590-photo.height)//2; image.paste(photo,(px,py))
    draw.rounded_rectangle((800,190,982,270),radius=38,fill='#C60058')
    draw.text((827,211),p.get('variant',''),font=font(32,True),fill='white')
    # three concise benefit chips
    benefits=['Kuru ve nemsiz saçlar için','Hyaluron + deniz yosunu','Yumuşak ve canlı saçlar']
    for i,label in enumerate(benefits):
        yy=505+i*78; draw.rounded_rectangle((72,yy,440,yy+62),radius=22,fill='#FFF0F5',outline='#F2C5D5',width=2)
        draw.ellipse((88,yy+12,126,yy+50),fill='#D91D69'); draw.text((100,yy+16),'✓',font=font(24,True),fill='white')
        draw.text((142,yy+17),label,font=font(19,True),fill='#442235')
    # price blocks, populated only from the researched source record
    prices=p.get('prices',[]); prices=[x for x in prices if isinstance(x.get('price_try'),(int,float))]
    prices.sort(key=lambda x:x['price_try'])
    if prices:
        best=prices[0]; regular=max(prices,key=lambda x:x['price_try'])
        draw.rounded_rectangle((60,835,535,1190),radius=34,fill='#C9005B')
        draw.text((105,865),'EN DÜŞÜK FİYAT' if len(prices)>1 else 'KONTROL EDİLEN FİYAT',font=font(30 if len(prices)==1 else 35,True),fill='white')
        draw.rounded_rectangle((88,920,510,1080),radius=26,fill='#FFF9FB')
        draw.text((125,944),f"{int(best['price_try'])} TL",font=font(82,True),fill='#B40050')
        draw.text((125,1092),best.get('store',''),font=font(34,True),fill='white')
        draw.rounded_rectangle((565,835,1020,1190),radius=34,fill='#FFF9FB',outline='#F1C5D5',width=3)
        draw.text((610,865),'DİĞER MAĞAZALARDA' if len(prices)>1 else 'KAYNAK BİLGİSİ',font=font(28,True),fill='#4A2035')
        for i,row in enumerate(prices[1:4]):
            yy=930+i*75; draw.line((600,yy+57,985,yy+57),fill='#F0D5DF',width=2)
            draw.text((610,yy),row.get('store',''),font=font(24,True),fill='#4A2035')
            draw.text((965,yy),f"{int(row['price_try'])} TL",font=font(25,True),fill='#B40050',anchor='ra')
            if row.get('member_price_try'):
                draw.text((610,yy+31),f"Kart fiyatı {int(row['member_price_try'])} TL",font=font(17),fill='#86576A')
        if regular['price_try']>best['price_try']:
            saving=round((1-best['price_try']/regular['price_try'])*100)
            draw.rounded_rectangle((70,1210,420,1290),radius=35,fill='#A9004C')
            draw.text((105,1224),f'%{saving} fiyat avantajı',font=font(27,True),fill='white')
    checked=p.get('prices',[{}])[0].get('checked_at','') if p.get('prices') else ''
    draw.text((455,1233),f'Fiyatlar {checked} tarihinde kontrol edilmiştir; değişebilir.',font=font(17),fill='#65364B')
    image.save(output,format='PNG',optimize=True); return output
def main():
    source=load(SOURCE,{"products":[]}); designs=load(DESIGNS,{"designs":[]}); drafts=load(DRAFTS,{"drafts":[]})
    controller=load(DATA / "controller_results.json",{"tasks":[]})
    # Fail closed: a researched seed or a populated price field is NOT verification.
    # Require Controller to verify this exact product URL, exact variant, seller,
    # live TRY price and in-stock state before any image/caption enters the queue.
    verified_by_url={}
    for task in controller.get("tasks",[]):
        verification=task.get("verification",{})
        if task.get("status")=="verified" and all([
            verification.get("product_url"), verification.get("product_name"),
            verification.get("variant"), verification.get("seller"),
            isinstance(verification.get("price_try"),(int,float)),
            verification.get("availability")=="in_stock",
            verification.get("currency")=="TRY",
            verification.get("checked_at_utc")
        ]):
            verified_by_url[verification["product_url"]]=verification
    design_items=[x for x in designs.get("designs",[]) if not str(x.get("id","")).startswith("DS-GLISS-")]
    draft_items=[x for x in drafts.get("drafts",[]) if not str(x.get("id","")).startswith("DS-GLISS-")]
    POSTS.mkdir(parents=True,exist_ok=True); created=[]
    eligible=[]
    for product in source.get("products",[]):
        proof=verified_by_url.get(product.get("product_url"))
        if not proof:
            continue
        if str(proof.get("variant","")).casefold()!=str(product.get("variant","")).casefold():
            continue
        eligible.append((product,proof))
    for p, proof in eligible:
        # Never use cached/editorial price arrays; only the Controller's live proof.
        p=dict(p)
        p["prices"]=[{"store":proof.get("seller",""),"price_try":proof.get("price_try"),"checked_at":proof.get("checked_at_utc","")}]
        p["variant"]=proof.get("variant","")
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
    print(json.dumps({"editorial_posts_created":created,"verified_seed_count":len(eligible),"design_count":len(design_items),"draft_count":len(draft_items),"size":"1080x1350","gate":"exact Controller proof required"},ensure_ascii=False))

if __name__=="__main__": main()
