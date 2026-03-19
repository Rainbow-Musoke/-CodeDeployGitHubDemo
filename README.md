# Omni-Construction Orchestrator
### AI-Powered, Professional-First Construction Management System for Uganda

> **Target:** Cut construction time by 50% by eliminating fragmented communication and linear delays.

---

## Architecture Overview

```
┌──────────────────────────────────────────────────────────────────┐
│                    BIM DATA LAKE (Central Hub)                    │
│                                                                   │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────┐  ┌────────┐ │
│  │  Generative  │  │  Validation  │  │  Live-BoQ  │  │Temporal│ │
│  │Intent Agent  │  │    Agent     │  │   Agent    │  │ Engine │ │
│  │ (Architect)  │  │ (Engineer)   │  │   (QS)     │  │(Foreman│ │
│  └─────────────┘  └──────────────┘  └────────────┘  └────────┘ │
│                                                                   │
│              n8n AUTOMATION FLYWHEEL (Nervous System)             │
│    Trigger → Validate → Cost → Schedule → Notify → Log           │
└──────────────────────────────────────────────────────────────────┘
```

---

## The Five Professional Nodes

| Role | AI Agent Complement | Registration |
|---|---|---|
| **Architect** | Generative Intent Agent | AAU (Architects Assoc. Uganda) |
| **Structural Engineer** | Validation Agent | UIE (Uganda Institution of Engineers) |
| **Quantity Surveyor** | Live-BoQ Agent | AIQS-Uganda Chapter |
| **Foreman** | Temporal Engine (4D) | NCTPE |
| **Owner/Contractor** | Insight Dashboard | — |

---

## Ground-First Geotechnical Logic

The soil is assessed **before** the architect draws a single line:

| Soil Type | Foundation Lock | Cost Multiplier | Special Measures |
|---|---|---|---|
| Swampy / Soft Clay | Piled Raft | 3.2× | Dewatering + Pile Driving |
| Rocky Terrain | Pad Footings | 1.6× | Rock Breaking |
| Stiff Clay / Murram | Strip Foundation | **1.0× (baseline)** | None |
| Expansive Black Cotton | Raft Slab | 2.4× | Lime Stabilisation |
| Loose Sand | Raft Slab | 2.1× | Compaction + Dewatering |
| Laterite | Strip Foundation | 1.05× | None |

---

## Quick Start

### 1. Run with Docker Compose
```bash
cp .env.example .env
# Fill in Telegram chat IDs, OpenWeatherMap key
docker-compose up
```
- API: http://localhost:8000/docs
- n8n: http://localhost:5678 (admin / orchestrator2025)
- Dashboard: http://localhost:3000

### 2. Run API only (development)
```bash
pip install -r requirements.txt
uvicorn backend.main:app --reload
```

### 3. Run Tests
```bash
pytest tests/ -v
```
All 16 tests pass covering: soil classification, foundation validation, BoQ engine, and 4D scheduler.

---

## n8n Automation Workflows

Import from `n8n/workflows/`:

| Workflow | Purpose |
|---|---|
| `main_orchestrator.json` | **Main Flywheel** — design intent → validate → BoQ → schedule → notify |
| `price_update_trigger.json` | Daily material price fetch → Zero-Wait BoQ revision |
| `foreman_daily_brief.json` | 06:00 EAT daily task push with weather-adaptive filtering |

---

## API Endpoints

| Method | Endpoint | Node |
|---|---|---|
| `POST` | `/api/geotechnical/analyse` | Ground-First |
| `POST` | `/api/geotechnical/validate-foundation` | Structural Validator |
| `POST` | `/api/boq/generate` | QS Live-BoQ Agent |
| `POST` | `/api/boq/bulk-price-update` | Zero-Wait Revision |
| `POST` | `/api/schedule/generate` | Temporal Engine |
| `GET` | `/api/schedule/daily-brief` | Foreman Task Push |
| `POST` | `/api/compliance/assess` | UNBC2019 Compliance |
| `POST` | `/api/professionals/register` | Professional Portal |
| `POST` | `/api/professionals/validate` | AAU/UIE Verification |

---

## Compliance

All outputs reference the **Uganda National Building Code 2019 (UNBC2019)**:
- Geotechnical: S4.x clauses
- Structural: S3.x clauses
- Environmental: NEMA clearance thresholds
- Planning: Setback requirements

---

## Implementation Roadmap

- [x] **Phase 1** — Professional Portal (AAU/UIE/AIQS verification)
- [x] **Phase 2** — Ground-First geotechnical logic
- [x] **Phase 3** — Structural & Soil validation engine
- [x] **Phase 4** — Live BoQ generation with Uganda market rates
- [x] **Phase 5** — 4D Temporal schedule with weather adaptation
- [x] **Phase 6** — n8n Automation Flywheel (3 workflows)
- [x] **Phase 7** — UNBC2019 compliance engine
- [ ] **Phase 8** — Intent-to-BIM (Hypar/Three.js integration)
- [ ] **Phase 9** — Predictive logistics & supplier ordering
- [ ] **Phase 10** — Mobile Foreman app (React Native)
