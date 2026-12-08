"""Reporting: export the current discovery and verification pipeline status."""
from datetime import datetime, timezone
from pathlib import Path
import csv, json

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

def load(name):
    path = DATA / name
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))

def main():
    radar, search, controller, content = (
        load("radar_results.json"), load("search_results.json"),
        load("controller_results.json"), load("content_drafts.json")
    )
    rows = [
        ["Metric","Value"],
        ["Report generated UTC",datetime.now(timezone.utc).isoformat()],
        ["Radar source count OK",radar.get("source_count_ok",0)],
        ["Radar discovery signals",len(radar.get("shopping_signals",[]))],
        ["Search candidates",search.get("candidate_count",0)],
        ["Controller checks needing manual verification",sum(1 for x in controller.get("tasks",[]) if x.get("status")!="verified")],
        ["Controller retailer fetch attempts",controller.get("fetch_count",0)],
        ["Retailers checked",controller.get("retailer_count_checked",0)],
        ["Checks blocked by robots policy",sum(1 for t in controller.get("tasks",[]) for c in t.get("automated_checks",[]) if str(c.get("fetch_status","")).startswith("robots_"))],
        ["Verified products",controller.get("verified_count",0)],
        ["Content drafts",content.get("draft_count",0)],
        ["Instagram publishing","DISABLED — human approval required"]
    ]
    with (DATA / "daily_scope_report.csv").open("w",encoding="utf-8-sig",newline="") as f:
        csv.writer(f).writerows(rows)
    print(json.dumps({"report_rows":len(rows)-1},ensure_ascii=False))

if __name__ == "__main__":
    main()
