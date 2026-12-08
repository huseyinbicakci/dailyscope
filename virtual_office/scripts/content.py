"""Content Manager: create caption drafts only from controller-verified products."""
from datetime import datetime, timezone
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CTRL = DATA / "controller_results.json"
OUT = DATA / "content_drafts.json"

def main():
    controller = json.loads(CTRL.read_text(encoding="utf-8")) if CTRL.exists() else {}
    drafts = []
    for task in controller.get("tasks", []):
        v = task.get("verification", {})
        if task.get("status") != "verified" or not all([
            v.get("product_url"), v.get("product_name"), v.get("seller"),
            v.get("variant"), v.get("price_try") is not None,
            v.get("availability") == "in_stock", v.get("checked_at_utc")
        ]):
            continue
        price = f'{float(v["price_try"]):,.2f}'.replace(",", "X").replace(".", ",").replace("X", ".")
        caption = (
            f'🔎 Günün ürün keşfi: {v["product_name"]}\n'
            f'Veriant: {v["variant"]}\n'
            f'Kontrol edilen fiyat: {price} TL\n'
            f'Satıcı: {v["seller"]}\n\n'
            f'Ürün bağlantısı: {v["product_url"]}\n'
            '#ürünkeşfi #alışveriş #fiyataraştırması'
        )
        drafts.append({
            "id": task["id"], "title": v["product_name"],
            "caption": caption, "product_url": v["product_url"],
            "image_status": "needs_product_image",
            "approval_status": "pending_human_approval",
            "note": "Görsel eklenmeden ve kullanıcı onayı alınmadan yayınlanmaz."
        })
    payload = {
        "status": "ok",
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "draft_count": len(drafts),
        "drafts": drafts,
        "limitations": "Sadece Controller tarafından doğrulanmış ve stokta görünen ürünler taslağa alınır. Görsel üretimi ve yayınlama bu aşamada etkin değildir."
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"drafts":len(drafts)}, ensure_ascii=False))

if __name__ == "__main__":
    main()
