# PaintDrop — Painting-Backdrop Matching Service

## Problem Statement

A company that sells paintings wants to show customers how each painting would look against various backdrop images (kitchen walls, office walls, living rooms, etc.). They have ~1,000 backdrops (growing over time) and paintings that can scale to millions. When a new painting is uploaded, the system should rank backdrops by aesthetic compatibility and optionally composite the painting onto the backdrop for a realistic preview.

This needs to be built as a **multi-tenant SaaS platform** — starting with one client in India, expanding to more clients and potentially a consumer-facing app.

---

## Feature Specification

### F1: Backdrop Management (Tenant-Scoped)

| ID | Feature | Priority | Stage |
|----|---------|----------|-------|
| F1.1 | **Bulk upload backdrops (ZIP)** — Upload a ZIP of backdrop images; system ingests all images, no manual metadata required | P0 | Trial |
| F1.2 | **AI metadata extraction pipeline** — On upload, run each image through a vision LLM to auto-extract metadata (see below). Runs as async background jobs from a processing queue. | P0 | Trial |
| F1.3 | **Single/batch backdrop upload** — Frontend supports uploading a single image or a batch; all go into the same backend processing queue for embedding + metadata extraction | P1 | Post-Trial |
| F1.4 | Generate and store CLIP embeddings for each backdrop on upload (part of the processing pipeline) | P0 | Trial |
| F1.5 | Auto-detect wall/placement areas using vision AI when coordinates not provided | P1 | Trial |
| F1.6 | CRUD operations for backdrops (list, view, update metadata, delete) | P0 | Trial |
| F1.7 | Define placement regions per backdrop (manual coordinates) | P0 | Trial |
| F1.8 | Manual metadata override — allow editing AI-extracted metadata after upload | P1 | Post-Trial |
| F1.9 | Backdrop categories and tags — browsable/filterable (populated by AI extraction) | P1 | Post-Trial |

**AI-Extracted Metadata per Backdrop (F1.2 detail):**

The processing pipeline sends each backdrop image to a vision LLM (GPT-4 Vision / Gemini Vision) and extracts:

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
  │ Upload API   │ → validates, extracts ZIP, stores raw images in object storage
  └──────┬──────┘
         │ enqueues job per image
         ▼
  ┌─────────────┐
  │ Processing   │ → picks up image jobs from queue
  │ Queue        │    (works for 1 or 1000 images identically)
  └──────┬──────┘
         │ per image:
         ├──→ Generate CLIP embedding → store in pgvector
         ├──→ Call vision LLM → extract metadata → store in PostgreSQL
         └──→ (Optional) Auto-detect placement regions → store coordinates
