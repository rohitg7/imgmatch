# PaintDrop — Painting-Backdrop Matching Service

## Problem Statement

A company that sells paintings wants to show customers how each painting would look against various backdrop images (kitchen walls, office walls, living rooms, etc.). They have ~1,000 backdrops (growing over time) and paintings that can scale to millions. When a new painting is uploaded, the system should rank backdrops by aesthetic compatibility and optionally composite the painting onto the backdrop for a realistic preview.

This needs to be built as a **multi-tenant SaaS platform** — starting with one client in India, expanding to more clients and potentially a consumer-facing app.

### Project Constraints
- **Builder:** Solo developer, full-stack generalist
- **Priority:** Minimize cost (bootstrap budget)
- **Scale:** ~1,000 backdrops, one client in India, trial stage
- **Estimated monthly cost:** ~$11/mo

---

## Feature Specification

### F1: Backdrop Management (Tenant-Scoped)

| ID | Feature | Priority | Tier |
|----|---------|----------|------|
| F1.1 | **Bulk upload backdrops (ZIP)** — Upload a ZIP of backdrop images; system ingests all images, no manual metadata required | P0 | Basic |
| F1.2 | **AI metadata extraction pipeline** — On upload, run each image through Gemini Flash to auto-extract metadata. Runs as async background jobs via procrastinate. | P0 | Basic |
| F1.3 | **Single/batch backdrop upload** — Frontend supports uploading a single image or a batch; all go into the same processing queue | P1 | Basic |
| F1.4 | Generate and store SigLIP 2 embeddings for each backdrop on upload (part of the processing pipeline) | P0 | Basic |
| F1.5 | Auto-detect wall/placement areas using vision AI when coordinates not provided | P1 | Basic |
| F1.6 | CRUD operations for backdrops (list, view, update metadata, delete) | P0 | Basic |
| F1.7 | Define placement regions per backdrop (manual coordinates) | P0 | Basic |
| F1.8 | Manual metadata override — allow editing AI-extracted metadata after upload | P1 | Basic |
| F1.9 | Backdrop categories and tags — browsable/filterable (populated by AI extraction) | P1 | Basic |

**AI-Extracted Metadata per Backdrop (F1.2 detail):**

The processing pipeline sends each backdrop image to Gemini Flash and extracts:

| Category | Fields | Confidence |
|----------|--------|------------|
| **Room Type** | kitchen, living_room, bedroom, office, dining_room, hallway, etc. | High |
| **Dominant Colors** | Top 3-5 colors with hex codes and percentages | High |
| **Wall Color/Texture** | Color, material (painted, brick, wood, wallpaper) | High |
| **Lighting** | warm, cool, natural, artificial, mixed; brightness level | High |
| **Interior Style** | modern, traditional, minimalist, rustic, industrial, bohemian, etc. | Medium |
| **Furniture Present** | List of visible furniture (sofa, shelf, table, bed, etc.) | Medium |
| **Mood/Ambiance** | cozy, professional, elegant, casual, luxurious, etc. | Medium |
| **Suggested Painting Styles** | abstract, landscape, portrait, contemporary, classical, etc. | Lower |
| **Room Size Estimate** | small, medium, large | Lower |
| **Wall Available Area** | Estimated free wall space suitable for painting placement | Medium |

**Processing Pipeline Architecture:**
```
ZIP Upload / Single Image Upload
        │
        ▼
  ┌─────────────┐
  │ Upload API   │ → validates, extracts ZIP, stores raw images in local storage
  └──────┬──────┘
         │ enqueues job per image
         ▼
  ┌─────────────┐
  │ Processing   │ → picks up image jobs from Postgres queue (procrastinate)
  │ Queue        │    (works for 1 or 1000 images identically)
  └──────┬──────┘
         │ per image:
         ├──→ Generate SigLIP 2 embedding → store in pgvector
         ├──→ Call Gemini Flash → extract metadata → store in PostgreSQL
         └──→ (Optional) Auto-detect placement regions → store coordinates
```

### F2: Painting Matching Engine (Core)

