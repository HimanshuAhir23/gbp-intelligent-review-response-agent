# GBP Intelligent Review Auto-Response Agent

An AI-powered, multi-brand customer review response management platform built with **Django REST Framework**, **React + TypeScript + Tailwind CSS**, **MySQL 8.x**, **Celery + Redis**, and **Sentence Transformers** for genuine semantic uniqueness verification.

---

## Business Problem

Multi-location brands receive hundreds of customer reviews across Google Business Profile (GBP) locations. Conventional AI generators produce near-identical generic replies (e.g., *"Thank you for your feedback! We appreciate your visit."*), harming brand authenticity and customer trust.

This platform solves that by combining:
1. **Context & Sentiment Analysis** (combining star rating + review text—so a 4-star review complaining about slow service is classified as `Mixed` and addressed directly).
2. **Brand-Aware AI Response Generation** (configurable tone, guidelines, vocabulary, prohibited phrases, and multilingual support in English, Hindi, Tamil, and more).
3. **Semantic Uniqueness Engine** (dense Sentence Transformer embeddings + NumPy cosine similarity against store-level and brand-level response history, with automatic regeneration and flagging).
4. **Explicit Rule-Based Guardrail Engine** (detects refund requests, legal threats, medical/financial complaints, PII, abusive language, and unauthorized commitments).
5. **Human Approval Workflow & Audit Trail** (pending queue, inline editing with automatic similarity recalculation, regeneration, approve/reject with audit logs).
6. **Truthful GBP Publishing Adapter** (publishes only when official Google OAuth credentials and permissions are configured; never simulates or fabricates publishing success).

---

## Architecture & Folder Structure

```text
GBP Intelligent Review Response Agent/
├── .env.example
├── README.md
├── sample_reviews.xlsx
├── backend/
│   ├── manage.py
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── config/
│   │   ├── settings.py          # MySQL 8.x, DRF, JWT, Celery, AI & Uniqueness config
│   │   ├── celery.py
│   │   └── urls.py              # REST API + Swagger/OpenAPI (/api/docs/)
│   ├── apps/
│   │   ├── brands/              # Brand tone, guidelines, prohibited phrases
│   │   ├── businesses/          # Store locations linked to Brands & GBP Location IDs
│   │   ├── imports/             # Excel (.xlsx/.xls) ingestion & ImportBatch tracking
│   │   ├── reviews/             # Review storage & context metadata
│   │   ├── responses/           # GeneratedResponse, ResponseHistory, GuardrailFlag, BulkGenerationJob
│   │   ├── approvals/           # ApprovalLog & transactional approve/reject service
│   │   ├── publishing/          # PublishingAttempt & GBP adapter tracking
│   │   └── exports/             # Standardized Excel (.xlsx) report export
│   ├── services/
│   │   ├── ai/                  # LLMProvider abstraction (Gemini, OpenAI, Mock)
│   │   ├── sentiment/           # ReviewContextAnalyzer (text + rating + language)
│   │   ├── uniqueness/          # EmbeddingService + UniquenessEngine (cosine similarity)
│   │   ├── guardrails/          # Explicit safety & compliance rule engine
│   │   ├── publishing/          # GoogleBusinessProfilePublisher
│   │   └── response_generation/ # Orchestration + per-brand concurrency lock
│   ├── common/                  # Pagination, exception handling, input sanitization
│   └── tests/                   # Automated pytest suite
└── frontend/
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── components/          # StatusBadges, ToastProvider
        ├── layouts/             # AppLayout (responsive sidebar)
        ├── pages/               # Dashboard, Reviews, Generation, Approvals, History, Brands, Uniqueness, Exports
        ├── services/            # Axios API client
        └── types/               # TypeScript interfaces
```

---

## Technology Stack

- **Backend**: Python 3.13, Django 5.0, Django REST Framework, drf-spectacular (Swagger/OpenAPI), Pandas, OpenPyXL, Celery, Redis
- **Database**: MySQL 8.x (via PyMySQL; SQLite fallback supported via `DB_ENGINE=sqlite` for local/CI testing)
- **AI & Semantic Similarity**: Google Gemini (`google-genai`), OpenAI (`openai`), Mock Mode (`AI_PROVIDER=mock`), Sentence Transformers (`all-MiniLM-L6-v2`), NumPy
- **Frontend**: React 18, TypeScript, Vite, Tailwind CSS, React Router, Axios, Recharts, Lucide React

---

## Semantic Uniqueness Engine

- **Embedding Model**: `all-MiniLM-L6-v2` (384-dimensional normalized embeddings, configurable via `EMBEDDING_MODEL` or UI).
- **Similarity Metric**: Cosine similarity computed via NumPy against persisted `ResponseHistory.embedding_data` JSON vectors.
- **Uniqueness Score Formula**:
  $$\text{Uniqueness Score} = (1 - \text{Maximum Similarity}) \times 100$$
  *(This measures semantic distinctness against historical responses, not general writing quality.)*
- **Comparison Scopes**:
  - `brand` (default): compares against all stores belonging to the same parent `Brand`.
  - `store`: compares only against the specific `Business` location.
- **Regeneration & Concurrency**:
  - If `maximum_similarity > similarity_threshold` (default `0.80`), the engine regenerates up to `max_regeneration_attempts` (default `3`) with explicit avoidance of prior candidates.
  - Responses still exceeding the threshold are flagged (`uniqueness_flagged=True`, `requires_manual_review=True`).
  - Concurrent generation requests for the same brand are serialized via `Brand.objects.select_for_update()` inside `transaction.atomic()` + a per-brand mutex.
  - Manual edits via `PUT /api/responses/{id}/edit/` automatically re-run `UniquenessEngine` and `GuardrailEngine`.