```

### F2: Painting Matching Engine (Core)

| ID | Feature | Priority | Stage |
|----|---------|----------|-------|
| F2.1 | Accept painting image (via direct upload OR URL) and generate embedding | P0 | Trial |
| F2.2 | **Fast Retrieval**: Vector similarity search — painting embedding vs all backdrop embeddings → top-N candidates | P0 | Trial |
| F2.3 | **LLM Re-ranking (Premium)**: Send top-N candidates + painting to multimodal LLM for quality re-ranking with aesthetic reasoning | P1 | Trial |
| F2.4 | Return ranked list of backdrops with similarity scores | P0 | Trial |
| F2.5 | Configurable N (number of results) per tenant | P0 | Trial |
| F2.6 | Cache painting embeddings for repeat queries | P1 | Trial |
| F2.7 | Batch matching — process multiple paintings in one API call | P2 | Post-Trial |

**Matching Approach (Hybrid):**
- **Tier 1 — Embedding Similarity (included in base):** Use CLIP (or similar multimodal model) to generate embeddings that capture color palette, style, mood, content, and aesthetic compatibility. Vector similarity (cosine) retrieves top-N candidates in <1s.
- **Tier 2 — LLM Re-ranking (premium add-on):** Send the painting + top-N backdrop images to a multimodal LLM (GPT-4 Vision / Gemini Vision). The LLM evaluates aesthetic harmony, color complementarity, style coherence, and spatial appropriateness. Returns re-ranked list with reasoning. This is a **billable premium feature**.

### F3: Compositing Engine (Premium Feature)

| ID | Feature | Priority | Stage |
|----|---------|----------|-------|
| F3.1 | Composite painting onto backdrop at pre-defined placement coordinates | P1 | Billing Stage |
| F3.2 | Composite painting onto auto-detected wall area | P2 | Billing Stage |
| F3.3 | Perspective correction and proper scaling of painting on wall | P2 | Billing Stage |
| F3.4 | Frame/border options for the painting in composite | P2 | Post-Billing |
| F3.5 | Shadow and lighting adjustments for realism | P2 | Post-Billing |
| F3.6 | Multiple paintings on same backdrop (side-by-side) | P2 | Post-Billing |
| F3.7 | Return composite image URL (stored temporarily or permanently per tenant config) | P1 | Billing Stage |

> **Note:** Compositing is a premium billable feature. Trial clients get ranked backdrop IDs only. Compositing is introduced alongside the billing stage so it can be monetized from day one.

### F4: API Design

| ID | Feature | Priority | Stage |
|----|---------|----------|-------|
| F4.1 | `POST /api/v1/backdrops/upload` — Upload ZIP of backdrop images, returns batch ID | P0 | Trial |
| F4.2 | `GET /api/v1/backdrops/upload/{batch_id}/status` — Processing status for a batch (polling) | P0 | Trial |
| F4.2a | `POST /api/v1/backdrops/upload/{batch_id}/retry` — Re-queue failed retryable images | P1 | Trial |
| F4.3 | `GET /api/v1/backdrops/export` — Download ZIP of all backdrops renamed to `{guid}.jpg` | P0 | Trial |
| F4.4 | `GET /api/v1/backdrops` — List backdrops with AI-extracted metadata | P0 | Trial |
| F4.5 | `GET /api/v1/backdrops/{id}` — Get single backdrop details + metadata | P0 | Trial |
| F4.6 | `DELETE /api/v1/backdrops/{id}` — Delete a backdrop | P0 | Trial |
| F4.7 | `POST /api/v1/match` — Submit painting (image upload OR URL), get ranked backdrops (sync, <5s) | P0 | Trial |
| F4.8 | `POST /api/v1/composite` — Generate composite image (Premium) | P1 | Billing Stage |
| F4.9 | `GET /api/v1/usage` — Usage statistics for billing | P1 | Billing Stage |
| F4.10 | API versioning (v1, v2, etc.) | P0 | Trial |
| F4.11 | OpenAPI/Swagger documentation | P0 | Trial |
| F4.12 | Rate limiting per tenant/API key | P1 | Trial |
| F4.13 | Webhook notifications for async operations (e.g., batch processing complete) | P2 | Post-Trial |

**CDN-hosted backdrop URLs (Premium):**

| ID | Feature | Priority | Stage |
|----|---------|----------|-------|
| F4.14 | CDN-hosted backdrop image URLs — match response includes permanent public URLs | P1 | Billing Stage |
| F4.15 | CDN-hosted thumbnail URLs for quick preview | P2 | Billing Stage |

> **Basic tier:** Client downloads all backdrops upfront via export ZIP, maps GUIDs locally. Match API returns only IDs.
> **Premium tier:** Match API returns CDN URLs directly. No local storage needed by client.

---

#### Backdrop Upload & Status API (F4.1, F4.2 Detail)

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
  "status_url": "/api/v1/backdrops/upload/batch_7e2f4a91-3b5c-4d8e-9f01-abcdef123456/status",
  "created_at": "2026-02-06T22:00:00Z"
}
```

