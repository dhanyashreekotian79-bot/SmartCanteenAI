# SmartCanteen AI — Software Requirements Specification (SRS)

**Document Version:** `1.0.0` (Phase 1 Baseline)  
**Standard Alignment:** IEEE 830 / ISO/IEC/IEEE 29148 (adapted for agile SEPM delivery)

---

## 1. Introduction

### 1.1 Purpose
This Software Requirements Specification (SRS) formally defines all functional, non-functional, AI agent, interface, and safety requirements for **SmartCanteen AI**. It serves as the single contract guiding implementation, API design, database modeling, testing, and academic evaluation across all development phases.

### 1.2 Scope
SmartCanteen AI covers three tightly integrated subsystems:
1. **Student / Customer Portal** (ordering, pickup slots, tracking, feedback, notifications, AI food assistant).
2. **Canteen Administrator Portal** (operations, menu, recipes, inventory, preparation batches, wastage, reports, settings, AI approvals, agent monitoring).
3. **SmartCanteen Intelligent Manager** (central AI agent orchestrator with tool execution, ML modules, event triggers, singleton background scheduler, and human-in-the-loop governance).

### 1.3 Definitions & Acronyms
| Term | Definition |
|---|---|
| **BOM / Recipe** | Bill of Materials defining exact ingredient quantities from `inventory_items` required per unit of a `menu_item`. |
| **RBAC** | Role-Based Access Control enforcing `STUDENT` vs. `ADMIN` authorization on every protected endpoint. |
| **HITL** | Human-in-the-Loop approval gate requiring an explicit `ADMIN` decision before executing consequential AI proposals. |
| **MAE / RMSE** | Mean Absolute Error / Root Mean Squared Error — regression metrics for evaluating demand forecasts. |
| **WAL** | SQLite Write-Ahead Logging mode enabling improved concurrent reads alongside background jobs. |
| **Idempotent Job** | A scheduled task that produces the same safe database state whether run once or repeated for the same time window. |

### 1.4 Priority Legend
- **P0 (Must):** Required for core system integrity and minimum acceptable release.
- **P1 (Should):** Important operational/AI capability expected in v1.0 completion.
- **P2 (Could):** Valuable enhancement implemented if time permits without delaying P0/P1.

---

## 2. User Roles & Capabilities Summary

### 2.1 STUDENT (`role = "STUDENT"`)
1. Account registration & validation.
2. Secure login & logout.
3. Personalized student dashboard (active orders, recommended items, pickup reminders, notifications).
4. Food browsing with search, category filter, dietary tags (veg/vegan/non-veg/allergen), price sort, and live availability.
5. Persistent shopping cart (add, update quantity, remove, clear, real-time stock check).
6. Checkout with server-side price/tax/slot validation and payment method selection.
7. Pickup slot selection respecting real-time slot capacity.
8. Live order tracking across status timeline (`PENDING` → `CONFIRMED` → `PREPARING` → `READY` → `COMPLETED` / `CANCELLED`).
9. Full order history with itemized receipts and quick reorder.
10. Post-order ratings and qualitative feedback.
11. In-app notification center (order ready, delay notice, slot reminder, feedback acknowledgement).
12. Conversational AI food assistant (dietary queries, budget picks, popularity/prep-time info, allergens, cart suggestions).

### 2.2 ADMINISTRATOR (`role = "ADMIN"`)
1. Secure admin login (strictly no public self-registration).
2. Real-time operational dashboard (revenue, active orders, wastage loss, low-stock alerts, demand chart, pending approvals).
3. Full menu management (CRUD, pricing, prep time, category, dietary tags, image URL, availability toggle).
4. Order management (queue filtering, status transitions with history audit, delay inspection, authorized cancellation with stock reversal).
5. Inventory management (stock items, reorder thresholds, unit costs, expiry dates, manual adjustments, restock entries, transaction ledger).
6. Recipe management (map menu items to ingredient quantities; compute theoretical recipe cost and max producible servings).
7. Food preparation management (plan/start/complete prep batches, track planned vs. actual produced vs. remaining portions, link to consumption).
8. Wastage management (log spoilage/over-prep/expired/damaged items with reason, quantity, unit cost loss, and linked menu/inventory item).
9. Reports & analytics (sales, peak hours, top/slow items, wastage trends, inventory turnover, forecast accuracy; CSV export).
10. AI recommendations hub (view reasoning, evidence, projected impact; Approve / Reject / Dismiss with execution verification).
11. Agent activity monitoring (run history, trigger source, tool-call trace, inputs/outputs, verification status, scheduler job status, manual safe trigger).
12. System settings (operating hours, delay thresholds, low-stock buffers, pickup slot defaults, AI LLM provider toggle, scheduler job enable/disable).

