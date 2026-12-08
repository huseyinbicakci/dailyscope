"""Controller: prepare a structured, human-verifiable product check queue.

No prices or stock are inferred. A candidate becomes verified only after a human
records the product page, seller, variant, price and availability.
"""
from datetime import datetime, timezone
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SEARCH = DATA / "search_results.json"
OUT = DATA / "controller_results.json"

def main():
    search = json.loads(SEARCH.read_text(encoding="utf-8")) if SEARCH.exists() else {}
    tasks = []
    for i, item in enumerate(search.get("candidates", []), 1):
        tasks.append({
            "id": f"DS-{i:03d}",
            "query": item.get("query", ""),
            "category": (item.get("categories") or [""])[0],
            "discovery_source": item.get("discovery_source", ""),
            "discovery_url": item.get("discovery_url", ""),
            "retailer_searches": item.get("retailer_searches", []),
            "verification": {
                "product_url": "",
                "product_name": "",
                "variant": "",
                "seller": "",
                "price_try": None,
                "availability": "not_checked",
                "checked_at_utc": "",
                "evidence_note": ""
            },
            "status": "waiting_for_human_check",
            "rule": "Fiyat ve stok ancak ürün detay sayfası, satıcı ve varyant birlikte teyit edilirse doğrulanır."
        })
    payload = {
        "status": "ok" if search.get("status") == "ok" else "waiting_for_search",
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "task_count": len(tasks),
        "verified_count": 0,
        "tasks": tasks,
        "limitations": "Bu aşama doğrulama görevleri hazırlar; mağazalardan otomatik fiyat/stok çekmez. Doğrulanmamış değerler boş bırakılır."
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status":payload["status"],"tasks":len(tasks)}, ensure_ascii=False))

if __name__ == "__main__":
    main()