**Status Polling Request:**
```http
GET /api/v1/backdrops/upload/{batch_id}/status
Authorization: X-API-Key <key>
```

**Status Response (in progress):**
```json
{
  "batch_id": "batch_7e2f4a91-3b5c-4d8e-9f01-abcdef123456",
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
  "batch_id": "batch_7e2f4a91-3b5c-4d8e-9f01-abcdef123456",
  "status": "completed",
  "total": 45,
  "completed": 44,
  "failed": 1,
  "pending": 0,
  "progress_pct": 100.0,
  "started_at": "2026-02-06T22:00:05Z",
  "completed_at": "2026-02-06T22:04:30Z",
  "duration_seconds": 265,
  "failures": [
    {
      "original_filename": "dark_room_03.jpg",
      "backdrop_id": "d4e5f6a7-b8c9-0123-defg-456789012345",
      "stage": "metadata_extraction",
      "error": "LLM API timeout after 3 retries",
      "retryable": true
    }
  ],
  "summary": {
    "embeddings_generated": 44,
    "metadata_extracted": 44,
    "placement_regions_detected": 38
  }
}
```

> **Polling strategy (recommended for clients):**
> 1. After upload, wait 5 seconds, then poll
> 2. Poll every 5 seconds while `status` is `"processing"`
> 3. Stop polling when `status` is `"completed"` or `"failed"`
> 4. For large batches (500+ images), increase poll interval to 10-15 seconds
>
> **Batch statuses:** `accepted` → `processing` → `completed` | `completed_with_errors` | `failed`
>
> **Retry failed images:** `POST /api/v1/backdrops/upload/{batch_id}/retry` (re-queues all retryable failures)

---

#### Match API Response Format (F4.7 Detail)

**Request Option 1 — JSON with painting URL:**
```http
POST /api/v1/match
Authorization: X-API-Key <key>
Content-Type: application/json

{
  "painting_url": "https://client-cdn.example.com/paintings/sunset-oil.jpg",
  "top_n": 5,                          // optional, uses tenant default if omitted
  "include_metadata": true,             // optional, default true
  "use_llm_reranking": false            // optional, premium feature, default false
}
```

**Request Option 2 — Direct image upload (multipart):**
```http
POST /api/v1/match
Authorization: X-API-Key <key>
Content-Type: multipart/form-data

------boundary
Content-Disposition: form-data; name="painting"; filename="sunset-oil.jpg"
Content-Type: image/jpeg

<binary image data>
------boundary
Content-Disposition: form-data; name="top_n"

5
------boundary
Content-Disposition: form-data; name="include_metadata"

true
------boundary
Content-Disposition: form-data; name="use_llm_reranking"

false
------boundary--
```

