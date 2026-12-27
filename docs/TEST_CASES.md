# SmartCanteen AI — Formal Test Cases & Execution Matrix

**Status Legend:**
- **PASS (Executed)** — Verified automatically via Pytest, Python script, or `tsc`/`vite build` in this workspace.
- **PENDING (Manual / Playwright)** — Not executed automatically because Playwright/headless browser is not installed in this environment.

---

## 1. Backend Foundation, Auth & Landing APIs (Executed)

| Test ID | Scenario | Preconditions | Test Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| `TC-BE-01` | Health & DB connectivity | Isolated seeded SQLite DB | `GET /api/v1/health` | `200 OK`, `database_connected: true` | Returned `200 OK`, `status: "ok"`, `database_connected: true` | **PASS (Executed)** |
| `TC-BE-02` | All 26 ORM tables created | Fresh SQLite DB | Inspect SQLAlchemy `Base.metadata` & DB schema | All 26 tables present | Zero missing tables | **PASS (Executed)** |
| `TC-BE-03` | Seed script idempotency | Seeded DB | Execute `seed_all()` twice | Identical row counts, zero duplicates | Identical counts (`5` users, `5` cats, `18` foods, `4` suppliers, `22` ings, `60` recipes, `18` orders) | **PASS (Executed)** |
| `TC-BE-04` | Student registration blocks role escalation | Public client | `POST /auth/register` with `"role": "ADMIN"` | `201 Created`, assigned role is `STUDENT`, no `password_hash` exposed | Assigned `STUDENT`, duplicate returns `409 EMAIL_EXISTS` | **PASS (Executed)** |
| `TC-BE-05` | Registration validates phone, student ID & weak password | Public client | Submit weak password; duplicate `student_code` | `422 VALIDATION_ERROR` and `409 STUDENT_CODE_EXISTS` | Returned exact `422` and `409` codes | **PASS (Executed)** |
| `TC-BE-06` | Login, `/auth/me`, profile update & `remember_me` TTL | Seeded student | Wrong password → valid login → `/auth/me` → `PATCH /auth/me` with `role: ADMIN` → login w/ `remember_me: true` | `401` on wrong pw; `200` with DB role; `remember_me` gives `86400s` TTL | All assertions matched | **PASS (Executed)** |
| `TC-BE-07` | Logout revokes JWT server-side | Valid student JWT | `POST /auth/logout` then `GET /auth/me` with same token | `401 TOKEN_REVOKED` | Returned `401 TOKEN_REVOKED` | **PASS (Executed)** |
| `TC-BE-08` | Non-enumerating forgot-password | Existing & unknown email | `POST /auth/forgot-password` for both | Identical `200` JSON with `reset_configured: false` | Exact identical response | **PASS (Executed)** |
| `TC-BE-09` | Food catalog search, filter, pagination & detail | Seeded menu | `GET /categories`, `/food-items?dietary_type=VEGAN`, `?search=dosa`, `/{id}`, `/999999` | Accurate totals, recipe ingredients, `404` on missing | All assertions matched | **PASS (Executed)** |
| `TC-BE-10` | Swagger & OpenAPI schema available | Running FastAPI app | `GET /docs`, `GET /api/v1/openapi.json` | `200 OK` with expected routes | All routes present | **PASS (Executed)** |

---

## 2. Student Portal Journey & Data Consistency (Executed)

| Test ID | Scenario | Preconditions | Test Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| `TC-STU-01` | Full ordering & feedback journey | New registered student + Admin | Browse → Add Dosa + 2 Chai → Checkout (`PAY_AT_COUNTER`) → Check cart cleared, stock deducted, slot decremented → Admin advances `CONFIRMED → PREPARING → READY → COMPLETED` → Notifications read → Feedback `5★` → Duplicate `409` → Dashboard & Reorder | Atomic persistence, `PENDING` payment on checkout, 5 status history rows, real ratings & reorder | Passed after fixing SQLAlchemy `expire_on_commit=False` stale cart reload | **PASS (Executed)** |
| `TC-STU-02` | Cancel pending order restores stock & blocks cross-user access | Student A places `PENDING` order | Student B attempts `GET`/`cancel` (`403`); Student A cancels → stock restored; second cancel rejected | `403` for Student B; exact stock restoration once; second cancel `400` | Verified | **PASS (Executed)** |
| `TC-STU-03` | Student AI assistant uses registered tools | Authenticated student | Ask `"What can I eat under ₹50?"`, `"What is my order status?"`, `"How long will my order take?"` | Invokes `READ_ONLY` tools, filters strictly `<= 50`, writes `agent_logs` + `agent_tool_calls` | Verified | **PASS (Executed)** |
| `TC-CON-01` | Negative inventory & duplicate deduction prevention | Seeded DB | Deduct `9999` qty (`400`); checkout once & verify unique ingredient deductions; double checkout on empty cart (`400`) | Stock unchanged on failure; 1 ledger deduction per ingredient | Verified | **PASS (Executed)** |

---

## 3. Admin Operations, Notifications & Analytics (Executed)

