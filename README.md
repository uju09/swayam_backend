# AI Crisis Intelligence Pipeline - Backend Server

An advanced, modular backend system designed to ingest, classify, and extract actionable intelligence from raw social media streams (Reddit and X/Twitter) during crises. The pipeline leverages Large Language Models (LLMs) via the HuggingFace Serverless Inference API, semantic search using Supabase's `pgvector`, and an integrated RAG-powered chatbot to assist disaster response teams.

## 🏗 System Architecture & Tech Stack

The server is built with **FastAPI** for high-performance async request handling, following a clean, modular architecture.

### Core Technologies
*   **Web Framework:** FastAPI + Uvicorn (async HTTP handling)
*   **AI Inference (LLM):** HuggingFace Serverless Inference API (`meta-llama/Llama-3.1-8B-Instruct`)
*   **Embeddings:** Local `sentence-transformers/all-MiniLM-L6-v2` (fast, lightweight 384-dimensional vectors)
*   **Database:** Supabase (PostgreSQL with `pgvector` extension for semantic search)
*   **Data Ingestion:** PRAW (Reddit API), Tweepy (X API v2)
*   **Geo-Resolution:** OpenStreetMap Nominatim API (via `httpx`)

## 📂 Directory Structure (Deep Dive)

```text
server/
├── app/
│   ├── main.py              # Application entry point, lifespan events, CORS layout.
│   ├── config.py            # Pydantic Settings class. Validates and loads all .env variables.
│   ├── api/
│   │   └── routes.py        # Controller layer defining FastAPI endpoints (/process, /search, /chat, /ingest).
│   ├── ingestion/
│   │   ├── ingestion_service.py # Orchestrates fetching from sources and routing to the pipeline.
│   │   ├── keywords.py      # Boolean keyword filters to pre-screen raw streams before NLP processing.
│   │   ├── reddit_client.py # PRAW wrapper for fetching new posts from r/disasters, r/news, etc.
│   │   └── twitter_client.py# Tweepy wrapper for fetching recent tweets matching keywords.
│   ├── pipeline/
│   │   ├── pipeline.py      # The core orchestrator orchestrating data flow between NLP modules.
│   │   ├── classifier.py    # Calls HuggingFace to classify if text is disaster-relevant (YES/NO).
│   │   ├── extractor.py     # Prompts LLM to extract JSON (need, location, urgency, people_count).
│   │   └── scorer.py        # Computes a composite confidence score (0.0 - 1.0) based on extraction quality and precision.
│   ├── services/
│   │   ├── chatbot_service.py# RAG implementation: Embeds query -> Fetches from Supabase -> Prompts LLM.
│   │   ├── embedding_service.py # Generates 384-d vectors using SentenceTransformers.
│   │   └── geo_resolver.py  # Converts extracted location strings into (lat, lon) using OSM.
│   ├── db/
│   │   ├── vector_store.py  # Supabase client wrapper for inserting events and calling `match_crisis_events`.
│   │   └── supabase_client.py # Database connection singleton.
│   └── utils/
│       ├── hf_client.py     # Resilient HTTP client for HuggingFace (handles rate limits, retries).
│       └── preprocess.py    # Cleans text (removes URLs, special chars) before feeding to LLMs.
├── tests/                   # Pytest suite with mocked external dependencies.
├── requirements.txt         # Python dependencies.
└── .env.example             # Environment variable template.
```

## ⚙️ The NLP Pipeline Flow

When raw text enters the system (via `/process` or `/ingest`), it passes through the `CrisisPipeline` (`app/pipeline/pipeline.py`):

1.  **Preprocessing:** Normalizes text, stripping noisy links and characters.
2.  **Classification (`DisasterClassifier`):** Uses Llama-3 to make a hard YES/NO decision on context relevance.
3.  **Extraction (`CrisisExtractor`):** If relevant, asks the LLM to output a structured JSON containing:
    *   `need`: Specific requirements (e.g., "water", "rescue").
    *   `location`: Textual location (e.g., "Hatay, Turkey").
    *   `urgency`: "low", "medium", or "high".
    *   `is_aid_request`: Boolean flag.
    *   `people_count`: Integer estimation if provided.