| ID | Feature | Priority | Tier |
|----|---------|----------|------|
| F2.1 | Accept painting image (via direct upload OR URL) and generate embedding | P0 | Basic |
| F2.2 | **Fast Retrieval**: Vector similarity search — painting embedding vs all backdrop embeddings → top-N candidates | P0 | Basic |
| F2.3 | **LLM Re-ranking**: Send top-N candidates + painting to multimodal LLM for quality re-ranking with aesthetic reasoning | P1 | Premium |
| F2.4 | Return ranked list of backdrops with similarity scores | P0 | Basic |
| F2.5 | Configurable N (number of results) per tenant | P0 | Basic |
| F2.6 | Cache painting embeddings for repeat queries | P1 | Basic |
| F2.7 | Batch matching — process multiple paintings in one API call | P2 | Premium |

**Matching Approach (Hybrid):**
- **Tier 1 — Embedding Similarity (Basic):** SigLIP 2 generates embeddings that capture color palette, style, mood, content, and aesthetic compatibility. Vector similarity (cosine) retrieves top-N candidates in <1s. Self-hosted, zero marginal cost.
- **Tier 2 — LLM Re-ranking (Premium):** Send the painting + top-N backdrop images to a multimodal LLM (Gemini/GPT-4V). The LLM evaluates aesthetic harmony, color complementarity, style coherence, and spatial appropriateness. Returns re-ranked list with reasoning. **Billable premium feature.**

### F3: Compositing Engine (Premium Feature)

| ID | Feature | Priority | Tier |
|----|---------|----------|------|
| F3.1 | Composite painting onto backdrop at pre-defined placement coordinates | P1 | Premium |
| F3.2 | Composite painting onto auto-detected wall area | P2 | Premium |
| F3.3 | Perspective correction and proper scaling of painting on wall | P2 | Premium |
| F3.4 | Frame/border options for the painting in composite | P2 | Premium |
| F3.5 | Shadow and lighting adjustments for realism | P2 | Premium |
| F3.6 | Multiple paintings on same backdrop (side-by-side) | P2 | Premium |
| F3.7 | Return composite image URL (stored temporarily or permanently per tenant config) | P1 | Premium |

> **Note:** Compositing is a premium billable feature. Basic tier clients get ranked backdrop IDs only. Compositing is introduced alongside the billing stage so it can be monetized from day one.

### F4: Authentication & Multi-Tenancy

| ID | Feature | Priority | Tier |
|----|---------|----------|------|
| F4.1 | API key authentication (trial) | P0 | Basic |
| F4.2 | Tenant isolation — each client's data fully isolated via `tenant_id` | P0 | Basic |
| F4.3 | JWT/OAuth2 authentication | P1 | Platform |
| F4.4 | Tenant onboarding flow (self-service or admin-provisioned) | P1 | Platform |
| F4.5 | Tenant-level configuration (N results, premium features, storage limits) | P1 | Platform |
| F4.6 | Admin dashboard for tenant management | P2 | Platform |
| F4.7 | Role-based access within a tenant (admin, artist, viewer) | P2 | Platform |

### F5: Billing & Pricing

| ID | Feature | Priority | Tier |
|----|---------|----------|------|
| F5.1 | Usage tracking — count API calls per tenant (match, composite, LLM re-rank) | P0 | Premium |
| F5.2 | Tiered pricing model: Free tier, Standard, Premium | P1 | Premium |
| F5.3 | Premium feature gating (LLM re-ranking, compositing, CDN URLs) | P1 | Premium |
| F5.4 | Payment gateway integration (Razorpay for India, Stripe for US) | P2 | Premium |
| F5.5 | Invoice generation | P2 | Premium |

**Pricing Levers Identified:**
- Per-match API call (base embedding match)
- Per-LLM-rerank call (premium surcharge)
- Per-composite image generated (premium)
- CDN-hosted backdrop URLs (premium — eliminates client-side image storage)
- Number of backdrops managed
- Concurrent request limits / SLA tiers

### F6: Web UI

