import json
import os
import time
import uuid
from collections import defaultdict
from typing import Any, Dict, List, Optional

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

try:
    from google import genai
    HAS_GENAI = True
except ImportError:
    HAS_GENAI = False

app = FastAPI(title="LeakRadar — Storefront Friction & Drop-Off Detector")

# In-memory event store (keeps setup zero-dependency for demos)
EVENTS: List[Dict[str, Any]] = []
SESSIONS: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

# Explicit top-level detection thresholds
RAGE_CLICK_THRESHOLD = 3
SCROLL_REVERSAL_THRESHOLD = 4
COUPON_FAIL_THRESHOLD = 2
HOVER_HESITATION_MS = 1200


class FrictionEvent(BaseModel):
    session_id: str
    event_type: str  # rage_click, scroll_reversal, shipping_hover, coupon_fail, tab_switch, add_to_cart, exit_intent
    target: str
    device: str = "desktop"
    metadata: Optional[Dict[str, Any]] = None
    timestamp: Optional[float] = None


def compute_clusters() -> Dict[str, Any]:
    """Group raw session micro-interactions into actionable friction clusters."""
    total_sessions = max(len(SESSIONS), 1)
    counts = defaultdict(int)
    affected_sessions = defaultdict(set)
    device_breakdown = defaultdict(lambda: defaultdict(int))

    for ev in EVENTS:
        et = ev["event_type"]
        sid = ev["session_id"]
        dev = ev.get("device", "desktop")
        counts[et] += 1
        affected_sessions[et].add(sid)
        device_breakdown[et][dev] += 1

    clusters = []

    if counts["rage_click"] > 0:
        pct = round((len(affected_sessions["rage_click"]) / total_sessions) * 100)
        clusters.append({
            "id": "size_chart_rage",
            "title": "Unresponsive UI Rage Clicks",
            "severity": "high" if counts["rage_click"] >= RAGE_CLICK_THRESHOLD else "medium",
            "signal": "rage_click",
            "events": counts["rage_click"],
            "sessions_affected": len(affected_sessions["rage_click"]),
            "share_pct": pct,
            "mobile_share": device_breakdown["rage_click"].get("mobile", 0),
            "desktop_share": device_breakdown["rage_click"].get("desktop", 0),
            "evidence": f"{counts['rage_click']} rapid clicks on non-interactive size/spec elements across {len(affected_sessions['rage_click'])} session(s)."
        })

    if counts["shipping_hover"] > 0 or counts["tab_switch"] > 0:
        shipping_sessions = affected_sessions["shipping_hover"] | affected_sessions["tab_switch"]
        pct = round((len(shipping_sessions) / total_sessions) * 100)
        total_ev = counts["shipping_hover"] + counts["tab_switch"]
        clusters.append({
            "id": "shipping_hesitation",
            "title": "Shipping Fee Hesitation & Tab-Exit",
            "severity": "high" if counts["tab_switch"] >= 1 else "medium",
            "signal": "shipping_hover",
            "events": total_ev,
            "sessions_affected": len(shipping_sessions),
            "share_pct": pct,
            "mobile_share": device_breakdown["shipping_hover"].get("mobile", 0) + device_breakdown["tab_switch"].get("mobile", 0),
            "desktop_share": device_breakdown["shipping_hover"].get("desktop", 0) + device_breakdown["tab_switch"].get("desktop", 0),
            "evidence": f"{counts['shipping_hover']} prolonged hover(s) on shipping info followed by {counts['tab_switch']} tab-switch/exit signal(s)."
        })

    if counts["coupon_fail"] > 0:
        pct = round((len(affected_sessions["coupon_fail"]) / total_sessions) * 100)
        clusters.append({
            "id": "coupon_friction",
            "title": "Promo Code Rejection Loop",
            "severity": "high" if counts["coupon_fail"] >= COUPON_FAIL_THRESHOLD else "medium",
            "signal": "coupon_fail",
            "events": counts["coupon_fail"],
            "sessions_affected": len(affected_sessions["coupon_fail"]),
            "share_pct": pct,
            "mobile_share": device_breakdown["coupon_fail"].get("mobile", 0),
            "desktop_share": device_breakdown["coupon_fail"].get("desktop", 0),
            "evidence": f"{counts['coupon_fail']} failed coupon attempt(s) causing high checkout abandonment risk."
        })

    if counts["scroll_reversal"] > 0:
        pct = round((len(affected_sessions["scroll_reversal"]) / total_sessions) * 100)
        clusters.append({
            "id": "scroll_thrash",
            "title": "Rapid Scroll-Reversals (Info Hunt)",
            "severity": "medium",
            "signal": "scroll_reversal",
            "events": counts["scroll_reversal"],
            "sessions_affected": len(affected_sessions["scroll_reversal"]),
            "share_pct": pct,
            "mobile_share": device_breakdown["scroll_reversal"].get("mobile", 0),
            "desktop_share": device_breakdown["scroll_reversal"].get("desktop", 0),
            "evidence": f"{counts['scroll_reversal']} rapid up/down scroll reversal(s) indicating missing above-the-fold trust or sizing info."
        })

    # Compute overall Leak Score (0-100, higher = more conversion friction)
    raw_score = (
        counts["rage_click"] * 12
        + counts["shipping_hover"] * 8
        + counts["tab_switch"] * 15
        + counts["coupon_fail"] * 18
        + counts["scroll_reversal"] * 6
    )
    leak_score = min(100, raw_score)

    return {
        "total_events": len(EVENTS),
        "total_sessions": len(SESSIONS),
        "leak_score": leak_score,
        "clusters": sorted(clusters, key=lambda c: c["events"], reverse=True),
        "recent_events": list(reversed(EVENTS[-15:])),
    }


