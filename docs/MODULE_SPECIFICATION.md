# SmartCanteen AI — Module Specification & Dependency Matrix

**Document Version:** `1.0.0` (Phase 1 Baseline)

---

## 1. Module Taxonomy Overview

SmartCanteen AI is organized into six cohesive domains mirroring the repository structure:

| Domain | Prefix | Location | Responsibility |
|---|---|---|---|
| **Backend Core & Domain** | `BE-MOD-*` | `backend/app/` | HTTP API, auth/RBAC, business services, persistence |
| **Database Layer** | `DB-MOD-*` | `backend/app/models/`, `migrations/` | Relational schema, constraints, seeding, integrity |
| **AI Intelligence Modules** | `AI-MOD-*` | `backend/app/ai/modules/`, `ml/` | 6 specialized analytical & conversational intelligence modules |
| **Agent Platform** | `AGT-MOD-*` | `backend/app/ai/orchestrator/`, `tools/`, `scheduler/` | Orchestrator, tool registry, safety gates, scheduler, events |
| **Frontend Modules** | `FE-MOD-*` | `frontend/src/` | Student Portal, Admin Portal, Shared UI & FRESH INTELLIGENCE tokens |
| **Testing & Quality** | `QA-MOD-*` | `backend/tests/`, `frontend/tests/` | Pytest unit/integration/AI suites & Playwright E2E specs |

---

## 2. Backend Modules (`backend/app/`)

| ID | Module Name | Folder / Files | Key Responsibilities | Depends On |
|---|---|---|---|---|
| `BE-MOD-01` | Core Config & Infrastructure | `core/config.py`, `database.py`, `logging.py` | Load `.env`, configure SQLite WAL/FK engine, session dependency, error handlers | — |
| `BE-MOD-02` | Security & RBAC | `core/security.py`, `core/deps.py` | bcrypt hashing, PyJWT issue/verify, `get_current_user`, `require_student`, `require_admin` | `BE-MOD-01`, `DB-MOD-01` |
| `BE-MOD-03` | Auth & Profile Service | `routers/auth.py`, `services/auth_service.py` | Student registration, login, token inspection, profile updates, auth audit logs | `BE-MOD-02`, `DB-MOD-01` |
| `BE-MOD-04` | Menu & Category Service | `routers/menu.py`, `services/menu_service.py` | Public browsing/filters/search, admin CRUD, availability toggle, rating aggregation | `BE-MOD-02`, `DB-MOD-01` |
| `BE-MOD-05` | Recipe (BOM) Service | `routers/recipes.py`, `services/recipe_service.py` | Link menu items to ingredients, compute unit cost, margin & max producible servings | `BE-MOD-04`, `BE-MOD-08` |
| `BE-MOD-06` | Cart & Pickup Slot Service | `routers/cart.py`, `slots.py`, `services/cart_service.py`, `slot_service.py` | Server-backed cart validation, slot capacity checks, admin slot management | `BE-MOD-04`, `BE-MOD-05`, `BE-MOD-08` |
| `BE-MOD-07` | Order & Fulfillment Service | `routers/orders.py`, `services/order_service.py` | Atomic checkout, order state machine, status history, authorized cancellation, reorder | `BE-MOD-05`, `BE-MOD-06`, `BE-MOD-08`, `BE-MOD-11`, `AGT-MOD-04` |
| `BE-MOD-08` | Inventory & Ledger Service | `routers/inventory.py`, `services/inventory_service.py` | Ingredient CRUD, stock adjustments, restocks, expiry checks, immutable ledger | `BE-MOD-02`, `DB-MOD-01`, `AGT-MOD-04` |
| `BE-MOD-09` | Food Preparation Service | `routers/preparation.py`, `services/preparation_service.py` | Batch planning, start/completion tracking, remaining portion counts | `BE-MOD-04`, `BE-MOD-05`, `BE-MOD-08` |
| `BE-MOD-10` | Wastage Tracking Service | `routers/wastage.py`, `services/wastage_service.py` | Log spoilage/over-prep/expired losses, auto-costing, reason breakdowns | `BE-MOD-04`, `BE-MOD-08`, `BE-MOD-09`, `AGT-MOD-04` |
| `BE-MOD-11` | Feedback & Notifications | `routers/feedback.py`, `notifications.py`, `services/*` | Order ratings, comments, unread counters, mark-read, operational alerts | `BE-MOD-02`, `DB-MOD-01` |
| `BE-MOD-12` | Analytics & Reports | `routers/reports.py`, `services/report_service.py` | Live KPI aggregations, revenue/peak/waste/forecast charts, CSV exports | `BE-MOD-07`, `BE-MOD-08`, `BE-MOD-10`, `AI-MOD-01` |
| `BE-MOD-13` | System Settings & Audit | `routers/settings.py`, `services/settings_service.py` | Editable thresholds, operating hours, scheduler & LLM toggles, audit viewer | `BE-MOD-02`, `DB-MOD-01` |
| `BE-MOD-14` | Agent Gateway Router | `routers/agent.py` | Student assistant endpoint, admin console, recommendation approve/reject, job monitor | `AGT-MOD-01`, `AGT-MOD-03`, `BE-MOD-02` |