| ID | Feature | Priority | Tier |
|----|---------|----------|------|
| F6.1 | Painting upload/URL input + ranked backdrop results | P0 | Basic |
| F6.2 | Backdrop ZIP upload + processing status view | P0 | Basic |
| F6.3 | Backdrop export download | P0 | Basic |
| F6.4 | Backdrop management (browse, filter by metadata, delete) | P1 | Basic |
| F6.5 | Click backdrop to see composite preview | P1 | Premium |
| F6.6 | Side-by-side comparison of multiple backdrops | P2 | Basic |
| F6.7 | Mobile-responsive design | P2 | Platform |

### F7: Future Extensions (Identified, Not Scoped)

| ID | Feature | Notes |
|----|---------|-------|
| F7.1 | Consumer-facing app — users upload their own room photos + select paintings | Major new product vertical |
| F7.2 | AR/3D preview — see painting on wall through phone camera | Mobile app + ARKit/ARCore |
| F7.3 | Style transfer — adjust painting colors to better match room | Generative AI |
| F7.4 | Recommendation engine — "People who liked this backdrop also liked..." | Collaborative filtering |
| F7.5 | Artist analytics — which backdrops/styles drive sales | Data pipeline |
| F7.6 | Auto-generate backdrops using generative AI | Diffusion models |
| F7.7 | E-commerce integration (Shopify, WooCommerce plugins) | Plugin architecture |
| F7.8 | White-label solution for client companies | Theming/branding |

---

## API Design

### Endpoints Overview

| Method | Endpoint | Description | Tier |
|--------|----------|-------------|------|
| `POST` | `/api/v1/backdrops/upload` | Upload ZIP of backdrop images, returns batch ID | Basic |
| `GET` | `/api/v1/backdrops/upload/{batch_id}/status` | Processing status for a batch (polling) | Basic |
| `POST` | `/api/v1/backdrops/upload/{batch_id}/retry` | Re-queue failed retryable images | Basic |
| `GET` | `/api/v1/backdrops/export` | Download ZIP of all backdrops renamed to `{guid}.jpg` | Basic |
| `GET` | `/api/v1/backdrops` | List backdrops with AI-extracted metadata | Basic |
| `GET` | `/api/v1/backdrops/{id}` | Get single backdrop details + metadata | Basic |
| `DELETE` | `/api/v1/backdrops/{id}` | Delete a backdrop | Basic |
| `POST` | `/api/v1/match` | Submit painting (upload OR URL), get ranked backdrops (<5s) | Basic |
| `POST` | `/api/v1/composite` | Generate composite image | Premium |
| `GET` | `/api/v1/usage` | Usage statistics for billing | Premium |
| `GET` | `/health` | Health check | Basic |
| `GET` | `/ready` | Readiness check (DB connectivity) | Basic |

### Backdrop Upload & Status API Detail

**Upload Request:**
```http
POST /api/v1/backdrops/upload
Authorization: X-API-Key <key>
Content-Type: multipart/form-data

------boundary
Content-Disposition: form-data; name="file"; filename="backdrops.zip"
Content-Type: application/zip

<binary ZIP data>
------boundary--
```

**Upload Response:**
```json
{
  "batch_id": "batch_7e2f4a91-3b5c-4d8e-9f01-abcdef123456",
  "status": "accepted",
  "total_images_found": 47,
  "skipped": 2,
  "skipped_details": [
    {"filename": "thumbs.db", "reason": "not_an_image"},
    {"filename": "corrupt.jpg", "reason": "invalid_image_file"}
  ],
  "queued_for_processing": 45,
  "status_url": "/api/v1/backdrops/upload/batch_7e2f4a91.../status",
  "created_at": "2026-02-06T22:00:00Z"
}
```

**Status Response (in progress):**
```json
{
  "batch_id": "batch_7e2f4a91...",
  "status": "processing",
  "total": 45,
  "completed": 32,
  "failed": 1,
  "pending": 12,
  "progress_pct": 71.1,
  "started_at": "2026-02-06T22:00:05Z",
  "estimated_completion": "2026-02-06T22:03:00Z",
  "failures": [
    {
      "original_filename": "dark_room_03.jpg",
      "backdrop_id": "d4e5f6a7-b8c9-0123-defg-456789012345",
      "stage": "metadata_extraction",
      "error": "LLM API timeout after 3 retries",
      "retryable": true
    }
  ]
}
```