def generate_fallback_fixes(clusters: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    """Deterministic plain-English CRO fixes when GEMINI_API_KEY is unset."""
    if not clusters:
        return [{
            "cluster": "Healthy Storefront",
            "diagnosis": "No friction clusters detected yet. Interact with the mock product page (rage-click the size chart, hover over shipping, try a bad coupon, or scroll rapidly) to trigger live signals.",
            "fix": "Keep monitoring mobile PDP drop-offs after checkout updates.",
            "estimated_lift": "Baseline"
        }]

    fix_map = {
        "size_chart_rage": {
            "cluster": "Unresponsive UI Rage Clicks",
            "diagnosis": "{pct}% of sessions repeatedly clicked the static size chart image expecting an interactive modal or fit calculator.",
            "fix": "Convert the static size chart into an interactive slide-over drawer with a quick height/weight fit finder and clear tap cursor styling.",
            "estimated_lift": "+4% to +7% Add-to-Cart"
        },
        "shipping_hesitation": {
            "cluster": "Shipping Fee Hesitation & Tab-Exit",
            "diagnosis": "{pct}% of shoppers hovered over shipping costs and switched tabs—classic surprise-fee comparison behavior.",
            "fix": "Surface the free-shipping threshold progress bar above the fold near the price and add an estimated delivery date badge next to Add to Cart.",
            "estimated_lift": "+5% to +9% Checkout Completion"
        },
        "coupon_friction": {
            "cluster": "Promo Code Rejection Loop",
            "diagnosis": "{pct}% of sessions hit repeated coupon validation errors, pushing shoppers to leave the page to search Google for codes.",
            "fix": "Auto-apply eligible welcome promos, hide the empty promo box behind a subtle 'Have a code?' link, and offer a 1-click inline fallback code on error.",
            "estimated_lift": "+6% to +11% Conversion"
        },
        "scroll_thrash": {
            "cluster": "Rapid Scroll-Reversals (Info Hunt)",
            "diagnosis": "{pct}% of visitors scrolled rapidly up and down hunting for key product details (returns, fabric care, or delivery timelines).",
            "fix": "Pin a compact sticky Add-to-Cart bar with 3 icon pills above the fold: Free Returns, 2-Day Dispatch, and Verified Fit.",
            "estimated_lift": "+2% to +4% Engagement"
        },
    }

    fixes = []
    for c in clusters:
        template = fix_map.get(c["id"])
        if template:
            fixes.append({
                "cluster": template["cluster"],
                "diagnosis": template["diagnosis"].format(pct=max(c["share_pct"], 1)),
                "fix": template["fix"],
                "estimated_lift": template["estimated_lift"],
            })
    return fixes


@app.get("/")
def serve_index():
    return FileResponse("index.html")

@app.get("/images.jpg")
def serve_hoodie():
    return FileResponse("images.jpg")


@app.post("/api/track")
def track_event(event: FrictionEvent):
    payload = event.model_dump()
    payload["id"] = str(uuid.uuid4())[:8]
    payload["timestamp"] = payload["timestamp"] or time.time()
    EVENTS.append(payload)
    SESSIONS[payload["session_id"]].append(payload)
    return {"status": "recorded", "event_id": payload["id"], "total_events": len(EVENTS)}


@app.get("/api/dashboard")
def get_dashboard():
    return compute_clusters()


@app.post("/api/analyze")
def analyze_friction():
    data = compute_clusters()
    clusters = data["clusters"]
    api_key = os.getenv("GEMINI_API_KEY")

    if HAS_GENAI and api_key and clusters:
        try:
            client = genai.Client(api_key=api_key)
            summary = "\n".join([f"- {c['title']}: {c['evidence']} ({c['share_pct']}% of sessions)" for c in clusters])
            prompt = f"""You are a senior Shopify CRO analyst at Helium.
Given these live storefront friction clusters:
{summary}

Return 3 concise, plain-English CRO recommendations as a JSON array of objects with exact keys: "cluster", "diagnosis", "fix", "estimated_lift".
Do not wrap in markdown fences."""
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
            )
            text = resp.text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            fixes = json.loads(text)
            return {"source": "gemini-2.5-flash", "fixes": fixes, "leak_score": data["leak_score"]}
        except Exception:
            pass

    return {
        "source": "rule-based-fallback",
        "fixes": generate_fallback_fixes(clusters),
        "leak_score": data["leak_score"],
    }


