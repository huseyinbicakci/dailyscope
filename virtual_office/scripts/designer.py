"""Designer: create 4:5 editorial SVG cards for Controller-verified products only."""
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape
import json, re

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CTRL = DATA / "controller_results.json"
OUT = DATA / "design_results.json"
POSTS = DATA / "generated_posts"

def safe_name(value):
    return re.sub(r"[^A-Za-z0-9_-]+","_",value)[:50] or "product"

def main():
    controller = json.loads(CTRL.read_text(encoding="utf-8")) if CTRL.exists() else {}
    designs = []
    POSTS.mkdir(parents=True,exist_ok=True)
    for task in controller.get("tasks",[]):
        if task.get("status") != "verified":
            continue
        v=task.get("verification",{})
        name=escape(v.get("product_name","Ürün"))
        variant=escape(v.get("variant",""))
        seller=escape(v.get("seller",""))
        price=f'{float(v["price_try"]):,.2f}'.replace(",","X").replace(".",",").replace("X",".")
        price=escape(price)
        image=v.get("image_url","")
        image_tag=""
        if image.startswith("https://") or image.startswith("http://"):
            image_tag=f'<image href="{escape(image)}" x="180" y="270" width="720" height="470" preserveAspectRatio="xMidYMid meet"/>'
        else:
            image_tag='<text x="540" y="500" text-anchor="middle" font-family="Arial" font-size="34" fill="#7D5364">ÜRÜN GÖRSELİ BEKLİYOR</text>'
        svg=f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1080" height="1350" viewBox="0 0 1080 1350">
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#F8E7EA"/><stop offset="1" stop-color="#E9C8D0"/></linearGradient></defs>
<rect width="1080" height="1350" fill="url(#bg)"/>
<text x="80" y="105" font-family="Arial" font-size="34" font-weight="bold" letter-spacing="5" fill="#6F354D">DAILY SCOPE</text>
<text x="80" y="170" font-family="Arial" font-size="24" letter-spacing="3" fill="#86576A">GÜNÜN ÜRÜN KEŞFİ</text>
<rect x="80" y="230" width="920" height="560" rx="34" fill="#FFF9FA" opacity=".92"/>
{image_tag}
<text x="80" y="900" font-family="Arial" font-size="48" font-weight="bold" fill="#54283B">{name[:42]}</text>
<text x="80" y="965" font-family="Arial" font-size="27" fill="#805568">{variant[:64]}</text>
<text x="80" y="1085" font-family="Arial" font-size="26" fill="#805568">KONTROL EDİLEN FİYAT</text>
<text x="80" y="1175" font-family="Arial" font-size="76" font-weight="bold" fill="#6F2947">{price} TL</text>
<text x="80" y="1240" font-family="Arial" font-size="22" fill="#805568">Satıcı: {seller[:55]}</text>
<text x="80" y="1300" font-family="Arial" font-size="18" fill="#805568">Fiyat ve stok kontrol zamanı içerik açıklamasında belirtilir.</text>
</svg>'''
        filename=f'{safe_name(task.get("id","product"))}.svg'
        (POSTS/filename).write_text(svg,encoding="utf-8")
        designs.append({"id":task.get("id"),"title":v.get("product_name"),"image_file":f"generated_posts/{filename}","status":"design_ready","product_url":v.get("product_url")})
    payload={"status":"ok","checked_at_utc":datetime.now(timezone.utc).isoformat(),"design_count":len(designs),"designs":designs,"limitations":"Görseller yalnızca Controller tarafından doğrulanmış ürünler için oluşturulur. Ürün fotoğrafı bulunamazsa görsel alanı yer tutucu olarak kalır."}
    OUT.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({"designs":len(designs)},ensure_ascii=False))

if __name__=="__main__":
    main()