---

## 3. Functional Requirements

### 3.1 Authentication, Authorization & Security (`FR-AUTH`)
| ID | Requirement | Role | Priority |
|---|---|---|---|
| `FR-AUTH-01` | The system shall allow students to register with unique email, full name, optional student ID/phone, and strong password (min 8 chars). | `STUDENT` | P0 |
| `FR-AUTH-02` | Public registration shall always assign role `STUDENT` and ignore any client-supplied role parameter. | System | P0 |
| `FR-AUTH-03` | The system shall authenticate both `STUDENT` and `ADMIN` users using verified bcrypt password hashes and issue signed JWT access tokens. | All | P0 |
| `FR-AUTH-04` | Every protected endpoint shall validate JWT signature, expiration, active user status, and required role (`RBAC`). | System | P0 |
| `FR-AUTH-05` | Users shall be able to fetch and update only their permitted profile fields (e.g., name, phone, dietary preferences). | All | P1 |
| `FR-AUTH-06` | Invalid credentials, expired tokens, or insufficient privileges shall return standard `401`/`403` JSON errors without leaking sensitive details. | System | P0 |

### 3.2 Student Portal (`FR-STU`)
| ID | Requirement | Priority |
|---|---|---|
| `FR-STU-01` | Students shall view a personalized dashboard summarizing active orders, recent orders, unread notifications, and live canteen featured items. | P0 |
| `FR-STU-02` | Students shall browse categories and menu items with search, dietary filtering (`VEG`, `VEGAN`, `NON_VEG`, `GLUTEN_FREE`), price range, availability filter, and sorting. | P0 |
| `FR-STU-03` | Menu item cards/details shall display live availability, prep time, calories/nutrition (when set), allergens, average rating, and dietary tags. | P1 |
| `FR-STU-04` | Students shall add items to a persistent server-backed cart, update quantities, add special instructions, remove items, or clear the cart. | P0 |
| `FR-STU-05` | Cart operations shall validate item availability and maximum producible quantity against inventory/prep stock. | P0 |
| `FR-STU-06` | Students shall view upcoming pickup slots with real-time remaining capacity (`max_capacity - reserved_count`) and select an open slot before checkout. | P0 |
| `FR-STU-07` | Checkout shall execute inside a single atomic DB transaction that verifies item prices from the DB (never trusting client totals), verifies slot capacity, increments slot usage, creates order + order items + initial status history, deducts recipe inventory (or reserves prepared portions), clears the cart, and emits confirmation notifications. | P0 |
| `FR-STU-08` | Students shall track active orders in real time showing timestamps for each status transition and estimated readiness. | P0 |
| `FR-STU-09` | Students shall browse paginated order history, view detailed receipts, and trigger a one-click reorder of available items. | P1 |
| `FR-STU-10` | Students shall submit a 1–5 star rating and optional comment for `COMPLETED` orders (one review per order/item as configured), updating average item rating dynamically. | P1 |
| `FR-STU-11` | Students shall view, filter, and mark notifications as read (`UNREAD` → `READ` / mark all read). | P0 |
| `FR-STU-12` | Students shall request cancellation of their own `PENDING` order; paid/preparing orders cannot be self-cancelled and must show clear policy guidance. | P1 |
| `FR-STU-13` | Students shall interact with the AI Food Assistant to ask natural-language questions grounded in live menu, pricing, allergen, nutrition, stock availability, and wait-time data. | P0 |

