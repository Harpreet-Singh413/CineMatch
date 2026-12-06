# CineMatch

React + FastAPI app: Gemini picks similar movies/series, TMDB (JustWatch data) shows where to stream them in India.

## 1. Get API keys
- Gemini (free tier available): https://aistudio.google.com/apikey
- TMDB (free): https://www.themoviedb.org/settings/api (use the v3 API key)

## 2. Run the backend
    cd backend
    python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
    pip install -r requirements.txt
    cp .env.example .env                               # then paste your keys
    uvicorn main:app --reload --port 8000

## 3. Run the frontend
    cd frontend
    npm install
    npm run dev                                        # opens http://localhost:5173

The Vite dev server proxies /api to FastAPI, so no extra config is needed.

## Notes
- Region is set to IN in App.jsx; change it to support other countries.
- Results are cached in memory in main.py; use Redis for production.
- Keep keys in backend/.env only. Never put them in React code.
- Change the model with GEMINI_MODEL in .env if gemini-3.5-flash isn't available to your key (e.g. gemini-2.5-flash).
