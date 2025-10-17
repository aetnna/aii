# Loan Filter Agent — Free (Render + Mistral-7B-Instruct optional)

## Summary
This project runs on Render's free tier and provides a conversational loan filter assistant.
- Frontend: React (Vite) chat UI
- Backend: FastAPI
- DB: Render PostgreSQL (optional)
- LLM: **Mistral-7B-Instruct** via Hugging Face Inference *if* you provide HF_API_TOKEN; otherwise a local rule-based fallback is used (no API keys required).

## How this stays free
- Render provides free web services and a free starter PostgreSQL instance.
- You do **not** need to provide any paid API key to run the app; the backend will still work using rule-based parsing and return filtered results.
- If you do have a free Hugging Face account and set `HF_API_TOKEN` in Render, the backend will use `mistralai/Mistral-7B-Instruct-v0.2` for more fluent replies (optional).

## Quick local test (Docker optional)
This repository is Render-centric, but you can also test locally.

1. Install dependencies:
   ```bash
   python -m venv .venv
   source .venv/bin/activate
   pip install -r backend/requirements.txt
   ```
2. Run backend:
   ```bash
   cd backend
   uvicorn main:app --reload --port 8000
   ```
3. Run frontend:
   ```bash
   cd frontend
   npm install
   npm run dev -- --host
   ```
4. Open http://localhost:3000

## Deploy to Render (free)
1. Create a free Render account.
2. Create a **Web Service** for the backend (Docker is optional — you can deploy from the repo). Set env var `HF_API_TOKEN` only if you want Hugging Face inference.
3. Create a **Static Site** for the frontend (build command `npm run build`, publish `dist/`).
4. (Optional) Create a managed PostgreSQL instance on Render for persistence.
5. Point frontend to backend (set the API base URL accordingly).

## Notes
- If you do not set `HF_API_TOKEN`, the backend will use a reliable rule-based parser and still perform filtering/EMI calculations.
- Using Hugging Face inference may require an account but has a free tier; you decide whether to enable it.
