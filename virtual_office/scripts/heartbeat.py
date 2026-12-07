from datetime import datetime, timezone
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
agents = json.loads((root / "data" / "agents.json").read_text(encoding="utf-8"))
print(json.dumps({
    "service": "Daily Scope Virtual Office",
    "event": "scheduled_heartbeat",
    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    "registered_agents": [agent["id"] for agent in agents],
    "note": "Scheduler heartbeat only; research and content agents are not wired up yet."
}, ensure_ascii=False, indent=2))