| Test ID | Scenario | Preconditions | Test Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| `TC-ADM-01` | RBAC blocks student on all admin endpoints | Student JWT | Call 9+ `/admin/*` endpoints | `403 FORBIDDEN` on every route | All returned `403` | **PASS (Executed)** |
| `TC-ADM-02` | Dashboard, Menu CRUD, Recipe BOM & Calculator | Admin JWT | Fetch dashboard → Create `Vegetable Pulao` → Edit → Toggle unavailable → Assign recipe → Calculate for 20 servings → Deactivate | Live counts, `3.0 kg` rice calculated for 20 servings | Verified | **PASS (Executed)** |
| `TC-ADM-03` | Inventory restock, Prep batch, Wastage, Reports & Settings | Admin JWT | Restock low ingredient → Create slot → Schedule & complete batch → Log wastage → Fetch report & CSV → Update settings → Inspect `audit_logs` | All mutations persisted and audited | Passed after adding `from_attributes=True` to `AuditLogResponse` | **PASS (Executed)** |
| `TC-NTF-01` | Announcements & idempotent admin alert sync | Admin + Student JWT | Student tries broadcast (`403`) → Admin broadcasts → Student receives → Admin runs `sync-alerts` twice | `4` student recipients; repeat sync creates `0` duplicates | Verified | **PASS (Executed)** |
| `TC-ANL-01` | Full analytics & CSV exact parity with SQLite | Seeded orders | Compare `/admin/analytics/full` & `/reports/export?report_type=sales` against SQLite `Order` rows; test empty future range | Exact revenue & order count match; empty range returns `0` / `[]` | Verified (`abs(diff) < 0.05`) | **PASS (Executed)** |

---

## 4. AI Agents, Orchestrator, Approvals & Scheduler (Executed)

| Test ID | Scenario | Preconditions | Test Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| `TC-AI-01` | ML demand prediction & evaluation | Seeded orders | Run `predict_demand_for_date` & `evaluate_past_predictions` | Upserts 18 predictions; selects lowest-MAE model honestly | Verified (live eval recorded in `AI_MODEL_EVALUATION.md`) | **PASS (Executed)** |
| `TC-AI-02` | All 20+ registered tools execute independently | Seeded DB | Invoke every registered tool directly with valid Pydantic inputs + test `STUDENT` blocked from admin tool | Every tool returns valid `dict`; unauthorized role raises `ToolExecutionError` | Verified | **PASS (Executed)** |
| `TC-AI-03` | Preparation quantity non-negative floor | Admin role | `calculate_preparation_quantity(5, usable=50)` and `(20, usable=5, buf=10%)` | Returns `0` and `17` respectively | Exact match (`0`, `17`) | **PASS (Executed)** |
| `TC-AI-04` | Orchestrator multi-step `"Analyse tomorrow's breakfast demand."` | Admin JWT | `POST /admin/agent/chat` | Chains `predict_food_demand → check_inventory → generate_preparation_plan`, updates live activity & overview | Verified | **PASS (Executed)** |
| `TC-AI-05` | Approval staging, modify quantity & retry | Admin JWT | Stage restock → approve w/ `modified_quantity=7.5` → verify SQLite stock `+7.5` → retry prior run | Stock untouched prior to approval; exact `+7.5` post-approval; original log preserved | Verified | **PASS (Executed)** |
| `TC-AI-06` | Singleton APScheduler & idempotency | Unit test | Call `start_scheduler()` twice; run `inventory_monitoring` twice on same `window_key` | `True` then `False`; `SUCCESS` then `SKIPPED` | Verified | **PASS (Executed)** |
| `TC-AI-07` | Deterministic fallback mode | `LLM_PROVIDER=none` | Inspect `orchestrator.execution_mode()` | `DETERMINISTIC_FALLBACK` | Verified | **PASS (Executed)** |

---

## 5. Frontend Build vs. Pending Browser E2E Tests

| Test ID | Scenario | Tool / Method | Status |
|---|---|---|---|
| `TC-FE-01` | Strict TypeScript type checking (`tsc --noEmit`) & Vite production bundle (`vite build`) | `npm --prefix frontend run build` | **PASS (Executed)** — 0 TS errors, 2,532 modules |
| `TC-FE-02` | Interactive Landing page, Register, Student/Admin Login flows in live browser | Playwright E2E | **PENDING (Manual / Playwright not installed)** |
| `TC-FE-03` | Student Menu search/filter, CartDrawer, Checkout, Order Timeline & Feedback in browser | Playwright E2E | **PENDING (Manual / Playwright not installed)** |
| `TC-FE-04` | Admin Dashboard charts, Menu/Recipe modal, Kanban Board, Inventory, Prep, Wastage, Reports, Notifications, AI Control Center & Approval modal in browser | Playwright E2E | **PENDING (Manual / Playwright not installed)** |
| `TC-UX-01` | Responsive visual verification at `1440px`, `768px`, `375px` & keyboard/screen-reader audit | Manual / Playwright | **PENDING (Manual / Playwright not installed)** |