---

## 3. Database Module (`backend/app/models/`, `migrations/`)

| ID | Module | Responsibility |
|---|---|---|
| `DB-MOD-01` | ORM Entity Models | 24 normalized SQLAlchemy 2.x models with explicit foreign keys, check constraints, enums, and indexes (see [DATABASE_PLAN.md](./DATABASE_PLAN.md)) |
| `DB-MOD-02` | Schema Initialization & Seeding | Safe table creation/migrations and idempotent realistic multi-week seed data script (`scripts/seed_db.py`) |

---

## 4. The 6 AI Intelligence Modules (`backend/app/ai/modules/` & `ml/`)

| ID | AI Module | Core Inputs | Algorithms / Logic | Outputs & Side Effects |
|---|---|---|---|---|
| `AI-MOD-01` | **Demand Prediction** | Historical `order_items`, `orders`, `pickup_slots`, `menu_items`, `system_settings` | Feature engineering (day-of-week, meal window, rolling 7/14-day mean, price, category) with **Scikit-learn** regressor (e.g., `RandomForestRegressor` / `GradientBoostingRegressor`) + moving-average fallback for sparse items; tracks MAE/RMSE | Rows in `demand_forecasts`, forecast confidence, evaluation summary |
| `AI-MOD-02` | **Inventory Intelligence** | `inventory_items`, `recipes`, `demand_forecasts`, `inventory_transactions` | Computes forecast-adjusted days-of-cover, reorder shortfall, and expiry horizon risk (`<= 3 days` urgent) | Low-stock / near-expiry alerts + staged restock proposals in `ai_recommendations` |
| `AI-MOD-03` | **Food Preparation Intelligence** | `demand_forecasts`, `preparation_batches`, `wastage_logs`, `system_settings` | `recommended_qty = ceil(forecast * (1 + safety_buffer) - remaining_portions - waste_correction)` capped by available recipe ingredients | Preparation batch proposals staged for `ADMIN` approval |
| `AI-MOD-04` | **Order Management Intelligence** | Active `orders`, `order_status_history`, `pickup_slots`, delay threshold settings | Detects SLA breaches per status, calculates live queue wait-time estimate, flags near-full/overloaded slots | Operational alerts & student/admin delay notifications |
| `AI-MOD-05` | **Food Waste Reduction** | `wastage_logs`, `preparation_batches`, `inventory_items`, `menu_items` | Calculates waste ratio (`wasted / prepared`), cost loss trends by reason/item, identifies near-expiry ingredients to highlight in Student menu promos | Daily waste insights, batch-reduction proposals, near-expiry promo suggestions |
| `AI-MOD-06` | **Customer AI Assistant** | Student natural-language message, `user_id`, live `menu_items`, `feedback`, `orders` (caller only) | Intent parsing (budget, dietary, allergens, fast pickup, popular items, my order status) + registered `READ_ONLY` tools + optional LLM phrasing with deterministic fallback | Grounded conversational reply + suggested menu item IDs + logged `agent_messages` |

---

## 5. Agent Platform Modules (`backend/app/ai/`)

| ID | Module | Location | Responsibility | Depends On |
|---|---|---|---|---|
| `AGT-MOD-01` | Central Orchestrator | `ai/orchestrator/manager.py`, `llm_adapter.py`, `fallback_planner.py` | **SmartCanteen Intelligent Manager**: manages run lifecycle, invokes LLM or deterministic planner, coordinates tool calls, executes post-action verification, persists runs & messages | `AGT-MOD-02`, `BE-MOD-13` |
| `AGT-MOD-02` | Tool Registry & Safety Gate | `ai/tools/registry.py`, `read_tools.py`, `advisory_tools.py`, `action_tools.py` | Formal registry with Pydantic input schemas, `safety_level` enforcement (`READ_ONLY`, `ADVISORY_WRITE`, `APPROVAL_REQUIRED`), verification callbacks | `AI-MOD-01..06`, `BE-MOD-04..11` |
| `AGT-MOD-03` | Singleton Background Scheduler | `ai/scheduler/scheduler.py`, `jobs.py` | Lifespan-managed single instance running 6 idempotent jobs tracked in `scheduler_job_runs` | `AGT-MOD-01`, `BE-MOD-13` |
| `AGT-MOD-04` | Event Trigger Dispatcher | `ai/scheduler/events.py` | Reacts safely to committed domain events (`ORDER_CREATED`, `ORDER_STATUS_CHANGED`, `INVENTORY_ADJUSTED`, `WASTAGE_LOGGED`) | `AGT-MOD-01` |