> **Notes on direct upload:**
> - Max file size: 10MB (configurable per tenant)
> - Accepted formats: JPEG, PNG, WebP
> - The server resizes to a standard resolution before embedding (e.g., 512×512 for CLIP) — so clients can send low-res images to save bandwidth
> - Uploaded images are NOT persisted (used only for embedding, then discarded) unless the client opts into painting storage (future feature)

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
    },
    {
      "rank": 2,
      "backdrop_id": "b2c3d4e5-f6a7-8901-bcde-f12345678901",
      "score": 0.89,
      "metadata": { ... }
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
  "painting_url": "https://client-cdn.example.com/paintings/sunset-oil.jpg",
  "matched_at": "2026-02-06T21:45:00Z",
  "results": [
    {
      "rank": 1,
      "backdrop_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "score": 0.96,
      "image_url": "https://cdn.paintdrop.io/t/abc123/backdrops/a1b2c3d4.jpg",
      "thumbnail_url": "https://cdn.paintdrop.io/t/abc123/thumbs/a1b2c3d4.jpg",
      "metadata": { ... },
      "llm_reasoning": "The warm earth tones of this sunset painting complement the beige walls and wooden furniture. The painting's horizontal composition works well above the sofa."
    }
  ],
  "total_backdrops_searched": 1000,
  "processing_time_ms": 3200,
  "tier": "premium",
  "llm_reranked": true
}
```

#### Backdrop Export Response (F4.3 Detail)

**Request:**
```http
GET /api/v1/backdrops/export
Authorization: X-API-Key <key>
```

**Response:**
Returns a ZIP file download. Each image is renamed to `{backdrop_id}.jpg`.
```
backdrops_export_2026-02-06.zip
├── a1b2c3d4-e5f6-7890-abcd-ef1234567890.jpg
├── b2c3d4e5-f6a7-8901-bcde-f12345678901.jpg
├── c3d4e5f6-a7b8-9012-cdef-123456789012.jpg
└── ... (1000 files)
```

Also returns a JSON manifest (included in ZIP):
```json
// manifest.json
{
  "exported_at": "2026-02-06T21:45:00Z",
  "total_backdrops": 1000,
  "backdrops": [
    {
      "backdrop_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
      "filename": "a1b2c3d4-e5f6-7890-abcd-ef1234567890.jpg",
      "original_filename": "kitchen_modern_01.jpg",
      "metadata": {
        "room_type": "kitchen",
        "dominant_colors": ["#556B2F", "#808080", "#FFFFFF"],
        "wall_color": "#FFFFFF",
        "interior_style": "modern",
        "lighting": "natural",
        "mood": "clean",
        "furniture": ["kitchen_island", "bar_stools", "pendant_lights"]
      },
      "processing_status": "completed"
    }
  ]
}
```

> **Client workflow:**
> 1. Upload ZIP → get batch ID
> 2. Poll status until processing complete
> 3. Download export ZIP → store locally, map GUIDs
> 4. Call match API with painting URL → get ranked backdrop GUIDs
> 5. Look up GUID in local storage to display backdrop image

### F5: Authentication & Multi-Tenancy

| ID | Feature | Priority | Stage |
|----|---------|----------|-------|
| F5.1 | API key authentication (trial) | P0 | Trial |
| F5.2 | Tenant isolation — each client's backdrops, paintings, and data fully isolated | P0 | Trial |
| F5.3 | JWT/OAuth2 authentication | P1 | Multi-Tenant Stage |
| F5.4 | Tenant onboarding flow (self-service or admin-provisioned) | P1 | Multi-Tenant Stage |
| F5.5 | Tenant-level configuration (N results, premium features, storage limits) | P1 | Multi-Tenant Stage |
| F5.6 | Admin dashboard for tenant management | P2 | Multi-Tenant Stage |
| F5.7 | Role-based access within a tenant (admin, artist, viewer) | P2 | Multi-Tenant Stage |

### F6: Billing & Pricing

| ID | Feature | Priority | Stage |
|----|---------|----------|-------|
| F6.1 | Usage tracking — count API calls per tenant (match, composite, LLM re-rank) | P0 | Billing Stage |
| F6.2 | Tiered pricing model: Free tier, Standard, Premium | P1 | Billing Stage |
| F6.3 | Premium feature gating (LLM re-ranking, advanced compositing) | P1 | Billing Stage |
| F6.4 | Usage-based billing for LLM re-ranking calls | P1 | Billing Stage |
| F6.5 | Monthly/annual subscription plans | P2 | Billing Stage |
| F6.6 | Payment gateway integration (Razorpay for India, Stripe for US) | P2 | Billing Stage |
| F6.7 | Invoice generation | P2 | Billing Stage |

**Pricing Levers Identified:**
- Per-match API call (base embedding match)
- Per-LLM-rerank call (premium surcharge)
- Per-composite image generated (premium)
- CDN-hosted backdrop URLs (premium — eliminates client-side image storage)
- Storage for backdrop images (if exceeding base allowance)
- Number of backdrops managed
- Concurrent request limits / SLA tiers

### F7: Web UI (Basic Demo/Test Interface)

| ID | Feature | Priority | Stage |
|----|---------|----------|-------|
| F7.1 | Painting URL input | P0 | Trial |
| F7.2 | Display ranked backdrop results (IDs + metadata + scores) | P0 | Trial |
| F7.3 | Backdrop ZIP upload + processing status view | P0 | Trial |
| F7.4 | Backdrop export download | P0 | Trial |
| F7.5 | Click backdrop to see composite preview | P1 | Billing Stage |
| F7.6 | Backdrop management UI (browse, filter by metadata, delete) | P1 | Trial |
| F7.7 | Side-by-side comparison of multiple backdrops | P2 | Post-Trial |
| F7.8 | Mobile-responsive design | P2 | Consumer App Stage |

### F8: Monitoring, Observability & DevOps

| ID | Feature | Priority | Stage |
|----|---------|----------|-------|
| F8.1 | Structured logging (JSON) with correlation IDs | P0 | Trial |
| F8.2 | Health check endpoints (`/health`, `/ready`) | P0 | Trial |
| F8.3 | Application metrics (request latency, error rates, matching times) | P0 | Trial |
| F8.4 | Distributed tracing (OpenTelemetry) | P1 | Trial |
| F8.5 | Alerting on error rate spikes, latency degradation | P1 | Trial |
| F8.6 | Infrastructure as Code (Terraform/Pulumi) | P0 | Trial |
| F8.7 | CI/CD pipeline (GitHub Actions) | P0 | Trial |
| F8.8 | Container-based deployment (Docker + Kubernetes or serverless containers) | P0 | Trial |
| F8.9 | Blue/green or canary deployments | P2 | Post-Trial |
| F8.10 | Cost monitoring and budget alerts | P1 | Billing Stage |
| F8.11 | Uptime monitoring and SLA tracking | P2 | Multi-Tenant Stage |

### F9: Data & Storage

| ID | Feature | Priority | Stage |
|----|---------|----------|-------|
| F9.1 | Vector database for embeddings (e.g., Qdrant, Pinecone, pgvector) | P0 | Trial |
| F9.2 | Relational DB for tenant config, backdrop metadata, usage tracking (PostgreSQL) | P0 | Trial |
| F9.3 | Object storage for backdrop images and composite outputs (S3/GCS/Azure Blob) | P0 | Trial |
| F9.4 | CDN for serving backdrop/composite images (Premium) | P1 | Billing Stage |
| F9.5 | Data backup and disaster recovery | P1 | Post-Trial |
| F9.6 | Data retention policies per tenant | P2 | Multi-Tenant Stage |

### F10: Future Extensions (Identified, Not Scoped)

| ID | Feature | Notes |
|----|---------|-------|
| F10.1 | Consumer-facing app — users upload their own room photos + select paintings | Major new product vertical |
| F10.2 | AR/3D preview — see painting on wall through phone camera | Mobile app + ARKit/ARCore |
| F10.3 | Style transfer — adjust painting colors to better match room | Generative AI |
| F10.4 | Recommendation engine — "People who liked this backdrop also liked..." | Collaborative filtering |
| F10.5 | Artist analytics — which backdrops/styles drive sales | Data pipeline |
| F10.6 | Auto-generate backdrops using generative AI | Diffusion models |
| F10.7 | E-commerce integration (Shopify, WooCommerce plugins) | Plugin architecture |
| F10.8 | White-label solution for client companies | Theming/branding |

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
  │  (sync API)  │  │  (sync API)  │  │                  │
  └──┬───┬──────┘  └──────┬───────┘  └───────┬──────────┘
     │   │                │                   │ enqueue
     │   │                │           ┌───────▼──────────┐
     │   │                │           │  Processing Queue │
     │   │                │           │  (per-image jobs) │
     │   │                │           └───────┬──────────┘
     │   │                │                   │ per image:
     │   │                │           ┌───────▼──────────┐
     │   │                │           │  Background       │
     │   │                │           │  Worker(s)        │
     │   │                │           │  ├─ CLIP embed    │
     │   │                │           │  ├─ LLM metadata  │
     │   │                │           │  └─ Placement det.│
     │   │                │           └──┬───┬────┬──────┘
     │   │                │              │   │    │
  ┌──▼───▼──┐  ┌─────────▼──┐  ┌────────▼───▼────▼────┐
  │pgvector  │  │Image       │  │PostgreSQL             │
  │(vectors) │  │Processing  │  │(metadata, tenants,    │
  │          │  │(Pillow/    │  │ categories, usage)    │
  └──────────┘  │OpenCV)     │  └───────────────────────┘
                └────────────┘
                      │
    ┌─────────────────┼──────────┐
    │                 │          │
┌───▼───────┐  ┌─────▼────┐  ┌─▼──────┐
│Object     │  │CDN       │  │LLM API │
│Storage    │  │(images)  │  │(GPT-4V/│
│(backdrops,│  └──────────┘  │Gemini) │
│composites)│                └────────┘
└───────────┘
```

