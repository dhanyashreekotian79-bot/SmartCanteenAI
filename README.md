# SmartCanteen AI

> **An Intelligent AI Agent-Based Canteen Management and Food Waste Reduction System**

SmartCanteen AI is a database-driven, full-stack Software Engineering and Project Management (SEPM) web application uniting a **Student/Customer Portal**, a **Canteen Administrator Portal**, and the **SmartCanteen Intelligent Manager** — an autonomous, tool-executing AI agent with human-in-the-loop governance.

---

## Current Status

- **Phase 1 — Project Foundation & Architecture:** Completed & verified.
- **Phase 2 — Backend and Database Foundation:** Completed & verified.
- **Phase 3 — SmartCanteen UI/UX Design System (FRESH INTELLIGENCE):** Completed & verified.
- **Phase 4 — Landing Page and Authentication:** Completed & verified.
- **Phase 5 — Complete Student Portal:** Completed & verified.
- **Phase 6 — Complete Canteen Administrator Portal:** Completed & verified.
- **Phase 7 — SmartCanteen Intelligent Manager:** Completed & verified.
- **Phase 8 — AI Control Center and System Integration:** Completed & verified.
- **Phase 9 — Notifications and Analytics:** Completed & verified.
- **Phase 10 — Complete Application Testing & QA Documentation:** Completed & verified (**`35/35` Pytest tests passed**, real ML model evaluation executed, **`tsc --noEmit && vite build` passed**; interactive Playwright browser E2E explicitly documented as pending because Playwright is not installed locally).
- See [DEVELOPMENT_STATUS.md](./DEVELOPMENT_STATUS.md) for the live phase tracker.

---

## Backend Quick Start (Windows PowerShell)

### 1. Install Dependencies
```powershell
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

### 2. Configure Environment Variables
Copy the example file and set a strong random `JWT_SECRET_KEY`:
```powershell
Copy-Item backend\.env.example backend\.env
```

> **Security Note:** `backend/.env` is gitignored. Never commit real secrets or expose backend keys in frontend code.

### 3. Apply Database Migrations
```powershell
Push-Location backend
.\.venv\Scripts\alembic.exe upgrade head
Pop-Location
```

### 4. Seed Realistic Sample Data (Development / Demo Only)
```powershell
backend\.venv\Scripts\python.exe scripts\seed_db.py
```

The seed script is idempotent (safe to re-run without duplicates) and populates 5 categories, 18 food items, 4 suppliers, 22 ingredients, 60 recipe links, 14 pickup slots, 18 sample orders, preparation batches, wastage logs, feedback, and 11 system settings.

#### Development / Demo Accounts (Local Testing Only)
> **Warning:** These accounts are strictly for local development and academic evaluation. Never deploy them to production.

| Role | Email | Password |
|---|---|---|
| `ADMIN` | `admin@smartcanteen.demo` | `AdminDemo@2026` |
| `STUDENT` | `aarav@smartcanteen.demo` | `StudentDemo@2026` |
| `STUDENT` | `priya@smartcanteen.demo` | `StudentDemo@2026` |
| `STUDENT` | `rohan@smartcanteen.demo` | `StudentDemo@2026` |
| `STUDENT` | `meera@smartcanteen.demo` | `StudentDemo@2026` |

### 5. Run the Unified Application (Single Link: Frontend + Backend + AI Scheduler)
Build the frontend once, then run FastAPI — everything serves from **`http://127.0.0.1:8000/`**:
```powershell
npm --prefix frontend run build
backend\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

- **Unified Web App:** http://127.0.0.1:8000/
- **Swagger UI:** http://127.0.0.1:8000/docs
- **ReDoc:** http://127.0.0.1:8000/redoc
- **Health Check:** http://127.0.0.1:8000/api/v1/health

### 6. Run Backend Tests (Pytest)
```powershell
backend\.venv\Scripts\pytest.exe backend\tests -v
```

---

## Frontend Quick Start (FRESH INTELLIGENCE Design System)

### 1. Install Dependencies
```powershell
npm --prefix frontend install
```

### 2. Configure Environment
```powershell
Copy-Item frontend\.env.example frontend\.env
```
> Only `VITE_API_BASE_URL` belongs in `frontend/.env`. Never expose secret keys in frontend code.

### 3. Run Development Server
```powershell
npm --prefix frontend run dev
```
- **Landing Page:** http://127.0.0.1:5173/
- **Student Login / Register:** http://127.0.0.1:5173/login & http://127.0.0.1:5173/register
- **Administrator Login:** http://127.0.0.1:5173/admin/login
- **Forgot Password:** http://127.0.0.1:5173/forgot-password
- **Design System Hub:** http://127.0.0.1:5173/design-system
- **Student Portal:** http://127.0.0.1:5173/student (public menu at `/student/menu`)
- **Admin Portal (Protected):** http://127.0.0.1:5173/admin
- **AI Control Center (Protected):** http://127.0.0.1:5173/admin/ai-control

### 4. Type Check & Production Build
```powershell
npm --prefix frontend run build
```

---

## Visual Identity — FRESH INTELLIGENCE

| Color | Hex | Usage |
|---|---|---|
| Deep Forest Green | `#173D30` | Brand anchor, admin sidebar, primary headings |
| Sage Green | `#6E9D72` | Freshness, positive metrics, dietary pills |
| Warm Cream | `#F5F1E7` | Student portal background & editorial warmth |
| Harvest Amber | `#E9A45B` | Highlights, pending alerts, low-stock notices |
| Soft White | `#FFFFFF` | Cards, tables, forms |
| Charcoal | `#26332C` | Primary body text |

---

## Implemented Phase 2 API Endpoints (`/api/v1`)

- `GET /api/v1/health` — Database & app health check
- `POST /api/v1/auth/register` — Public student registration (always enforces `STUDENT` role)
- `POST /api/v1/auth/login` — Bcrypt verification & JWT access token issuance
- `POST /api/v1/auth/logout` — Server-side JWT revocation (`revoked_tokens`)
- `GET /api/v1/auth/me` & `PATCH /api/v1/auth/me` — Authenticated user profile
- `GET /api/v1/categories` — Food categories
- `GET /api/v1/food-items` & `GET /api/v1/food-items/{id}` — Search, filters, pagination & recipe details
- `POST /api/v1/admin/food-items` — Admin-only food item creation
- `GET /api/v1/admin/overview` — Live DB counts (Admin only)
- `GET /api/v1/admin/users` — Paginated user list (Admin only)
- `GET /api/v1/admin/ingredients` & `GET /api/v1/admin/suppliers` — Inventory & supplier views (Admin only)

---

## Foundation Documentation

- [Project Overview](./docs/PROJECT_OVERVIEW.md)
- [Software Requirements Specification (SRS)](./docs/SRS.md)
- [System Architecture](./docs/SYSTEM_ARCHITECTURE.md)
- [Module Specification](./docs/MODULE_SPECIFICATION.md)
- [API Plan](./docs/API_PLAN.md)
- [Database Plan](./docs/DATABASE_PLAN.md)
- [Test Plan](./docs/TEST_PLAN.md)
- [Test Cases Matrix](./docs/TEST_CASES.md)
- [Security Testing Report](./docs/SECURITY_TESTING.md)
- [AI Model Evaluation Report](./docs/AI_MODEL_EVALUATION.md)
- [Development Status](./DEVELOPMENT_STATUS.md)