### 3.3 Administrator Portal (`FR-ADM`)
| ID | Requirement | Priority |
|---|---|---|
| `FR-ADM-01` | Admin dashboard shall display live DB-computed KPIs: today's revenue, order count by status, active delayed orders, low-stock count, today's wastage cost, top-selling items, and pending AI approvals. | P0 |
| `FR-ADM-02` | Admin shall create, edit, soft-disable/archive, and toggle availability of categories and menu items with full Pydantic validation. | P0 |
| `FR-ADM-03` | Admin shall define and manage recipes (BOM) linking each menu item to one or more `inventory_items` with exact unit quantities. The system shall compute estimated ingredient cost and margin. | P0 |
| `FR-ADM-04` | Admin shall manage `inventory_items` (SKU, unit, current stock, reorder level, max stock, unit cost, expiry date, supplier note) and record audited restock/adjustment transactions. | P0 |
| `FR-ADM-05` | Admin shall filter, search, and manage pickup slot capacities and operating windows. | P1 |
| `FR-ADM-06` | Admin shall view incoming orders by status/slot/search, advance orders through valid state transitions only, inspect delays, and execute authorized cancellations with automatic inventory restoration logging. | P0 |
| `FR-ADM-07` | Admin shall create and track `preparation_batches` (menu item, target qty, actual qty, remaining qty, shift/window, status), reconciling stock consumption cleanly. | P0 |
| `FR-ADM-08` | Admin shall log food wastage linked to either a menu item/prep batch or inventory item with reason (`OVER_PREP`, `EXPIRED`, `SPOILED`, `DAMAGED`, `RETURNED`), quantity, and auto-calculated financial loss. | P0 |
| `FR-ADM-09` | Admin shall inspect reports (sales trends, category mix, peak hours, wastage by reason/item, inventory health, forecast vs. actual) with date-range filters and CSV export. | P1 |
| `FR-ADM-10` | Admin shall review pending AI recommendations, inspect supporting metrics and rationale, and `APPROVE` (executing the guarded tool & verifying the DB change) or `REJECT` with optional notes. | P0 |
| `FR-ADM-11` | Admin shall inspect all AI agent runs, trigger sources (`CHAT`, `EVENT`, `SCHEDULED`, `MANUAL`), tool calls, inputs/outputs, execution latency, verification status, and scheduler job health. | P0 |
| `FR-ADM-12` | Admin shall manage operational settings (canteen hours, order delay threshold minutes, low-stock buffer %, wastage alert threshold, scheduler job toggles, LLM mode toggle). | P1 |

### 3.4 AI Modules (`FR-AI`)
| ID | Module | Requirement | Priority |
|---|---|---|---|
| `FR-AI-01` | **Demand Prediction** (`AI-MOD-01`) | Forecast item-level demand for upcoming meal slots/days using historical orders, day-of-week, meal window, and rolling features via Scikit-learn (with transparent statistical fallback when sparse data exists). Store predictions and evaluation metrics (MAE/RMSE). | P0 |
| `FR-AI-02` | **Inventory Intelligence** (`AI-MOD-02`) | Monitor current stock vs. reorder thresholds, upcoming forecasted demand consumption (via recipes), and expiry dates. Detect imminent stock-outs and generate approval-gated restock proposals. | P0 |
| `FR-AI-03` | **Food Preparation Intelligence** (`AI-MOD-03`) | Convert demand forecasts + existing remaining batches + safety buffer - historical over-prep rate into recommended kitchen batch sizes per menu item/meal window. | P0 |
| `FR-AI-04` | **Order Management Intelligence** (`AI-MOD-04`) | Detect pending/preparing orders exceeding configured delay thresholds, flag overloaded pickup slots, estimate real-time queue wait times, and emit operational alerts. | P0 |
| `FR-AI-05` | **Food Waste Reduction** (`AI-MOD-05`) | Analyze wastage logs to identify chronic over-prepped/expiring items, compute waste ratios and cost loss, flag near-expiry ingredients for menu promotion, and recommend batch reductions. | P0 |
| `FR-AI-06` | **Customer AI Assistant** (`AI-MOD-06`) | Interpret student queries (budget, dietary constraints, allergies, cravings, wait times, order status) using registered read-only tools grounded in live database state; never expose internal admin/other-user data. | P0 |