### Key Design Decisions

1. **Monorepo, modular monolith initially** — Single FastAPI app with clear module boundaries (matching, compositing, backdrop_mgmt, auth, billing). Split into microservices only when scale demands it.

2. **Multi-tenancy via schema/row-level isolation** — Single PostgreSQL database with `tenant_id` on every table. Vector DB uses namespace/collection per tenant. Simple and cost-effective for early stage.

3. **CLIP for embeddings** — OpenAI CLIP (or open-source alternatives like SigLIP) generates 512/768-dim embeddings that capture visual semantics. Backdrops are pre-embedded on upload; paintings are embedded on-the-fly.

4. **Vector DB choice** — Start with **pgvector** (PostgreSQL extension) to minimize infrastructure. Migrate to Qdrant/Pinecone if performance requires it at scale.

5. **Compositing** — Use Pillow/OpenCV for image manipulation. Placement coordinates stored as metadata per backdrop. Auto-detection uses a segmentation model (SAM or similar) to find wall regions.

6. **Cloud-agnostic** — Use Terraform with provider-agnostic patterns. Containerized (Docker). Deploy to any cloud. Object storage abstracted behind an interface.

7. **Managed AI APIs first** — Use OpenAI/Google APIs for CLIP and LLM re-ranking. Abstract behind interface for future self-hosting.