**Status Response (completed):**
```json
{
  "batch_id": "batch_7e2f4a91...",
  "status": "completed",
  "total": 45,
  "completed": 44,
  "failed": 1,
  "pending": 0,
  "progress_pct": 100.0,
  "started_at": "2026-02-06T22:00:05Z",
  "completed_at": "2026-02-06T22:04:30Z",
  "duration_seconds": 265,
  "failures": [...],
  "summary": {
    "embeddings_generated": 44,
    "metadata_extracted": 44,
    "placement_regions_detected": 38
  }
}
```

> **Polling strategy:** Poll every 5s while `status` is `"processing"`. For 500+ images, increase to 10-15s.
> **Batch statuses:** `accepted` → `processing` → `completed` | `completed_with_errors` | `failed`
> **Retry:** `POST /api/v1/backdrops/upload/{batch_id}/retry` re-queues all retryable failures.

### Match API Detail

**Request Option 1 — JSON with painting URL:**
```http
POST /api/v1/match
Authorization: X-API-Key <key>
Content-Type: application/json

{
  "painting_url": "https://client-cdn.example.com/paintings/sunset-oil.jpg",
  "top_n": 5,
  "include_metadata": true,
  "use_llm_reranking": false
}
```

**Request Option 2 — Direct image upload (multipart):**
```http
POST /api/v1/match
Authorization: X-API-Key <key>
Content-Type: multipart/form-data

<painting image + top_n + include_metadata + use_llm_reranking as form fields>
```

> - Max file size: 10MB (configurable per tenant)
> - Accepted formats: JPEG, PNG, WebP
> - Server resizes to standard resolution before embedding
> - Uploaded paintings are NOT persisted (used only for embedding, then discarded)

**Response (Basic Tier):**
```json
{
  "request_id": "req_8f2a1b3c",
  "painting_source": "upload",
  "matched_at": "2026-02-06T21:45:00Z",
  "results": [
    {
      "rank": 1,
      "backdrop_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "score": 0.94,
      "metadata": {
        "room_type": "living_room",
        "dominant_colors": ["#8B7355", "#F5F5DC", "#D2B48C"],
        "wall_color": "#F5F5DC",
        "interior_style": "modern",
        "lighting": "warm",
        "mood": "cozy",
        "furniture": ["sofa", "coffee_table", "bookshelf"]
      }
    }
  ],
  "total_backdrops_searched": 1000,
  "processing_time_ms": 1850,
  "tier": "basic",
  "llm_reranked": false
}
```

**Response (Premium Tier — with CDN URLs and LLM re-ranking):**
```json
{
  "request_id": "req_8f2a1b3c",
  "painting_source": "url",
  "matched_at": "2026-02-06T21:45:00Z",
  "results": [
    {
      "rank": 1,
      "backdrop_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "score": 0.96,
      "image_url": "https://cdn.paintdrop.io/t/abc123/backdrops/a1b2c3d4.jpg",
      "thumbnail_url": "https://cdn.paintdrop.io/t/abc123/thumbs/a1b2c3d4.jpg",
      "metadata": { ... },
      "llm_reasoning": "The warm earth tones of this sunset painting complement the beige walls and wooden furniture."
    }
  ],
  "total_backdrops_searched": 1000,
  "processing_time_ms": 3200,
  "tier": "premium",
  "llm_reranked": true
}
```

### Backdrop Export API Detail

**Request:**
```http
GET /api/v1/backdrops/export
Authorization: X-API-Key <key>
```

**Response:** ZIP file download with images renamed to `{backdrop_id}.jpg` + JSON manifest:
```json
{
  "exported_at": "2026-02-06T21:45:00Z",
  "total_backdrops": 1000,
  "backdrops": [
    {
      "backdrop_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "filename": "a1b2c3d4-e5f6-7890-abcd-ef1234567890.jpg",
      "original_filename": "kitchen_modern_01.jpg",
      "metadata": { ... },
      "processing_status": "completed"
    }
  ]
}
```