### 3.5 SmartCanteen Intelligent Manager & Governance (`FR-AGT`)
| ID | Requirement | Priority |
|---|---|---|
| `FR-AGT-01` | The central orchestrator shall accept requests from three sources: interactive user prompts (`CHAT`), domain events (`EVENT`), and scheduled jobs (`SCHEDULED`). | P0 |
| `FR-AGT-02` | The agent shall select and execute only formally registered Python tools validated against Pydantic input schemas. | P0 |
| `FR-AGT-03` | After each tool call and recommendation execution, the agent shall run a verification step confirming database consistency and record the result (`VERIFIED` / `FAILED`). | P0 |
| `FR-AGT-04` | Every agent run and tool call shall be persisted in `agent_runs` and `agent_tool_calls` with timestamps, actor, inputs, sanitized outputs, duration, and status. | P0 |
| `FR-AGT-05` | The agent shall support optional external LLM integration (via `.env` API key) AND work completely offline/deterministically without any LLM key via a rule/intent-based fallback planner. | P0 |
| `FR-AGT-06` | `READ_ONLY` and `ADVISORY_WRITE` tools (predictions, alerts, notifications, recommendations, logging) may run autonomously. `APPROVAL_REQUIRED` tools (stock adjustment, prep batch commit, menu price/availability change, order cancellation) MUST stage an `ai_recommendations` record and wait for explicit `ADMIN` approval. | P0 |
| `FR-AGT-07` | The agent shall never independently cancel paid orders or execute external purchases. | P0 |
| `FR-AGT-08` | A single guarded Python background scheduler shall start inside the FastAPI lifespan (preventing duplicates across reloads/checks) and run idempotent jobs: daily demand analysis, periodic low-stock checks, pending-order delay monitoring, daily wastage analysis, preparation recommendations, and restocking suggestions. | P0 |

---

## 4. Non-Functional Requirements (`NFR`)

| ID | Category | Requirement | Target / Metric |
|---|---|---|---|
| `NFR-SEC-01` | Security | Passwords hashed with unique salt using `bcrypt` (cost >= 12); plaintext passwords never stored or logged. | 100% of accounts |
| `NFR-SEC-02` | Security | All secrets (`JWT_SECRET_KEY`, optional `LLM_API_KEY`) loaded from backend `.env`; never bundled in frontend or committed to Git. | Zero secrets in VCS/client |
| `NFR-SEC-03` | Security | Strict SQLAlchemy parameterized queries (no raw string concatenation) and Pydantic input validation against injection & malformed payloads. | 100% of endpoints |
| `NFR-SEC-04` | Security | CORS restricted to configured frontend origin(s) via `.env`. | Explicit allowlist |
| `NFR-SEC-05` | Privacy | Student AI Assistant and endpoints enforce row-level ownership (`order.user_id == current_user.id`). | Zero cross-user leaks |
| `NFR-PERF-01` | Performance | Standard read API responses (menu, dashboard, orders) should complete quickly under typical campus load. | `< 300 ms` p95 locally |
| `NFR-PERF-02` | Performance | Transactional checkout completes atomically without race conditions on pickup slot capacity or stock. | `< 500 ms` local |
| `NFR-REL-01` | Reliability | SQLite runs with `foreign_keys=ON` and `WAL` mode enabled to prevent corruption and reduce lock contention. | Always active |
| `NFR-REL-02` | Reliability | Background scheduler enforces single-instance startup and idempotent job keys per time window. | Zero duplicate runs |
| `NFR-USA-01` | Usability | All interactive views provide explicit loading, empty, success, and meaningful error states. | 100% of pages |
| `NFR-USA-02` | Responsiveness | Both Student and Admin portals render cleanly across desktop (1440px), tablet (768px), and mobile (375px). | Zero horizontal overflow |
| `NFR-USA-03` | Accessibility | Color contrast meets WCAG AA guidelines across FRESH INTELLIGENCE palette; keyboard navigation & ARIA labels on interactive controls. | WCAG 2.1 AA intent |
| `NFR-MNT-01` | Maintainability | Clean modular layering (router → service → repository/model), strict TypeScript types, docstrings, and complete `.env.example` documentation. | Zero circular imports |
| `NFR-TEST-01` | Testability | Core business logic, RBAC, agent tools, safety gates, scheduler idempotency, and key UI flows verified by automated Pytest & Playwright suites. | Passing CI/local runs |

