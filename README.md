# LeakRadar — Live Storefront Friction & Drop-Off Detector

Lightweight behavioral tracking + real-time CRO diagnosis dashboard built for D2C Shopify stores using **FastAPI**, **Tailwind CSS**, and **Alpine.js**.

## Run Locally
```bash
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```
Open `http://localhost:8000`.

## Optional LLM Mode
```bash
set GEMINI_API_KEY=your_key_here
uvicorn main:app --reload --port 8000
```
Without `GEMINI_API_KEY`, LeakRadar automatically uses its deterministic CRO diagnosis fallback.
