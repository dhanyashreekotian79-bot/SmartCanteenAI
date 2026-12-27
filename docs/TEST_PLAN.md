# SmartCanteen AI — Master Test Plan

**Document Version:** `1.0.0` (Phase 10 Verification Baseline)  
**Project:** SmartCanteen AI — An Intelligent AI Agent-Based Canteen Management and Food Waste Reduction System

---

## 1. Objectives
1. Verify all functional requirements across the **Public Website**, **Student Portal**, **Administrator Portal**, and **SmartCanteen Intelligent Manager** against live SQLite database records.
2. Validate security controls (bcrypt hashing, JWT validity/expiry/revocation, RBAC, row-level ownership, SQL injection resistance, secret hygiene, role-escalation prevention).
3. Verify data consistency rules (no duplicate stock deductions, no negative inventory, single stock restoration on cancel, scheduler idempotency, exact CSV-to-DB parity).
4. Evaluate ML demand forecasting honestly using real held-out MAE and RMSE metrics.
5. Clearly distinguish **executed automated tests** from **pending browser/manual UI E2E checks**.

---

## 2. Test Environment (Verified)
| Component | Version / Detail |
|---|---|
| **OS** | Windows (PowerShell 5.1) |
| **Python / Pytest** | `Python 3.12.10` / `pytest 8.3.4` inside `backend/.venv` |
| **Node / TypeScript / Vite** | `Node.js v24.14.0` / `TypeScript 5.7.2` / `Vite 6.4.6` |
| **Backend DB (Tests)** | Isolated per-test SQLite file with `PRAGMA foreign_keys=ON` |
| **Backend DB (Live Eval)** | `backend/data/smartcanteen.db` (seeded via `scripts/seed_db.py`) |
| **Playwright E2E** | **Not installed** in current environment (`frontend/node_modules/@playwright/test` absent) |

---

## 3. Test Levels & Coverage Scope

| Level | Tooling | Current Status |
|---|---|---|
| **Backend API & Integration** | Pytest + FastAPI `TestClient` | **Executed** (35 tests across 6 suites) |
| **AI Tools, Orchestrator & Scheduler** | Pytest + direct Python calls | **Executed** (included in 35-test suite + live evaluation run) |
| **Security & Data Consistency** | Pytest + static secret scan | **Executed** (`test_phase10_security_and_consistency.py`) |
| **Frontend Compilation & Types** | `tsc --noEmit && vite build` | **Executed** (0 TypeScript errors, 2,532 modules) |
| **Interactive Browser E2E (Desktop/Tablet/Mobile)** | Playwright / Manual QA | **Pending** (requires Playwright browser install or local manual walkthrough) |

---

## 4. Defect Management & Exit Criteria
- **Critical / Major bugs found in earlier & Phase 10 runs:**
  - *Resolved (Phase 5):* SQLAlchemy `expire_on_commit=False` identity-map stale cart items after add/clear — fixed via `populate_existing()`, `expire_all()`, and bulk `CartItem` deletion.
  - *Resolved (Phase 6):* Missing `ConfigDict(from_attributes=True)` on `AuditLogResponse` — fixed and re-verified.
  - *Resolved (Phase 2):* Python docstring header on `alembic.ini` line 1 — replaced with `#` comment.
  - *Resolved (Phase 3):* Unused `React`/`Bot` imports under strict `noUnusedLocals` — removed cleanly.
- **Known Non-Blocking Warning:** Vite emits a single-chunk bundle warning (`> 500 kB`, current JS bundle `1,180.35 kB` gzip `338.06 kB`); route-level lazy code splitting is a recommended post-submission optimization.
- **Known Deprecation Warning:** Starlette `TestClient` emits one upstream `anyio.abc.BlockingPortal` deprecation warning in Pytest.

---

## 5. Pending Interactive Verification Procedure (For Local Browser QA)
When running the servers locally (`uvicorn` on `:8000` + `vite` on `:5173`), execute:
1. Install Playwright (`npm --prefix frontend install -D @playwright/test && npx playwright install chromium`).
2. Verify responsive layouts at `1440×900` (desktop), `768×1024` (tablet), and `375×812` (mobile) for horizontal overflow, mobile drawer, and bottom nav.
3. Walk through Student (`Register → Browse → Add to Cart → Checkout → Track → Cancel/Feedback → AI Assistant`) and Admin (`Login → Dashboard → Menu/Recipe → Orders Kanban → Inventory → Prep → Wastage → Analytics/CSV → Notifications → AI Control Center → Approvals`) flows visually.
