"""Designer: create 4:5 SVG and PNG cards for Controller-verified products only."""
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape
from PIL import Image, ImageDraw, ImageFont, ImageOps
from io import BytesIO
from urllib.request import Request, urlopen
from urllib.parse import urlparse
import json, re

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CTRL = DATA / "controller_results.json"
OUT = DATA / "design_results.json"
POSTS = DATA / "generated_posts"
SIZE = (1080, 1350)

def safe_name(value):
    return re.sub(r"[^A-Za-z0-9_-]+", "_", value)[:50] or "product"

def get_font(size, bold=False):
    path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()

def wrap_text(draw, text, font, max_width):
    lines, current = [], ""
    for word in str(text or "").split():
        trial = (current + " " + word).strip()
        if current and draw.textbbox((0, 0), trial, font=font)[2] > max_width:
            lines.append(current)
            current = word
        else:
            current = trial
    if current:
        lines.append(current)
    return lines

def make_png(path, name, variant, seller, price, checked_at, image_url=''):
    image = Image.new("RGB", SIZE, "#F7E7EB")
    draw = ImageDraw.Draw(image)
    brand, heading = get_font(42, True), get_font(28)
    title, body, small, price_font = get_font(48, True), get_font(30), get_font(22), get_font(76, True)
    draw.rounded_rectangle((48, 48, 1032, 1302), radius=44, fill="#FFF9FA")
    draw.text((92, 95), "DAILY SCOPE", font=brand, fill="#71384F")
    draw.text((92, 168), "GÜNÜN ÜRÜN KEŞFİ", font=heading, fill="#956779")
    draw.rounded_rectangle((92, 238, 988, 760), radius=34, fill="#F4DDE4")
    photo_loaded = False
    if image_url and urlparse(image_url).scheme == "https":
        try:
            request = Request(image_url, headers={"User-Agent": "DailyScopeImage/1.0", "Accept": "image/*"})
            with urlopen(request, timeout=8) as response:
                content_type = response.headers.get("Content-Type", "").lower()
                raw = response.read(6_000_001)
            if content_type.startswith("image/") and len(raw) <= 6_000_000:
                with Image.open(BytesIO(raw)) as source:
                    source = ImageOps.fit(source.convert("RGB"), (860, 500), method=Image.Resampling.LANCZOS)
                    image.paste(source, (110, 250))
                    photo_loaded = True
        except Exception:
            photo_loaded = False
    if not photo_loaded:
        draw.text((540, 410), "ÜRÜN GÖRSELİ", anchor="mm", font=get_font(36, True), fill="#956779")
        draw.text((540, 475), "görsel kaynağına erişilemedi", anchor="mm", font=small, fill="#956779")
    y = 815
    for line in wrap_text(draw, name, title, 880)[:2]:
        draw.text((92, y), line, font=title, fill="#54283B")
        y += 62
    if variant:
        draw.text((92, 950), str(variant)[:72], font=body, fill="#805568")
    draw.text((92, 1030), "KONTROL EDİLEN FİYAT", font=small, fill="#805568")
    draw.text((92, 1070), f"{price} TL", font=price_font, fill="#6F2947")
    draw.text((92, 1190), f"Satıcı: {str(seller)[:58]}", font=small, fill="#805568")
    draw.text((92, 1240), f"Kontrol: {str(checked_at)[:32]} UTC", font=small, fill="#805568")
    image.save(path, format="PNG", optimize=True)

def main():
    controller = json.loads(CTRL.read_text(encoding="utf-8")) if CTRL.exists() else {}
    designs = []
    POSTS.mkdir(parents=True, exist_ok=True)
    for task in controller.get("tasks", []):
        if task.get("status") != "verified":
            continue
        v = task.get("verification", {})
        if not all([v.get("product_name"), v.get("variant"), v.get("seller"),
                    v.get("price_try") is not None, v.get("checked_at_utc")]):
            continue
        name, variant, seller = str(v["product_name"]), str(v["variant"]), str(v["seller"])
        price = f'{float(v["price_try"]):,.2f}'.replace(",", "X").replace(".", ",").replace("X", ".")
        checked = str(v["checked_at_utc"])
        image_tag = '<text x="540" y="500" text-anchor="middle" font-family="Arial" font-size="34" fill="#7D5364">ÜRÜN GÖRSELİ BEKLİYOR</text>'
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1350" viewBox="0 0 1080 1350">
<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#F8E7EA"/><stop offset="1" stop-color="#E9C8D0"/></linearGradient></defs>
<rect width="1080" height="1350" fill="url(#bg)"/>
<text x="80" y="105" font-family="Arial" font-size="34" font-weight="bold" letter-spacing="5" fill="#6F354D">DAILY SCOPE</text>
<text x="80" y="170" font-family="Arial" font-size="24" letter-spacing="3" fill="#86576A">GÜNÜN ÜRÜN KEŞFİ</text>
<rect x="80" y="230" width="920" height="560" rx="34" fill="#FFF9FA" opacity=".92"/>
{image_tag}
<text x="80" y="900" font-family="Arial" font-size="48" font-weight="bold" fill="#54283B">{escape(name[:42])}</text>
<text x="80" y="965" font-family="Arial" font-size="27" fill="#805568">{escape(variant[:64])}</text>
<text x="80" y="1085" font-family="Arial" font-size="26" fill="#805568">KONTROL EDİLEN FİYAT</text>
<text x="80" y="1175" font-family="Arial" font-size="76" font-weight="bold" fill="#6F2947">{escape(price)} TL</text>
<text x="80" y="1240" font-family="Arial" font-size="22" fill="#805568">Satıcı: {escape(seller[:55])}</text>
<text x="80" y="1300" font-family="Arial" font-size="18" fill="#805568">Kontrol zamanı: {escape(checked[:32])} UTC</text>
</svg>'''
        stem = safe_name(task.get("id", "product"))
        svg_path, png_path = POSTS / f"{stem}.svg", POSTS / f"{stem}.png"
        svg_path.write_text(svg, encoding="utf-8")
        make_png(png_path, name, variant, seller, price, checked, v.get('image_url', ''))
        with Image.open(png_path) as check:
            if check.size != SIZE or check.format != "PNG":
                raise RuntimeError(f"Invalid PNG output: {png_path}")
        designs.append({
            "id": task.get("id"), "title": name,
            "image_file": f"generated_posts/{stem}.svg",
            "image_file_png": f"generated_posts/{stem}.png",
            "image_size": "1080x1350", "status": "design_ready",
            "product_url": v.get("product_url", "")
        })
    payload = {
        "status": "ok", "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "design_count": len(designs), "designs": designs,
        "limitations": "PNG ve SVG taslakları yalnızca Controller tarafından doğrulanmış ürünler için üretilir. Ürün görseli yalnızca herkese açık yapılandırılmış veride image URL varsa alınır; erişilemiyorsa yer tutucu gösterilir."
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"designs": len(designs), "pngs": len(designs), "size": "1080x1350"}, ensure_ascii=False))

if __name__ == "__main__":
    main()