> **Client workflow (Basic Tier):**
> 1. Upload ZIP → get batch ID
> 2. Poll status until processing complete
> 3. Download export ZIP → store locally, map GUIDs
> 4. Call match API with painting URL → get ranked backdrop GUIDs
> 5. Look up GUID in local storage to display backdrop image

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                        API Gateway / Load Balancer                   │
│                   (Rate Limiting, API Key Auth)                       │
└──────────────────────────┬──────────────────────────────────────────┘
                           │
         ┌─────────────────┼─────────────────┐
         │                 │                 │
  ┌──────▼──────┐  ┌───────▼──────┐  ┌──────▼──────────┐
  │  Matching    │  │ Compositing  │  │  Backdrop Upload │
  │  Service     │  │  Service     │  │  API (ZIP/single)│
  │  (sync API)  │  │  (Premium)   │  │                  │
  └──┬───┬──────┘  └──────┬───────┘  └───────┬──────────┘
     │   │                │                   │ enqueue
     │   │                │           ┌───────▼──────────┐
     │   │                │           │  Processing Queue  │
     │   │                │           │  (Postgres-backed)  │
     │   │                │           └───────┬──────────┘
     │   │                │                   │ per image:
     │   │                │           ┌───────▼──────────┐
     │   │                │           │  Background       │
     │   │                │           │  Worker(s)        │
     │   │                │           │  ├─ SigLIP embed  │
     │   │                │           │  ├─ Gemini meta   │
     │   │                │           │  └─ Placement det.│
     │   │                │           └──┬───┬────┬──────┘
     │   │                │              │   │    │
  ┌──▼───▼──┐  ┌─────────▼──┐  ┌────────▼───▼────▼────┐
  │pgvector  │  │Image       │  │PostgreSQL             │
  │(vectors) │  │Processing  │  │(metadata, tenants,    │
  │          │  │(Pillow)    │  │ categories, usage,    │
  └──────────┘  └────────────┘  │ task queue)           │
                      │         └───────────────────────┘
    ┌─────────────────┼──────────┐
    │                 │          │