---

## Implementation Stages

### Stage 1: Trial MVP
> Goal: Working product for first client (India-based painting company)

- [ ] **1.1 Project scaffolding** — Python project, FastAPI, Docker, CI/CD pipeline, linting, testing framework
- [ ] **1.2 Database setup** — PostgreSQL schema (tenants, backdrops, backdrop_metadata, placement_regions, match_history, upload_batches), pgvector extension
- [ ] **1.3 Backdrop Bulk Upload API** — Accept ZIP file, extract images, store in object storage, create DB records, return batch ID
- [ ] **1.4 Backdrop Processing Pipeline** — Background queue + workers that process each uploaded image:
  - Generate CLIP embedding → store in pgvector
  - Call vision LLM → extract metadata (room type, colors, style, mood, furniture, etc.) → store in PostgreSQL
  - (Optional) Auto-detect wall placement regions → store coordinates
- [ ] **1.5 Processing Status API** — Track upload batch progress (X of Y images processed, failures, etc.)
- [ ] **1.6 Backdrop Export API** — Download ZIP of all backdrops renamed to `{guid}.jpg` + JSON manifest with metadata
- [ ] **1.7 Backdrop Management API** — List backdrops (with AI-extracted metadata), view details, delete
- [ ] **1.8 Matching API** — Accept painting (direct image upload OR URL) → generate embedding → vector similarity search → return ranked backdrop IDs + scores + metadata (<5s)
- [ ] **1.9 API key authentication** — Simple API key per tenant, middleware validation
- [ ] **1.10 Basic Web UI** — Upload painting, see ranked backdrops; upload ZIP for backdrops; view processing status
- [ ] **1.11 Monitoring & Observability** — Structured logging, health checks, OpenTelemetry, basic metrics
- [ ] **1.12 Infrastructure as Code** — Terraform for cloud resources, Docker Compose for local dev
- [ ] **1.13 CI/CD Pipeline** — GitHub Actions for build, test, lint, deploy
- [ ] **1.14 Documentation** — API docs (Swagger), deployment guide, architecture docs