@app.post("/api/simulate")
def seed_simulation():
    """Populate realistic multi-session friction data for instant founder demos."""
    EVENTS.clear()
    SESSIONS.clear()
    now = time.time()
    demo_batch = [
        ("sess_mob_01", "rage_click", "static-size-chart-img", "mobile", {"clicks": 4}),
        ("sess_mob_01", "shipping_hover", "shipping-accordion-fee", "mobile", {"duration_ms": 2100}),
        ("sess_mob_01", "tab_switch", "document_hidden", "mobile", {"after_target": "shipping-accordion"}),
        ("sess_mob_02", "coupon_fail", "promo-input-SAVE20", "mobile", {"code": "SAVE20"}),
        ("sess_mob_02", "coupon_fail", "promo-input-WELCOME15", "mobile", {"code": "WELCOME15"}),
        ("sess_dsk_03", "scroll_reversal", "pdp-main-scroll", "desktop", {"reversals": 5}),
        ("sess_dsk_03", "shipping_hover", "shipping-accordion-fee", "desktop", {"duration_ms": 1850}),
        ("sess_dsk_04", "rage_click", "static-size-chart-img", "desktop", {"clicks": 5}),
        ("sess_mob_05", "coupon_fail", "promo-input-FREESHIP", "mobile", {"code": "FREESHIP"}),
    ]
    for i, (sid, et, target, dev, meta) in enumerate(demo_batch):
        ev = {
            "id": f"sim_{i+1}",
            "session_id": sid,
            "event_type": et,
            "target": target,
            "device": dev,
            "metadata": meta,
            "timestamp": now - (len(demo_batch) - i) * 7,
        }
        EVENTS.append(ev)
        SESSIONS[sid].append(ev)
    return {"status": "seeded", "clusters": compute_clusters()}


@app.post("/api/reset")
def reset_data():
    EVENTS.clear()
    SESSIONS.clear()
    return {"status": "cleared"}
