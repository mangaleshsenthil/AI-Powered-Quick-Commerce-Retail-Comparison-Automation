# AI-Powered Quick Commerce Retail Comparison Automation

![Python](https://img.shields.io/badge/python-3670A0?style=for-the-badge&logo=python&logoColor=ffdd54)
![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)
![Next JS](https://img.shields.io/badge/Next-black?style=for-the-badge&logo=next.js&logoColor=white)
![TailwindCSS](https://img.shields.io/badge/tailwindcss-%2338B2AC.svg?style=for-the-badge&logo=tailwind-css&logoColor=white)
![SQLite](https://img.shields.io/badge/sqlite-%2307405e.svg?style=for-the-badge&logo=sqlite&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-FFFFFF?style=for-the-badge&logo=Ollama&logoColor=black)
![Crawl4AI](https://img.shields.io/badge/Crawl4AI-FF4B4B?style=for-the-badge)
![Qwen2.5](https://img.shields.io/badge/Qwen2.5--7B-4A154B?style=for-the-badge)

A full-stack, local AI-powered platform for comparing grocery and retail products across quick-commerce providers (Blinkit, BigBasket, DMart, and Zepto). The application leverages Crawl4AI for advanced web scraping and local LLM inference via **Ollama** (using Qwen2.5-7B-Instruct) to orchestrate an intelligent procurement workflow, ensuring high data quality and actionable insights.

## Core Features & Technical Highlights

- **Strict AI Product Validation:** Employs a local Qwen model to validate search queries and filter out irrelevant items before scraping (e.g., preventing salt from appearing when searching for sugar).
- **Pincode & Delivery Time Integration:** Uses dynamic JavaScript injection during the Crawl4AI extraction phase to automatically enter user-provided pincodes, enabling location-specific delivery time scraping.
- **Smart Data Preprocessing Pipeline:** Refines raw crawl results by filtering out pricing artifacts (e.g., 1 INR dummy prices) and excluding items missing critical cost information.
- **AI-Driven Recommendation Engine:** Processes structured product snapshots to generate contextual recommendations such as *Soon Arrival* (optimizing for fastest delivery), *Best Value*, *Best Overall*, and *Highest Rated*.
- **Interactive Full-Stack Dashboard:** A Next.js 15 UI featuring a dynamic comparison table with single-retailer filtering, expandable product rows, dark/light mode, and deep-link external navigation.
- **Event-Driven Contextual Chat:** An integrated AI assistant panel allowing users to ask follow-up questions over the extracted dataset. Users can "tag" (`@ mention`) specific products from the recommendation grid to receive targeted AI analysis.

## Project Structure

```text
backend/
  api/              FastAPI routers
  core/             Settings and logging
  database/         SQLAlchemy engine and models
  llm/              Ollama client for Qwen2.5-7B-Instruct
  prompts/          Prompt templates for validation and comparison
  schemas/          Pydantic request/response models
  services/         Verification, crawler orchestration, comparison, and chat
frontend/
  app/              Next.js 15 App Router dashboard
  components/       Shadcn-style UI primitives and providers
  lib/              API client and React Query configurations
src/
  retailers/        Crawl4AI retailer adapter scripts
  storage/          SQLite raw crawl store definitions
  models/           ProductResult schemas
data/
  results.sqlite3   Primary SQLite database for snapshots and chat history
```

## Requirements

- Python 3.10+ (Preferred: 3.10-3.12 for lxml/Crawl4AI compatibility)
- Node.js 20+
- **Ollama** installed locally
- Local model: `qwen2.5:7b-instruct`

## Setup & Installation

### 1. Local AI Setup (Ollama)
*Note: This project strictly uses **Ollama** for model serving and inference, not `llama.cpp`.*

```powershell
# Optional: Set custom model directory
$env:OLLAMA_MODELS="D:\ollama"

# Pull the instruction-tuned model
ollama pull qwen2.5:7b-instruct

# Start the Ollama server
ollama serve
```

### 2. Backend Setup (FastAPI)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

Useful `.env` configuration for the backend:
```env
DATABASE_URL=sqlite:///./data/results.sqlite3
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:7b-instruct
ALLOWED_ORIGINS=["http://localhost:3000"]
```

### 3. Frontend Setup (Next.js)

```powershell
cd frontend
npm install
npm run dev
```

The frontend expects the API at `http://localhost:8000`. You can override this in `frontend/.env`:
```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

## API Endpoints & Workflow

- `GET /health`
- `POST /api/verify`: Runs strict validation on the user's query.
- `POST /api/search`: Orchestrates the Crawl4AI scrapers, extracts structured data, and generates recommendations.
- `POST /api/chat`: Handles follow-up conversational queries using the current search context.

**Example Search Payload:**
```json
{
  "query": "Sugar",
  "quantity": "1 kg",
  "pincode": "641001"
}
```

### Typical Execution Flow
1. **User Request:** Query with optional quantity and pincode via the dashboard.
2. **AI Validation:** Verifies the product intent and checks if quantity parameters are required (e.g., for staples).
3. **Automated Crawling:** Crawl4AI targets configured retailers, injecting JS for location-based context.
4. **Data structuring & Refinement:** Raw HTML/JSON is parsed, bad pricing (1 INR) is filtered, and attributes are standardized.
5. **Comparison & AI Analysis:** Delivery times are parsed, and best-in-class items are flagged for the UI.
6. **Contextual Chat:** User interacts with the dataset, directly referencing items for further AI breakdowns.

## Database Schema

The main structured data is stored in `products`:

```sql
CREATE TABLE products (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  retailer TEXT NOT NULL,
  raw_title TEXT,
  brand TEXT,
  product TEXT,
  quantity TEXT,
  availability TEXT,
  price TEXT,
  delivery_time TEXT,
  review TEXT,
  rating REAL,
  url TEXT,
  timestamp TEXT NOT NULL,
  raw_json TEXT NOT NULL
);
```

Legacy raw crawl results are also retained sequentially to preserve extraction history without deleting previous runs.

## Running the Complete Suite
Convenience scripts are provided to start the infrastructure:
```powershell
.\scripts\start_backend.ps1
.\scripts\start_frontend.ps1
.\scripts\start_all.ps1
```