---

## 6. Frontend Modules (`frontend/src/`)

| ID | Module | Location | Responsibilities |
|---|---|---|---|
| `FE-MOD-01` | Design System & Theme | `styles/`, `components/ui/`, `components/shared/` | FRESH INTELLIGENCE tokens, Tailwind config, shadcn/ui primitives, Skeleton/Empty/Error/Toast components |
| `FE-MOD-02` | API Client & State | `services/`, `hooks/`, `context/`, `types/` | Fetch/Axios wrapper with JWT injection & 401 handler, TanStack Query hooks, `AuthContext`, `CartContext`, TS interfaces |
| `FE-MOD-03` | Auth & Route Guards | `pages/auth/`, `App.tsx` | Login, Student Register, `ProtectedRoute` enforcing `STUDENT` / `ADMIN` isolation |
| `FE-MOD-04` | Student Portal | `layouts/StudentLayout.tsx`, `pages/student/`, `components/student/` | Dashboard, Menu Browse & Detail, Cart Drawer/Page, Checkout & Pickup Slots, Live Order Tracking, History & Reorder, Feedback, Notifications, AI Food Assistant |
| `FE-MOD-05` | Admin Operations Portal | `layouts/AdminLayout.tsx`, `pages/admin/`, `components/admin/`, `components/charts/` | Dashboard KPIs, Menu CRUD, Recipe Builder, Inventory & Ledger, Order Queue, Preparation Batches, Wastage Logs, Reports & CSV Export, System Settings |
| `FE-MOD-06` | Admin AI Governance Console | `pages/admin/RecommendationsPage.tsx`, `AgentMonitorPage.tsx` | Approval/Rejection queue with evidence & diff, agent run trace viewer, tool-call inspector, scheduler health & safe manual run trigger |

---

## 7. Testing & Quality Assurance Modules

| ID | Module | Location | Scope |
|---|---|---|---|
| `QA-MOD-01` | Backend Unit Tests | `backend/tests/unit/` | Password hashing, JWT, order state machine, recipe cost math, cart validation, permission guards |
| `QA-MOD-02` | API Integration Tests | `backend/tests/integration/` | Auth/RBAC enforcement, full student checkout transaction, slot capacity locking, admin CRUD, CSV report generation, approval execution |
| `QA-MOD-03` | AI & Agent Safety Tests | `backend/tests/ai/` | Forecast pipeline accuracy vs. baseline, deterministic fallback planner, tool safety gates (ensuring `APPROVAL_REQUIRED` never auto-mutates), paid-order cancellation block, scheduler singleton & idempotency |
| `QA-MOD-04` | End-to-End Browser Tests | `frontend/tests/e2e/` | Playwright specs covering Student register → browse → cart → pickup slot → checkout → track → assistant, and Admin login → dashboard → menu/order/wastage → AI approve → monitor |

---

## 8. High-Level Dependency Matrix

```mermaid
flowchart LR
    FE["Frontend (FE-MOD-01..06)"] --> GW["API Routers (BE-MOD-03..14)"]
    GW --> SVC["Domain Services (BE-MOD-04..13)"]
    GW --> AGT["Agent Platform (AGT-MOD-01..04)"]
    AGT --> AI["6 AI Modules (AI-MOD-01..06)"]
    AI --> SVC
    SVC --> EVT["Event Hooks (AGT-MOD-04)"]
    EVT -.-> AGT
    SVC --> DB["Database (DB-MOD-01..02)"]
    AI --> DB
    AGT --> DB
    SEC["Core & Security (BE-MOD-01..02)"] --> GW
    SEC --> SVC
```

**Acyclic Boundary Rule:**
- `routers` → `services` → `models` (never reverse).
- `services` communicate with the agent only through the decoupled `EventDispatcher` (`AGT-MOD-04`), never importing `orchestrator` directly — eliminating circular imports.
- `frontend` communicates with `backend` exclusively through typed `/api/v1` JSON contracts.

---

## 9. Planned Documentation Artifacts

- `docs/PROJECT_OVERVIEW.md` — Vision, objectives, scope, roles, design system, roadmap
- `docs/SRS.md` — Functional, non-functional, AI, agent safety & traceability matrix
- `docs/SYSTEM_ARCHITECTURE.md` — Layered architecture, agent loop, scheduler, security ADRs
- `docs/MODULE_SPECIFICATION.md` — This document (modules & dependencies)
- `docs/API_PLAN.md` — Complete REST endpoint catalog & standard response envelopes
- `docs/DATABASE_PLAN.md` — Normalized ER diagram, 24-table schema, constraints & indexes
- `DEVELOPMENT_STATUS.md` — Living phase tracker updated after every phase
- `README.md` — Project overview, setup instructions & verification guide
