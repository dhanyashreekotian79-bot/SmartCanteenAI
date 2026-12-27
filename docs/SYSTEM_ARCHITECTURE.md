# SmartCanteen AI — System Architecture

**Document Version:** `1.0.0` (Phase 1 Baseline)  
**Architectural Style:** Layered Modular Monolith with Embedded Tool-Executing AI Agent & Singleton Scheduler

---

## 1. Architectural Overview

SmartCanteen AI follows a clean **three-tier modular monolith** architecture optimized for reliability, transactional integrity, local academic reproducibility, and zero infrastructure bloat. Rather than fragmenting into premature microservices, all domain logic, machine-learning pipelines, the **SmartCanteen Intelligent Manager** orchestrator, and the background scheduler run cohesively inside the FastAPI backend while maintaining strict internal module boundaries.

```mermaid
flowchart TB
    subgraph Client["Frontend Layer (React + TypeScript + Vite)"]
        STU["Student Portal (Warm Cream UI)"]
        ADM["Admin Portal (Deep Forest Command UI)"]
        TQ["TanStack Query + Typed API Client"]
        STU --> TQ
        ADM --> TQ
    end

    subgraph API["Backend HTTP Layer (FastAPI /api/v1)"]
        MW["CORS + Error Handler + Request Logging"]
        AUTH["JWT Auth & RBAC Dependencies"]
        RTR["REST Routers (Student, Admin, Auth, AI, Reports)"]
        MW --> AUTH --> RTR
    end

    subgraph Core["Application & Domain Layer"]
        SVC["Transactional Business Services"]
        EVT["Internal Domain Event Dispatcher"]
        REPO["Repositories / SQLAlchemy 2.x ORM"]
        RTR --> SVC
        SVC --> REPO
        SVC --> EVT
    end

    subgraph AI["SmartCanteen Intelligent Manager (AI Subsystem)"]
        ORCH["Central Agent Orchestrator"]
        LLM["Optional LLM Adapter + Deterministic Fallback"]
        TOOLS["Registered Python Tool Registry (Safety-Tagged)"]
        MODS["6 AI Modules (Demand, Inventory, Prep, Orders, Waste, Assistant)"]
        ML["Scikit-learn / Pandas / NumPy Pipelines"]
        SCHED["Singleton Background Scheduler"]

        SCHED -->|"Scheduled jobs"| ORCH
        EVT -->|"Order / Stock events"| ORCH
        RTR -->|"Chat / Admin commands"| ORCH
        ORCH --> LLM
        ORCH --> TOOLS
        TOOLS --> MODS
        MODS --> ML
        TOOLS --> SVC
        TOOLS --> REPO
    end

    subgraph Data["Persistence Layer"]
        DB[("SQLite (WAL + Foreign Keys ON)")]
        ART["Serialized ML Artifacts (data/models/)"]
    end

    TQ -->|"HTTPS/JSON + Bearer JWT"| MW
    REPO --> DB
    ML --> ART
```

---

## 2. Layered Backend Architecture

Every HTTP request flows strictly downward through well-defined layers:

1. **Router Layer (`backend/app/routers/`):** Declares URL paths, HTTP verbs, dependency-injected auth/RBAC guards, Pydantic request/response schemas, and HTTP status codes. Contains **zero** SQL queries or business rules.
2. **Service Layer (`backend/app/services/`):** Owns business logic, state-machine validation, atomic transaction boundaries (`commit` / `rollback`), cross-entity orchestration (e.g., checkout deducting recipe inventory and updating pickup slot capacity), and emits internal domain events.
3. **Repository / Data Layer (`backend/app/repositories/` & `models/`):** Encapsulates SQLAlchemy 2.x queries, pagination, filtering, and ORM entity definitions.
4. **Core Infrastructure (`backend/app/core/`):** Environment configuration (`pydantic-settings`), SQLite engine initialization with `PRAGMA foreign_keys=ON` and `PRAGMA journal_mode=WAL`, bcrypt hashing, PyJWT token creation/verification, and structured logging.