┌───▼───────┐  ┌─────▼────┐  ┌─▼──────┐
│Local FS   │  │CDN       │  │LLM API │
│(trial) /  │  │(Premium) │  │(Gemini │
│S3/GCS     │  └──────────┘  │Flash)  │
│(later)    │                └────────┘
└───────────┘
```

### Key Design Decisions

1. **Monorepo, modular monolith** — Single FastAPI app with clear module boundaries. Split into microservices only when scale demands it.

2. **Multi-tenancy via row-level isolation** — Single PostgreSQL database with `tenant_id` on every table. Simple and cost-effective.

3. **SigLIP 2 for embeddings** — Self-hosted via HuggingFace Transformers. Generates 768-dim embeddings capturing visual semantics. Free, better than CLIP, ~100-200ms/image. Backdrops pre-embedded on upload; paintings embedded on-the-fly.

4. **pgvector for vector search** — PostgreSQL extension, no separate vector DB. Handles 10K vectors in <10ms. Migrate to dedicated vector DB only at 100K+ vectors.

5. **Gemini Flash for metadata** — 10-20× cheaper than GPT-4V (~$0.005-0.01/image vs $0.09-0.13). GPT-4V available as fallback. Abstract behind interface.

6. **PostgreSQL as task queue** — `procrastinate` library using LISTEN/NOTIFY + SKIP LOCKED. Eliminates Redis — PostgreSQL handles relational data, vectors, AND the task queue.

7. **Local filesystem first** — Object storage abstracted behind interface. Start with local FS ($0), swap to S3/GCS when CDN or multi-server is needed.

8. **PaaS deployment** — Railway/Render or single VPS (~$10/mo). No Kubernetes, no Terraform until multi-tenant stage.

---

## Non-Functional Requirements

| Requirement | Target |
|-------------|--------|
| Matching API latency | < 5 seconds (P95) |
| Compositing API latency | < 10 seconds (P95) |
| Availability | 99.5% (trial), 99.9% (production) |
| Concurrent users | 10 (trial), 100+ (production) |
| Backdrops per tenant | Up to 10,000 |
| Paintings scale | Up to 1M+ |
| Data isolation | Complete tenant isolation (row-level) |
| Security | HTTPS, API key rotation, input validation, image validation |
| Region | India (initial), US (future) |

---

## Open Questions / Risks

1. **SigLIP 2 embedding quality** — Need to validate that embeddings capture "aesthetic compatibility" well enough for painting-backdrop matching. May need fine-tuning or a custom model.
2. **Auto-detection accuracy** — Wall area auto-detection may not work well for all backdrop types (cluttered rooms, unusual angles). Need fallback to manual placement.
3. **Compositing realism** — Perspective correction and lighting matching are hard problems. Start simple (flat overlay) and improve iteratively.
4. **Cost at scale** — LLM re-ranking costs could be significant at millions of paintings. Monitor and optimize.
5. **Latency budget** — 5s for matching = ~100-200ms embedding (self-hosted) + <10ms vector search + network/processing buffer. Should be comfortable with self-hosted SigLIP 2.

---

## Tech Stack

| Layer | Technology | Notes |
|-------|-----------|-------|
| **API Framework** | FastAPI (Python 3.11+) | Async, auto-generates Swagger docs |
| **Database** | PostgreSQL 16 + pgvector | Relational data + vector search + task queue in one DB |
| **Task Queue** | procrastinate (Postgres-backed) | LISTEN/NOTIFY + SKIP LOCKED, no extra infrastructure |
| **ORM / Migrations** | SQLAlchemy 2.0 + Alembic | Async support, schema versioning |
| **Validation** | Pydantic v2 | Request/response schemas (built into FastAPI) |
| **Embedding Model** | SigLIP 2 (self-hosted via HuggingFace) | Free, better than CLIP, ~100-200ms/image on CPU |
| **LLM (Metadata)** | Gemini Flash (primary) | ~$0.005-0.01/image for metadata extraction |
| **LLM (Fallback)** | GPT-4 Vision (optional) | Higher quality, 10-20× more expensive |
| **Image Processing** | Pillow | Resizing, validation, basic manipulation |
| **Object Storage** | Local filesystem (trial) | Behind abstraction layer; swap to S3/GCS later |
| **Web UI** | React | Separate frontend app |
| **Containerization** | Docker + Docker Compose | Dev and prod environments |
| **Prod Deployment** | Railway / Render or single VPS | ~$10/mo managed, zero DevOps |
| **CI/CD** | GitHub Actions | Build, test, lint, deploy |
| **Monitoring** | Structured JSON logging + UptimeRobot | Health endpoints, request timing middleware |

---

## Directory Structure

```
imgmatch/
├── src/
│   ├── api/                       # FastAPI routes
│   │   ├── v1/
│   │   │   ├── match.py           # Matching endpoints
│   │   │   ├── backdrops.py       # Backdrop upload (ZIP) + CRUD
│   │   │   ├── upload_status.py   # Processing batch status
│   │   │   └── health.py          # Health checks
│   │   └── deps.py                # Shared dependencies (auth, DB session)
│   ├── core/
│   │   ├── config.py              # Settings/configuration
│   │   ├── security.py            # API key auth middleware
│   │   └── tenant.py              # Multi-tenancy context
│   ├── pipeline/                  # Backdrop processing pipeline
│   │   ├── tasks.py               # Procrastinate task definitions
│   │   ├── worker.py              # Worker entry point
│   │   ├── metadata_extractor.py  # Gemini Flash metadata extraction
│   │   └── prompts.py             # LLM prompt templates
│   ├── matching/
│   │   ├── embeddings.py          # SigLIP 2 embedding generation
│   │   └── similarity.py          # pgvector similarity search
│   ├── storage/
│   │   ├── object_store.py        # Storage abstraction (local FS / S3)
│   │   └── image_utils.py         # Image download/processing
│   ├── models/
│   │   ├── db.py                  # SQLAlchemy models
│   │   └── schemas.py             # Pydantic API schemas
│   ├── db/
│   │   ├── session.py             # DB session management
│   │   └── migrations/            # Alembic migrations
│   └── main.py                    # FastAPI app entry point
├── ui/                            # React frontend
├── tests/
├── .github/workflows/             # CI/CD
├── docker-compose.yml             # API + Worker + PostgreSQL
├── Dockerfile
├── pyproject.toml
└── README.md
```

---

## Implementation Stages

### Stage 1: Project Foundation
> Get a running app with database, Docker, and CI/CD — no features yet.

- [ ] **1.1** Python project scaffolding — `pyproject.toml`, FastAPI app, project structure, linting (ruff), formatting (black), pytest
- [ ] **1.2** Docker setup — `Dockerfile` for API, `docker-compose.yml` with FastAPI + PostgreSQL 16 (pgvector extension)
- [ ] **1.3** Database foundation — SQLAlchemy 2.0 async models, Alembic migrations, pgvector extension enabled, base schema (tenants table)
- [ ] **1.4** Procrastinate setup — integrate with existing PostgreSQL, define worker entry point, verify job enqueue/dequeue works
- [ ] **1.5** API key authentication — middleware that validates `X-API-Key` header against tenant records
- [ ] **1.6** Health endpoints — `GET /health` and `GET /ready` (checks DB connectivity)
- [ ] **1.7** Structured JSON logging — request/response logging middleware with correlation IDs, request timing
- [ ] **1.8** CI/CD pipeline — GitHub Actions workflow: lint, test, build Docker image
- [ ] **1.9** Storage abstraction — `ObjectStore` interface with `LocalFileStorage` implementation (save/get/delete/list files)

**Deliverable:** Running FastAPI app in Docker with PostgreSQL, auth, logging, CI — ready to build features on top.

---

### Stage 2: Backdrop Upload & Processing Pipeline
> Accept backdrop images, process them through AI, store embeddings + metadata.

- [ ] **2.1** Backdrop database models — `backdrops`, `backdrop_metadata`, `upload_batches`, `placement_regions` tables with `tenant_id` isolation
- [ ] **2.2** ZIP upload API — `POST /api/v1/backdrops/upload` accepts ZIP, validates images, extracts to local storage, creates DB records, returns batch ID
- [ ] **2.3** SigLIP 2 embedding pipeline — load model at startup, generate embeddings per image, store as pgvector column on backdrop record
- [ ] **2.4** Gemini Flash metadata extraction — call Gemini API per image, extract room type, colors, style, mood, furniture, lighting; store as structured JSON in PostgreSQL
- [ ] **2.5** Processing pipeline orchestration — procrastinate tasks that run embedding + metadata extraction + (optional) placement detection per image
- [ ] **2.6** Upload status API — `GET /api/v1/backdrops/upload/{batch_id}/status` showing progress, failures, retry capability
- [ ] **2.7** Retry API — `POST /api/v1/backdrops/upload/{batch_id}/retry` re-queues failed retryable images

**Deliverable:** Upload a ZIP of backdrops → system processes each image (embedding + metadata) in background → poll status until complete.

---

### Stage 3: Backdrop Management & Export
> CRUD operations and export functionality for backdrops.

- [ ] **3.1** List backdrops API — `GET /api/v1/backdrops` with pagination, filtering by metadata (room type, style, etc.)
- [ ] **3.2** Get backdrop details API — `GET /api/v1/backdrops/{id}` returns full metadata, placement regions, processing status
- [ ] **3.3** Delete backdrop API — `DELETE /api/v1/backdrops/{id}` removes from DB + storage
- [ ] **3.4** Export API — `GET /api/v1/backdrops/export` generates ZIP of all backdrops renamed to `{guid}.jpg` with JSON manifest

**Deliverable:** Full CRUD for backdrops + ZIP export for client-side storage.

---

### Stage 4: Matching Engine
> Core product feature — match a painting to the best backdrops.

- [ ] **4.1** Match API — `POST /api/v1/match` accepts painting image (upload or URL), generates SigLIP 2 embedding on-the-fly
- [ ] **4.2** Vector similarity search — query pgvector for top-N backdrops by cosine similarity, return ranked results with scores + metadata
- [ ] **4.3** Configurable N — per-tenant setting for number of results returned
- [ ] **4.4** Painting embedding cache — cache painting embeddings for repeat queries (in-memory or DB)
- [ ] **4.5** Performance validation — verify <5s P95 latency for the full match pipeline (embed + search + response)

**Deliverable:** Working matching API — upload a painting, get ranked backdrop recommendations in <5s.

---

### Stage 5: React Web UI
> Basic frontend for demo and client testing.

- [ ] **5.1** React project setup — Vite, React Router, API client (axios/fetch)
- [ ] **5.2** Painting match page — upload painting or paste URL, display ranked backdrop results with scores and metadata
- [ ] **5.3** Backdrop upload page — ZIP upload form with processing status polling (progress bar, failure list)
- [ ] **5.4** Backdrop browser — paginated list of backdrops with metadata, filter by room type/style, delete
- [ ] **5.5** Export download — button to trigger and download backdrop export ZIP

**Deliverable:** Functional web interface the client can use to test the product.

---

### Stage 6: Deployment & Documentation
> Ship it to production.

- [ ] **6.1** Production deployment — deploy to Railway/Render or VPS with Docker Compose
- [ ] **6.2** Environment configuration — production secrets, Gemini API key, database URL, storage paths
- [ ] **6.3** UptimeRobot setup — free monitoring on `/health` endpoint
- [ ] **6.4** API documentation — Swagger/OpenAPI auto-docs (FastAPI built-in), quick-start guide for client
- [ ] **6.5** README — setup instructions, architecture overview, API usage examples

**Deliverable:** Production-running service accessible by the first client.

---

### Stage 7: Billing & Premium Features (Post-Trial)
> Monetize the product — charge for usage and unlock premium features.

- [ ] **7.1** Usage tracking — count and log API calls per tenant (match, composite, LLM re-rank)
- [ ] **7.2** LLM re-ranking (premium) — send top-N candidates + painting to Gemini/GPT-4V for aesthetic re-ranking with reasoning
- [ ] **7.3** Compositing engine (premium) — Pillow + OpenCV for painting-on-backdrop composite images with perspective correction
- [ ] **7.4** CDN-hosted backdrop URLs (premium) — move to cloud storage (S3/GCS), match response includes public image URLs
- [ ] **7.5** Pricing model — tiered plans, feature gating, usage quotas
- [ ] **7.6** Payment integration — Razorpay (India market)
- [ ] **7.7** Usage dashboard — tenant-facing usage stats and billing summary

---

### Stage 8: Multi-Tenant Platform (Future)
> Scale to multiple clients.

- [ ] **8.1** Tenant onboarding flow — self-service or admin-provisioned
- [ ] **8.2** JWT/OAuth2 authentication — replace API keys
- [ ] **8.3** Tenant configuration portal — per-tenant settings
- [ ] **8.4** Admin dashboard — manage tenants, cross-tenant analytics
- [ ] **8.5** Infrastructure as Code — Terraform for cloud resources
- [ ] **8.6** Full observability stack — OpenTelemetry + Prometheus + Grafana
- [ ] **8.7** Data isolation hardening — audit tenant boundaries

---

### Stage 9: Consumer App & Extensions (Future)
> Public-facing product and platform expansion.

- [ ] **9.1** Consumer web/mobile app — users upload room photos, browse paintings
- [ ] **9.2** User accounts — social login, profiles
- [ ] **9.3** Stripe integration — US market
- [ ] **9.4** Multi-region deployment
- [ ] **9.5** AR/3D preview — camera-based wall preview
- [ ] **9.6** E-commerce integrations — Shopify/WooCommerce plugins
- [ ] **9.7** Recommendation engine — collaborative filtering
- [ ] **9.8** Generative AI — style transfer, auto-generated backdrops
