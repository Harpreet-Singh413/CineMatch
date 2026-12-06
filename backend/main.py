import asyncio
import json
import os
import re

import httpx
from google import genai
from google.genai import types
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

load_dotenv()

TMDB = "https://api.themoviedb.org/3"
IMG = "https://image.tmdb.org/t/p"
TMDB_TOKEN = os.getenv("TMDB_ACCESS_TOKEN")  # preferred: v4 Read Access Token
TMDB_KEY = os.getenv("TMDB_API_KEY")         # fallback: v3 API key
TMDB_HEADERS = {"Authorization": f"Bearer {TMDB_TOKEN}"} if TMDB_TOKEN else {}
TMDB_AUTH = {} if TMDB_TOKEN else {"api_key": TMDB_KEY}
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
gemini = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

SYSTEM = (
    "You are a film and TV recommendation engine. Given what the user liked or "
    "wants, return ONLY a JSON array of 8 items, no prose, no markdown fences. "
    'Each item: {"title": str, "year": int, "type": "movie" or "tv", '
    '"reason": str}. "reason" is one short sentence on why it matches. '
    "Never include the title the user mentioned. Only real titles."
)

app = FastAPI(title="CineMatch API (Gemini)")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_cache: dict[str, dict] = {}  # swap for Redis in production


class RecommendRequest(BaseModel):
    query: str = Field(min_length=2, max_length=300)
    region: str = Field(default="IN", min_length=2, max_length=2)


def parse_json_array(text: str) -> list[dict]:
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    data = json.loads(text)
    if not isinstance(data, list):
        raise ValueError("expected a list")
    return data


async def ask_gemini(query: str) -> list[dict]:
    response = await gemini.aio.models.generate_content(
        model=GEMINI_MODEL,
        contents=query,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM,
            response_mime_type="application/json",  # forces valid JSON output
            temperature=0.7,
        ),
    )
    return parse_json_array(response.text)


async def enrich(client: httpx.AsyncClient, pick: dict, region: str) -> dict:
    kind = "tv" if pick.get("type") == "tv" else "movie"
    year_param = "first_air_date_year" if kind == "tv" else "year"
    base = {
        "title": pick.get("title"),
        "year": pick.get("year"),
        "type": kind,
        "reason": pick.get("reason", ""),
        "poster": None,
        "rating": None,
        "overview": "",
        "stream": [],
        "rent": [],
        "buy": [],
        "link": None,
    }
    try:
        r = await client.get(
            f"{TMDB}/search/{kind}",
            params={**TMDB_AUTH, "query": pick["title"], year_param: pick.get("year")},
        )
        results = r.json().get("results") or []
        if not results:  # retry without the year in case the AI's year is off
            r = await client.get(
                f"{TMDB}/search/{kind}", params={**TMDB_AUTH, "query": pick["title"]}
            )
            results = r.json().get("results") or []
        if not results:
            return base
        m = results[0]

        w = await client.get(f"{TMDB}/{kind}/{m['id']}/watch/providers", params=TMDB_AUTH)
        region_data = w.json().get("results", {}).get(region.upper(), {})

        def names(key):
            return [
                {
                    "name": p["provider_name"],
                    "logo": f"{IMG}/w92{p['logo_path']}" if p.get("logo_path") else None,
                }
                for p in region_data.get(key, [])
            ]

        base.update(
            poster=f"{IMG}/w342{m['poster_path']}" if m.get("poster_path") else None,
            rating=round(m.get("vote_average", 0), 1) or None,
            overview=m.get("overview", ""),
            stream=names("flatrate"),
            rent=names("rent"),
            buy=names("buy"),
            link=region_data.get("link"),
        )
    except Exception:
        pass  # keep the AI pick even if TMDB fails for this one title
    return base


@app.post("/api/recommend")
async def recommend(req: RecommendRequest):
    if not (TMDB_TOKEN or TMDB_KEY):
        raise HTTPException(500, "Set TMDB_ACCESS_TOKEN or TMDB_API_KEY")
    key = f"{req.region}:{req.query.strip().lower()}"
    if key in _cache:
        return _cache[key]

    try:
        picks = await ask_gemini(req.query)
    except (json.JSONDecodeError, ValueError):
        raise HTTPException(502, "The AI returned an unreadable answer. Please try again.")
    except Exception:
        raise HTTPException(502, "Could not reach the Gemini service. Check your GEMINI_API_KEY.")

    async with httpx.AsyncClient(timeout=15 , headers=TMDB_HEADERS) as client:
        items = await asyncio.gather(*(enrich(client, p, req.region) for p in picks[:8]))

    out = {"query": req.query, "region": req.region.upper(), "results": items}
    _cache[key] = out
    return out


@app.get("/api/health")
def health():
    return {"ok": True}