---

## 3. Frontend Architecture (`FRESH INTELLIGENCE`)

The React SPA serves two visually distinct portals inside one unified TypeScript codebase:

| Aspect | Student Portal (`StudentLayout`) | Admin Portal (`AdminLayout`) |
|---|---|---|
| **Primary Canvas** | Warm Cream (`#F5F1E7`) | Soft White (`#FFFFFF`) cards on subtle neutral surface |
| **Navigation Chrome** | Clean top editorial header + mobile bottom nav | Deep Forest Green (`#173D30`) fixed collapsible sidebar |
| **Accent Usage** | Sage Green (`#6E9D72`) & Harvest Amber (`#E9A45B`) pills | Harvest Amber (`#E9A45B`) operational alerts, Sage KPIs |
| **Motion** | Smooth card reveals, cart drawer transitions (Framer Motion) | Crisp, low-distraction state/tab/chart transitions |
| **Data Fetching** | TanStack Query with smart invalidation on order/cart mutations | TanStack Query with periodic refresh on live order queue & agent runs |

**Routing & Protection:**
- Public routes: `/login`, `/register`.
- `ProtectedRoute(roles=["STUDENT"])`: `/student/*` (dashboard, menu, cart, checkout, orders, history, feedback, notifications, assistant).
- `ProtectedRoute(roles=["ADMIN"])`: `/admin/*` (dashboard, menu, recipes, inventory, orders, preparation, wastage, reports, ai-recommendations, agent-monitor, settings).
- Unauthorized roles redirect cleanly to their own portal home with a toast notification; expired tokens redirect to `/login`.

**Mandatory UI State Contract:**
Every data-driven component explicitly handles four states:
1. `loading` — Branded skeleton placeholders matching layout geometry.
2. `empty` — Helpful editorial illustration/icon and primary next action.
3. `success` — Crisp live data with confirmation toasts for mutations.
4. `error` — Actionable human-readable message with retry button.

---

## 4. SmartCanteen Intelligent Manager — Agent Architecture

The **SmartCanteen Intelligent Manager** is an actual tool-executing agent embedded in the backend, **not** a passive prompt wrapper.

### 4.1 Execution Loop (Plan → Act → Verify → Record)

```mermaid
sequenceDiagram
    participant SRC as Trigger (Chat / Event / Scheduler)
    participant ORCH as Agent Orchestrator
    participant PLN as Planner (LLM or Deterministic)
    participant REG as Tool Registry & Safety Gate
    participant DB as SQLite Database
    participant ADM as Admin Approval Queue

    SRC->>ORCH: Submit request + context + actor
    ORCH->>DB: Create agent_runs record (RUNNING)
    ORCH->>PLN: Determine required tools & arguments
    PLN-->>ORCH: Structured tool call plan
    loop For each planned tool
        ORCH->>REG: Validate Pydantic args & safety_level
        alt safety_level is READ_ONLY or ADVISORY_WRITE
            REG->>DB: Execute Python tool function
            REG->>DB: Run post-execution verification check
            REG-->>ORCH: Tool result + VERIFIED/FAILED
            ORCH->>DB: Persist agent_tool_calls row
        else safety_level is APPROVAL_REQUIRED
            REG->>DB: Create ai_recommendations (PENDING_APPROVAL)
            REG->>DB: Emit ADMIN notification
            REG-->>ORCH: Staged proposal ID (not mutated)
            ORCH->>DB: Persist agent_tool_calls row (STAGED)
        end
    end
    ORCH->>DB: Complete agent_runs with summary & rationale
    ORCH-->>SRC: Structured response + citations + staged proposals
    Note over ADM,DB: Later, ADMIN explicitly clicks Approve
    ADM->>ORCH: Approve recommendation_id
    ORCH->>DB: Re-validate preconditions, execute mutation in transaction, verify result, mark EXECUTED
```

