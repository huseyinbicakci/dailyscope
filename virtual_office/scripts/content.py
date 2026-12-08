"""Content Manager: create caption drafts only from Controller-verified products."""
from datetime import datetime, timezone
import math
from pathlib import Path
from urllib.parse import urlparse
import json

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CTRL = DATA / "controller_results.json"
DESIGN = DATA / "design_results.json"
OUT = DATA / "content_drafts.json"
ALLOWED_HOSTS = ("trendyol.com", "amazon.com.tr", "hepsiburada.com")

def valid_product(v):
    url = urlparse(str(v.get("product_url", "")))
    host = (url.hostname or "").lower()
    host_ok = url.scheme == "https" and any(host == d or host.endswith("." + d) for d in ALLOWED_HOSTS)
    try:
        price = float(v.get("price_try"))
    except (TypeError, ValueError):
        return False
    return all([
        host_ok, v.get("product_name"), v.get("seller"), v.get("variant"),
        v.get("availability") == "in_stock", v.get("checked_at_utc"),
        math.isfinite(price), price > 0
    ])

def main():
    controller = json.loads(CTRL.read_text(encoding="utf-8")) if CTRL.exists() else {}
    design_data = json.loads(DESIGN.read_text(encoding="utf-8")) if DESIGN.exists() else {"designs": []}
    design_by_id = {d.get("id"): d for d in design_data.get("designs", [])}
    drafts = []
    for task in controller.get("tasks", []):
        v = task.get("verification", {})
        if task.get("status") != "verified" or not valid_product(v):
            continue
        price = f'{float(v["price_try"]):,.2f}'.replace(",", "X").replace(".", ",").replace("X", ".")
        checked = str(v["checked_at_utc"])
        caption = (
            f'🔎 Günün ürün keşfi: {v["product_name"]}\n'
            f'Varyant: {v["variant"]}\n'
            f'Kontrol edilen fiyat: {price} TL\n'
            f'Satıcı: {v["seller"]}\n'
            f'Kontrol zamanı (UTC): {checked}\n\n'
            f'Ürün bağlantısı: {v["product_url"]}\n'
            '#ürünkeşfi #alışveriş #fiyataraştırması'
        )
        design = design_by_id.get(task.get("id"), {})
        drafts.append({
            "id": task["id"], "title": v["product_name"],
            "caption": caption, "product_url": v["product_url"],
            "image_file": design.get("image_file", ""),
            "image_file_png": design.get("image_file_png", ""),
            "image_status": "design_ready" if design.get("image_file_png") else "needs_design",
            "approval_status": "pending_human_approval",
            "note": "Taslak; fiyat ve stok yayından önce yeniden kontrol edilmelidir. Kullanıcı onayı olmadan yayınlanmaz."
        })
    payload = {
        "status": "ok", "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "draft_count": len(drafts), "drafts": drafts,
        "limitations": "Yalnızca Controller tarafından doğrulanmış ve stokta görünen ürünler taslağa alınır. Instagram'a otomatik yayın yapılmaz."
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"drafts": len(drafts)}, ensure_ascii=False))

if __name__ == "__main__":
    main()
