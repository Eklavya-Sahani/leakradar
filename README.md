# LeakRadar — Live Storefront Friction & Drop-Off Detector

> A lightweight behavioral tracking sensor and real-time CRO diagnosis dashboard for Shopify D2C stores. Built with FastAPI, Tailwind CSS, Alpine.js, and Gemini AI.

Live Demo: `https://your-render-url.onrender.com` (Note: Render's free tier spins down after inactivity—please allow ~30 seconds for cold start.)

---

## What is this project?

LeakRadar is a single-page storefront analytics prototype that combines:
1. A mock Shopify product page embedded with a lightweight JavaScript micro-interaction sensor.
2. A real-time analytics dashboard that groups raw behavioral signals into actionable friction clusters and assigns a **0–100 Leak Severity Score.
3. An AI diagnosis layer (powered by `gemini-2.5-flash` with a built-in deterministic fallback) that translates session friction into plain-English Conversion Rate Optimization (CRO) fixes.

---

## What problem does it solve?

Standard eCommerce analytics tools tell merchants **what** happened (pageviews, bounce rate, cart abandonment), but rarely explain why a shopper left without buying.

Raw event tables don't help a D2C founder decide what to fix on their product page. LeakRadar closes that gap by diagnosing the specific moments of frustration and hesitation—turning behavioral drop-off signals directly into concrete UI and merchandising recommendations.

---

## How it works

1. Captures micro-interactions (`POST /api/track`)
   The client-side sensor tracks four high-intent friction signals on the product page:
   * Rage Clicks: Clicking rapidly (3+ times within 1.5s) on non-interactive elements like the static size chart.
   * Shipping Hesitation & Tab-Exit: Prolonged hovering (1.2s+) over shipping fees followed by switching browser tabs (`visibilitychange`).
   * Coupon Failure Loops: Repeated invalid promo code attempts (any code other than `HELIUM10`).
   * Rapid Scroll-Reversals: Scrolling up and down quickly (4+ direction changes) hunting for missing product details.

2. Clusters signals & scores severity (`GET /api/dashboard`)
   The FastAPI backend groups raw events by session and device type (mobile vs. desktop) into Friction Clusters and computes a 0–100 Leak Severity Score.

3. Generates plain-English CRO fixes (`POST /api/analyze`)
   Clicking Generate AI CRO Fixes sends the detected clusters to Gemini (`gemini-2.5-flash`) when `GEMINI_API_KEY` is configured—or automatically uses a built-in rule-based fallback—to return concise diagnoses, concrete UI fixes, and estimated conversion lift ranges.

4. One-click demo mode (`POST /api/simulate`)
   Clicking Seed Demo Traffic populates 5 realistic mobile and desktop sessions across all four friction types so reviewers can test the full diagnosis workflow instantly.

---

## Run Locally

```bash
python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt
uvicorn main:app --reload --port 8000