### 4.2 Tool Safety Classification

| Safety Class | Autonomous Allowed? | Examples | Governance |
|---|---|---|---|
| `READ_ONLY` | Yes (Student Assistant scopes strictly to public menu + caller's own orders) | `get_menu_items`, `get_order_status`, `get_low_stock_items`, `get_delayed_orders`, `get_wastage_summary`, `get_demand_forecast` | Logged in `agent_tool_calls` |
| `ADVISORY_WRITE` | Yes (safe, reversible analytical/alert writes) | `save_demand_forecast`, `create_operational_alert`, `stage_recommendation`, `notify_admins` | Verified after insert, logged |
| `APPROVAL_REQUIRED` | **No** (always staged as proposal) | `commit_preparation_batch`, `adjust_inventory_stock`, `create_restock_action`, `update_menu_availability`, `cancel_order` | Requires explicit `ADMIN` approval; re-checked & verified on execution |

### 4.3 Dual-Mode Planning (Optional LLM + Deterministic Fallback)
- **LLM Mode (Optional):** Activated only when `LLM_PROVIDER` and `LLM_API_KEY` are configured in backend `.env`. Receives registered tool schemas and strictly returns structured tool calls.
- **Deterministic Mode (Default / Automatic Fallback):** Intent classification + parameterized rule planner maps student queries (budget, dietary tags, allergens, ratings, order tracking) and admin operational commands/scheduled tasks directly to exact Python tools. Guarantees **100% offline functionality** and deterministic testability.

---

## 5. Singleton Background Scheduler & Event Triggers

### 5.1 Singleton Guarantee
- Managed strictly inside FastAPI's `lifespan` context manager (`app/main.py`).
- Guarded by a module-level lock + active-instance flag so only **one** scheduler instance starts per process.
- Disabled automatically during isolated unit tests via `ENABLE_SCHEDULER=false` in test config, and explicitly tested in dedicated scheduler tests.
- Uses an idempotency table (`scheduler_job_runs`) keyed by `(job_name, window_key)` (e.g., `job_daily_demand_analysis` + `2026-12-27`), preventing duplicate alerts, forecasts, or recommendations if triggered repeatedly or after a restart.

### 5.2 Scheduled Autonomous Jobs

| Job Name | Cadence | Window Key | Actions Performed (Safe / Staged) |
|---|---|---|---|
| `job_daily_demand_analysis` | Daily (default `05:30`) | `YYYY-MM-DD` | Runs `AI-MOD-01` forecast for all active menu items across today's & tomorrow's meal windows; stores predictions & metrics. |
| `job_periodic_low_stock_check` | Every 30 min (operating hours) | `YYYY-MM-DDTHH:MM` (30m bucket) | Runs `AI-MOD-02` comparing stock + near-expiry + forecasted demand; creates alerts & stages restock proposals. |
| `job_pending_order_delay_monitor` | Every 5 min (operating hours) | `YYYY-MM-DDTHH:MM` (5m bucket) | Runs `AI-MOD-04` detecting overdue `PENDING`/`CONFIRMED`/`PREPARING` orders & crowded slots; emits alerts. |
| `job_daily_wastage_analysis` | Daily (default `21:00`) | `YYYY-MM-DD` | Runs `AI-MOD-05` analyzing daily spoilage/over-prep loss; creates summary alerts & waste-reduction proposals. |
| `job_preparation_recommendations` | Pre-service windows (e.g., `07:00`, `11:00`, `17:00`) | `YYYY-MM-DD:<WINDOW>` | Runs `AI-MOD-03` generating recommended batch quantities; stages `APPROVAL_REQUIRED` prep proposals. |
| `job_restocking_suggestions` | Daily (default `06:15`) | `YYYY-MM-DD` | Consolidates low-stock & forecast-driven ingredient shortages into grouped restock recommendations. |

### 5.3 Event-Triggered Executions
Lightweight internal hooks dispatch non-blocking agent checks after committed database transactions:
- `ORDER_CREATED` → Checks pickup slot saturation and ingredient low-stock crossing.
- `ORDER_STATUS_CHANGED` → Clears/updates delay alerts when orders advance or complete.
- `INVENTORY_ADJUSTED` → Checks reorder threshold breaches and expiry risk.
- `WASTAGE_LOGGED` → Checks daily wastage threshold alert; triggers chronic over-prep analysis.

---

## 6. Security & Data Integrity Architecture

- **Authentication:** `bcrypt` password hashing (per-user salt, cost >= 12) + `HS256` JWT signed with backend-only `JWT_SECRET_KEY`.
- **Authorization (RBAC + Ownership):** FastAPI dependencies `get_current_user`, `require_student`, and `require_admin`. Student endpoints always filter records by `user_id == current_user.id`.
- **Privilege Escalation Prevention:** Public registration schema omits `role` and forces `UserRole.STUDENT`. Admin accounts are created only via controlled seed/CLI provisioning.
- **Transactional Integrity:** Order placement, stock adjustment, batch reconciliation, wastage deduction, and AI recommendation approval execute inside explicit SQLAlchemy transactions with rollback on any exception.
- **Order State Machine:**

```mermaid
stateDiagram-v2
    [*] --> PENDING: Student checkout
    PENDING --> CONFIRMED: Admin accepts
    CONFIRMED --> PREPARING: Kitchen starts
    PREPARING --> READY: Ready for pickup
    READY --> COMPLETED: Student picks up
    PENDING --> CANCELLED: Student or Admin (authorized)
    CONFIRMED --> CANCELLED: Admin only (restores stock)
    COMPLETED --> [*]
    CANCELLED --> [*]
```

- **Paid Order Safety:** An order with `payment_status = "PAID"` can **never** be cancelled autonomously by the AI agent; only an authorized `ADMIN` action with a reason logged in `order_status_history` and `audit_logs` can execute it.

---

## 7. Deployment & Runtime Topology (Local / SEPM Demo)

```text
Developer / Evaluator Machine
├── Backend Server:  http://localhost:8000  (uvicorn app.main:app, single worker)
│   ├── OpenAPI Docs: /docs
│   ├── SQLite DB:    backend/data/smartcanteen.db  (configured via DATABASE_URL)
│   └── Scheduler:    Runs automatically inside FastAPI lifespan (1 instance)
└── Frontend Server: http://localhost:5173  (Vite dev server or preview build)
    └── Env config:   VITE_API_BASE_URL=http://localhost:8000/api/v1
```

*No external paid services, Docker cluster, Redis, or cloud API keys are required to run or evaluate SmartCanteen AI end-to-end.*

---

## 8. Key Architecture Decisions (ADRs)

| ADR | Decision | Rationale |
|---|---|---|
| **ADR-01** | Modular Monolith over Microservices | Eliminates distributed transaction complexity, simplifies local setup for an individual SEPM project, preserves strict module separation. |
| **ADR-02** | SQLite (WAL) + SQLAlchemy 2.x | Zero-config persistent relational DB with full FK integrity; ORM keeps future PostgreSQL migration trivial. |
| **ADR-03** | Deterministic Fallback First for AI Agent | Guarantees reliable tool execution, testing, and offline grading without depending on external LLM quotas or keys. |
| **ADR-04** | Human-in-the-Loop Proposal Table (`ai_recommendations`) | Prevents accidental inventory corruption, waste, or paid-order cancellation while maintaining full auditability and verification. |
| **ADR-05** | Embedded Singleton Scheduler with Idempotency Table | Delivers genuine autonomous periodic monitoring without requiring Redis/Celery infrastructure. |
| **ADR-06** | Distinct Portal Layouts under Unified FRESH INTELLIGENCE Tokens | Gives students an inviting editorial food experience and admins a crisp operational command console while sharing one design system. |