### Stage 2: Billing & Premium Features
> Goal: Charge the first client based on usage; introduce premium features

- [ ] **2.1 Usage tracking** — Count and log all API calls per tenant (match, composite, LLM re-rank)
- [ ] **2.2 LLM Re-ranking (Premium)** — Implement multimodal LLM re-ranking as opt-in premium feature
- [ ] **2.3 Compositing Engine (Premium)** — Generate composite images (painting on backdrop) as a paid feature
- [ ] **2.4 CDN-hosted backdrop URLs (Premium)** — Match response includes permanent public image URLs
- [ ] **2.5 Pricing model implementation** — Tiered plans, feature gating, usage quotas
- [ ] **2.6 Usage dashboard** — Tenant-facing usage stats and billing summary
- [ ] **2.7 Payment integration** — Razorpay (India), invoice generation
- [ ] **2.8 Cost monitoring** — Track AI API costs, set budget alerts

### Stage 3: Multi-Tenant Platform
> Goal: Onboard additional client companies

- [ ] **3.1 Tenant onboarding flow** — Self-service or admin-provisioned tenant creation
- [ ] **3.2 JWT/OAuth2 authentication** — Replace/augment API keys with proper auth
- [ ] **3.3 Tenant configuration portal** — Per-tenant settings (N results, features, limits)
- [ ] **3.4 Admin dashboard** — Manage tenants, view usage across tenants
- [ ] **3.5 Data isolation hardening** — Audit and strengthen tenant boundaries
- [ ] **3.6 SLA and uptime monitoring** — Per-tenant SLA tracking

### Stage 4: Consumer Application
> Goal: Public-facing app for end users

- [ ] **4.1 User-facing web/mobile app** — Users upload photos, browse paintings, see previews
- [ ] **4.2 User accounts and auth** — Social login, profile management
- [ ] **4.3 Stripe integration** — US market payment processing
- [ ] **4.4 US region deployment** — Multi-region infrastructure
- [ ] **4.5 AR/3D preview** — Camera-based wall preview (mobile)

### Stage 5: Platform Extensions
> Goal: Expand product capabilities

- [ ] **5.1 E-commerce integrations** — Shopify/WooCommerce plugins
- [ ] **5.2 Recommendation engine** — Collaborative filtering
- [ ] **5.3 Artist analytics** — Sales correlation with backdrop choices
- [ ] **5.4 Generative AI features** — Style transfer, auto-generated backdrops
- [ ] **5.5 White-label solution** — Theming/branding for enterprise clients

---

## Tech Stack (Trial Stage)