---

## Guardrails & Approval Workflow

Explicit deterministic rules detect and flag:
- **Refund Requests** & **Unauthorized Commitments** (blocks/flags responses promising refunds, freebies, or guarantees without authorization)
- **Legal Complaints** (lawyer, lawsuit, court, litigation)
- **Medical Complaints** (food poisoning, illness, allergy, injury)
- **Financial Complaints** (fraud, overcharged, double charged)
- **Personal Information** (emails, phone numbers, card-like numbers)
- **Abusive Language** & **Angry Customers**
- **Internal Information** & **Prohibited Brand Phrases**

A rejected response cannot be approved directly or published; it must be edited or regenerated first.

---

## Google Business Profile Publishing & OAuth Setup Guide

Publishing is disabled by default (`GBP_PUBLISHING_ENABLED=False`). When OAuth credentials (`GBP_OAUTH_ACCESS_TOKEN` or `GBP_CLIENT_ID` / `GBP_CLIENT_SECRET` / `GBP_REFRESH_TOKEN`) are not configured:
- `POST /api/responses/{id}/publish/` returns HTTP `422` with `publishing_status: "Not Configured"`.
- The UI displays a clear notice and provides a **Copy** button for manual posting.
- Approval never implies publication.

### Current Implementation Status
- **API Version**: **Google Business Profile Reviews API `v1alpha`** (`PATCH https://businessprofilereviews.googleapis.com/v1alpha/locations/{locationId}/reviews/{reviewId}/reply?updateMask=comment`), followed by `GET .../reviews/{reviewId}` to inspect `reviewReplyState` moderation status. *(Note: `v1alpha` is subject to Google API changes.)*
- **Implemented**: Credential & permission checks (`GoogleBusinessProfilePublisher.is_configured()`), interactive OAuth2 authorize/callback/status/disconnect endpoints, Fernet-encrypted per-brand token storage, proactive refresh-token exchange, `v1alpha` reply `PATCH` + `reviews.get` moderation check, approval gate, duplicate prevention, and `PublishingAttempt` audit logging.

### Required Google Cloud & User-Consent Steps *(Requires Google Account-Owner Participation)*
1. **Google Cloud Project Creation**: Create or select a project in Google Cloud Console.
2. **Enable Required Business Profile APIs**:
   - Enable **`businessprofilereviews.googleapis.com`** (Google Business Profile Reviews API).
   - Enable **`mybusinessaccountmanagement.googleapis.com`** (My Business Account Management API).
3. **OAuth Consent Screen Setup**: Configure the OAuth consent screen (External or Internal) and add test/production users.
4. **Create OAuth Web Application Client**: Create an **OAuth 2.0 Client ID** of type **Web application**.
5. **Authorized Redirect URI Configuration**: Add the exact callback URI:
   ```text
   http://127.0.0.1:8001/api/publishing/oauth/callback/
   ```
   *(Use `https://` in production.)*
6. **Required OAuth Scope**:
   ```text
   https://www.googleapis.com/auth/business.manage
   ```
7. **Secure Environment Configuration**: Add `GBP_CLIENT_ID` and `GBP_CLIENT_SECRET` to `.env` (keep `GBP_TOKEN_ENCRYPTION_KEY` backed up securely; losing it makes stored encrypted tokens unrecoverable).
8. **Brand Owner/Manager Authorization**: Restart Django and call `POST /api/publishing/oauth/authorize/` with `{"brand_id": <id>}` as an admin, then open the returned `authorization_url` in a browser as the GBP location owner/manager and grant consent.
9. **Refresh-Token Acquisition**: Google redirects to `/api/publishing/oauth/callback/`, which validates single-use `state`, exchanges the authorization code for access + offline refresh tokens, and stores them Fernet-encrypted in `BrandGBPCredential`.
10. **OAuth Connection Verification**: Call `GET /api/publishing/oauth/status/?brand=<id>` to confirm `connected: true` and `has_refresh_token: true` (no secrets are exposed).
11. **Safe Publishing Activation**: Set `GBP_PUBLISHING_ENABLED=True` in `.env` and restart the Django backend only after OAuth connection is verified.

---

## Local Setup & Installation

### 1. Environment Configuration
```bash
cp .env.example .env
# Edit .env with your MySQL 8.x, Redis, and AI provider credentials
```

### 2. MySQL 8.x Setup
```sql
CREATE DATABASE gbp_review_agent CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```
Set `DB_ENGINE=mysql`, `DB_NAME=gbp_review_agent`, `DB_USER`, `DB_PASSWORD`, `DB_HOST=127.0.0.1`, `DB_PORT=3306` in `.env`.

### 3. Backend Setup
```bash
cd backend
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

### 4. Redis & Celery Worker
Start Redis (e.g., `redis-server` on port `6379`), then run:
```bash
cd backend
celery -A config worker -l info
```

### 5. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`. Swagger API docs are available at `http://localhost:8000/api/docs/`.

---

## Excel Input & Output Formats

### Input Columns (`.xlsx` / `.xls`)
`Review ID`, `GBP Location ID`, `Business Name`, `Brand Name`, `Business Category`, `Review Text`, `Star Rating`, `Reviewer Name` (optional), `Review Date`

### Output Columns (`GET /api/exports/responses/`)
`Review ID`, `Business Name`, `Review Sentiment`, `Generated Response`, `Response Uniqueness Score`, `Language`, `Guardrail Status`, `Approval Status`, `Publishing Status`, `Published Date`, `Error Details`

---

## Running Tests

```bash
cd backend
pytest -v
```

Frontend production build:
```bash
cd frontend
npm run build
```