---

## 5. External Interface Requirements

- **User Interface:** Modern browser-based SPA built with React, TypeScript, Tailwind CSS, shadcn/ui, Framer Motion, Lucide React, and Recharts.
- **API Interface:** JSON REST API under `/api/v1` with OpenAPI/Swagger documentation auto-generated by FastAPI (`/docs`, `/redoc`).
- **Database Interface:** SQLAlchemy 2.x ORM connected to SQLite file configured via `DATABASE_URL` in `.env` (architecture remains Postgres-portable).
- **Optional LLM Interface:** Pluggable adapter invoked only when `LLM_PROVIDER` and `LLM_API_KEY` are configured; falls back seamlessly to deterministic planning on missing key, timeout, or error.

---

## 6. Requirements Traceability Matrix (Summary)

| Requirement Group | Backend Modules | Frontend Pages | Database Tables | Primary Test Scope |
|---|---|---|---|---|
| `FR-AUTH` | `core/security`, `routers/auth`, `services/auth` | Login, Register, ProtectedRoute | `users`, `audit_logs` | Unit + Integration + E2E |
| `FR-STU` | `routers/menu`, `cart`, `orders`, `slots`, `feedback`, `notifications` | Student Dashboard, Menu, Cart, Checkout, Orders, History, Notifications | `categories`, `menu_items`, `carts`, `cart_items`, `pickup_slots`, `orders`, `order_items`, `order_status_history`, `feedback`, `notifications` | Integration + E2E |
| `FR-ADM` | `routers/admin`, `inventory`, `recipes`, `preparation`, `wastage`, `reports`, `settings` | Admin Dashboard, Menu, Recipes, Inventory, Orders, Prep, Wastage, Reports, Settings | `inventory_items`, `recipes`, `inventory_transactions`, `preparation_batches`, `wastage_logs`, `system_settings`, `audit_logs` | Integration + E2E |
| `FR-AI` | `ai/ml`, `ai/modules/*` | Student Assistant, Admin Dashboard, Analytics, Recommendations | `demand_forecasts`, `wastage_logs`, `orders`, `inventory_items`, `recipes`, `agent_messages` | AI Unit + Accuracy Tests |
| `FR-AGT` | `ai/orchestrator`, `ai/tools`, `ai/scheduler`, `routers/agent` | Admin Agent Console, Recommendations Approval Hub | `agent_runs`, `agent_tool_calls`, `ai_recommendations`, `scheduler_job_runs`, `notifications` | Safety Gate + Idempotency + E2E |

---

## 7. Key Assumptions & Constraints

1. **Single-process deployment:** Running FastAPI with a single worker (`uvicorn app.main:app`) ensures the embedded singleton scheduler operates once without requiring Redis/Celery.
2. **Data seeding:** Because the database starts empty on fresh installation, an idempotent seed script will generate realistic multi-week historical orders, recipes, stock, wastage logs, pickup slots, and sample student/admin accounts so ML forecasting and analytics work immediately with real DB data.
3. **Time zone:** Timestamps stored in UTC ISO-8601 format; displayed and grouped into meal windows using a configurable canteen timezone (`CANTEEN_TIMEZONE` in settings/`.env`).
4. **Academic reproducibility:** The system must run completely offline with zero mandatory paid API keys (deterministic AI orchestrator fallback + SQLite + local assets).