| Layer | Technology | Rationale |
|-------|-----------|-----------|
| **API Framework** | FastAPI (Python 3.11+) | Async, fast, auto-docs, ML ecosystem |
| **Database** | PostgreSQL 16 + pgvector | Relational + vector search in one DB |
| **Task Queue** | Celery + Redis (or cloud-native: SQS/Cloud Tasks) | Background processing for backdrop ingestion pipeline |
| **Object Storage** | Cloud-agnostic (S3/GCS/Azure Blob via `boto3` or abstraction) | Backdrop and composite image storage |
| **Embedding Model** | CLIP (via OpenAI API or `open_clip` self-hosted) | Multimodal embeddings for images |
| **LLM (Metadata + Premium)** | OpenAI GPT-4 Vision / Google Gemini Vision | Metadata extraction + re-ranking |
| **Image Processing** | Pillow + OpenCV | Compositing, resizing, perspective |
| **Web UI** | React or simple HTML/HTMX | Basic demo interface |
| **Containerization** | Docker | Portable deployment |
| **Orchestration** | Docker Compose (dev), K8s or Cloud Run (prod) | Scaling |
| **IaC** | Terraform | Cloud-agnostic infra provisioning |
| **CI/CD** | GitHub Actions | Build, test, deploy pipeline |
| **Monitoring** | OpenTelemetry + Prometheus + Grafana (or cloud-native) | Observability |
| **Logging** | Structured JSON logs → cloud logging service | Searchable logs |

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
| Data isolation | Complete tenant isolation (row-level + namespace) |
| Security | HTTPS, API key rotation, input validation, image validation |
| Region | India (initial), US (future) |

---

## Open Questions / Risks

1. **CLIP embedding quality** — Need to validate that CLIP embeddings capture "aesthetic compatibility" well enough for painting-backdrop matching. May need fine-tuning or a custom model.
2. **Auto-detection accuracy** — Wall area auto-detection may not work well for all backdrop types (cluttered rooms, unusual angles). Need fallback to manual placement.
3. **Compositing realism** — Perspective correction and lighting matching are hard problems. May need to start simple (flat overlay) and improve iteratively.
4. **Cost at scale** — LLM re-ranking costs could be significant at millions of paintings. Need to monitor and optimize.
5. **Latency budget** — 5s for matching means ~1s for embedding generation + ~1s for vector search + 3s buffer. Tight if using remote APIs.

---

## Directory Structure (Planned)

```
imgmatch/
├── src/
│   ├── api/                    # FastAPI routes
│   │   ├── v1/
│   │   │   ├── match.py        # Matching endpoints
│   │   │   ├── composite.py    # Compositing endpoints
│   │   │   ├── backdrops.py    # Backdrop upload (ZIP/single) + CRUD
│   │   │   ├── upload_status.py # Processing batch status
│   │   │   └── health.py       # Health checks
│   │   └── deps.py             # Shared dependencies
│   ├── core/
│   │   ├── config.py           # Settings/configuration
│   │   ├── security.py         # Auth middleware
│   │   └── tenant.py           # Multi-tenancy context
│   ├── pipeline/               # Backdrop processing pipeline
│   │   ├── tasks.py            # Celery task definitions
│   │   ├── worker.py           # Worker entry point
│   │   ├── metadata_extractor.py  # Vision LLM metadata extraction
│   │   └── prompts.py          # LLM prompt templates for metadata extraction
│   ├── matching/
│   │   ├── embeddings.py       # CLIP embedding generation
│   │   ├── similarity.py       # Vector similarity search
│   │   └── reranker.py         # LLM re-ranking (premium)
│   ├── compositing/
│   │   ├── compositor.py       # Image compositing logic
│   │   ├── placement.py        # Auto-detect placement regions
│   │   └── transforms.py       # Perspective/scaling transforms
│   ├── storage/
│   │   ├── object_store.py     # Object storage abstraction
│   │   └── image_utils.py      # Image download/processing
│   ├── models/                 # SQLAlchemy/Pydantic models
│   │   ├── db.py               # Database models
│   │   └── schemas.py          # API schemas
│   ├── db/
│   │   ├── session.py          # DB session management
│   │   └── migrations/         # Alembic migrations
│   └── main.py                 # FastAPI app entry point
├── ui/                         # Basic web UI
├── tests/
├── infra/                      # Terraform configs
├── .github/workflows/          # CI/CD
├── docker-compose.yml          # API + Worker + PostgreSQL + Redis
├── Dockerfile
├── pyproject.toml
└── README.md
```