4.  **Geo-Resolution (`GeoResolver`):** Hits OSM Nominatim to convert the textual location into `lat`/`lon` and assigns a `location_precision` (high, medium, low).
5.  **Scoring (`ConfidenceScorer`):** Calculates a unified `confidence` score (0.0 to 1.0) based on the classifier's confidence, the extractor's quality score, and the geographic precision.
6.  **Embedding (`EmbeddingService`):** A composite string of the extracted context is embedded into a 384-dimensional vector.
7.  **Alert Storage (`VectorStore`):** **Alert Filtering** is applied. An event is only saved to Supabase if:
    *   `is_relevant` == True
    *   `is_aid_request` == True
    *   `urgency` == "high"
    *   `confidence` > `0.75` (configurable via `STORE_MIN_CONFIDENCE`).

## 🚀 Setup & Installation

### 1. Environment Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

**Essential `.env` configurations (`app/config.py`):**
*   **Supabase:** `SUPABASE_URL`, `SUPABASE_KEY` (Requires service-role key for db writes).
*   **AI:** `HF_API_KEY` (Required for HuggingFace Inference).
*   **Ingestion:** `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `TWITTER_BEARER_TOKEN`.

### 2. Database Initialization (Supabase)

Execute the following SQL in your Supabase project to enable vector search and create the schema:

<details>
<summary>Click to view SQL schema</summary>

```sql
create extension if not exists vector;

create table crisis_events (
    id bigserial primary key,
    text text not null,
    location text default 'unknown',
    need text default 'unknown',
    urgency text default 'low',
    type text default 'info',
    confidence float default 0.0,
    people_count int default null,
    is_aid_request boolean default false,
    additional_context text default null,
    lat float default null,
    lon float default null,
    embedding vector(384),
    created_at timestamptz default now()
);

create or replace function match_crisis_events(
    query_embedding vector(384),
    match_count int default 5
) returns table (
    id bigint, text text, location text, need text, urgency text, 
    type text, confidence float, similarity float
) language sql stable as $$
    select 
        id, text, location, need, urgency, type, confidence,
        1 - (embedding <=> query_embedding) as similarity
    from crisis_events
    order by embedding <=> query_embedding
    limit match_count;
$$;
```
</details>

### 3. Running the Server

```bash
fastapi dev app/main.py
```
> Server runs on `http://127.0.0.1:8000`. Swagger documentation available at `/docs`.

## 🌐 API Reference

### 1. `POST /process`
Runs a single piece of text through the entire pipeline. Useful for manual entries or webhooks.
*   **Body:** `{"text": "Need urgent rescue at 123 Main St, fast rising water!"}`
*   **Response:** Detailed JSON with `classification`, `extraction`, `geo`, `scoring`, and whether it bypassed the filter to be `stored`.

### 2. `GET /search`
Semantic vector search across the database.
*   **Query Params:** `?query=water rescue&top_k=5`
*   **Action:** Embeds the query and runs the `match_crisis_events` RPC on Supabase.

### 3. `POST /chat`
RAG (Retrieval-Augmented Generation) Chatbot interface.
*   **Body:** `{"query": "Where are the most urgent floods right now?"}`
*   **Action:** Fetches the top 5 relevant crisis events from the DB, injects them into a system prompt, and asks the HuggingFace LLM to synthesize a helpful response.

### 4. `POST /ingest`
Triggers the batch ingestion jobs.
*   **Action:** Connects to Reddit and X, fetches raw posts, filters out non-relevant ones using fast keyword matching (`app/ingestion/keywords.py`), and sends survivors through the NLP pipeline.
*   **Note:** This endpoint is synchronous and may take 10-30 seconds depending on API limits and volume.

## 🧪 Testing

The system includes a robust test suite that mocks external dependencies (HuggingFace, Supabase, APIs) to ensure pipeline logic remains pristine.
```bash
pytest tests/ -v
```
