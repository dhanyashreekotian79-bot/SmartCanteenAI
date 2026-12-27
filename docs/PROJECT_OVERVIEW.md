# SmartCanteen AI — Project Overview

> **An Intelligent AI Agent-Based Canteen Management and Food Waste Reduction System**

| Attribute | Value |
|---|---|
| **Project Code** | `SC-AI-SEPM` |
| **Version** | `1.0.0` (Phase 1 — Foundation & Architecture) |
| **Academic Context** | Software Engineering and Project Management (SEPM) — Individual Project |
| **Design Language** | **FRESH INTELLIGENCE** |
| **Central AI Agent** | **SmartCanteen Intelligent Manager** |
| **Architecture Style** | Modular Monolith (React SPA + FastAPI REST API + Embedded Agent Orchestrator + SQLite) |

---

## 1. Executive Summary

Campus and institutional canteens routinely suffer from two simultaneous operational failures: **food waste** caused by over-preparation of perishable meals, and **service bottlenecks** caused by unpredicted peak-hour queues, sudden ingredient stock-outs, and manual order coordination.

**SmartCanteen AI** solves both problems through a unified, database-driven web platform combining:

1. **Student / Customer Portal** — A warm, editorial food-ordering experience supporting browsing, dietary filtering, server-validated carts, pickup-slot booking, live order tracking, order history, feedback, notifications, and an interactive AI food assistant.
2. **Canteen Administrator Portal** — A focused operational command center for menu, recipe (bill-of-materials), inventory, order queue, batch preparation, wastage logging, analytical reporting, settings, AI recommendation approvals, and agent activity auditing.
3. **SmartCanteen Intelligent Manager** — An autonomous, tool-executing AI agent that reads live operational data, runs machine-learning demand and wastage analyses, monitors kitchen delays and low stock on a background schedule, logs every tool call and verification step, and requests explicit administrator approval before committing any consequential change.

Unlike static dashboards or chat-only wrappers, every statistic, alert, prediction, order, and inventory adjustment in SmartCanteen AI originates from live relational database records and verified backend operations.

---

## 2. Problem Statement & Objectives

### 2.1 Core Problems
- **Over-preparation & Food Waste:** Without historical demand forecasting tied to pickup slots, weekdays, and meal windows, kitchens prepare excess batches that expire unsold.
- **Stock-outs & Unlinked Recipes:** Inventory is often tracked independently from menu sales, causing unexpected ingredient depletion during peak hours.
- **Queue Congestion:** Unmanaged simultaneous orders overwhelm kitchen capacity when pickup slots are not enforced.
- **Delayed Visibility:** Administrators discover spoiled batches, slow orders, and expiring ingredients only after service concludes.
- **Lack of Actionable AI:** Standard chatbots cannot read live tables, execute tools, verify outcomes, run scheduled checks, or enforce human-in-the-loop governance.

### 2.2 Project Objectives
1. Deliver a responsive, role-secured, end-to-end digital ordering and kitchen management system.
2. Automatically link menu orders to recipe ingredients for accurate stock visibility and consumption tracking.
3. Forecast item-level demand using Pandas, NumPy, and Scikit-learn trained on historical canteen data.
4. Track, categorize, and analyze daily food wastage to quantify financial and quantity loss.
5. Operate the **SmartCanteen Intelligent Manager** both interactively (chat/commands) and autonomously (event-triggered + singleton background scheduler).
6. Enforce strict human-in-the-loop authorization for consequential actions (no silent cancellations of paid orders, purchases, or inventory/prep commits).
7. Demonstrate rigorous SEPM engineering practices: requirements traceability, modular architecture, automated testing (Pytest + Playwright), and live status tracking.

---

## 3. Stakeholders & User Roles

| Role | Code | Description | Authentication & Access |
|---|---|---|---|
| **Student / Customer** | `STUDENT` | Campus students and staff browsing the canteen menu, placing pre-orders with pickup slots, tracking status, leaving feedback, and consulting the AI food assistant. | Public self-registration & JWT login. Strictly limited to student portal and own data. |
| **Canteen Administrator** | `ADMIN` | Canteen manager or kitchen supervisor overseeing menus, recipes, stock, orders, preparation batches, wastage logs, analytics, settings, and AI agent governance. | Pre-seeded/provisioned secure login (no public admin self-registration). Full access to admin portal and approval workflows. |
| **Autonomous System Agent** | `SYSTEM_AGENT` | Logical execution identity used by the singleton background scheduler and event hooks when running safe, reversible monitoring and analysis jobs. | Internal backend-only principal; cannot perform `APPROVAL_REQUIRED` mutations without an `ADMIN` signature. |

---

## 4. Scope Definition

### 4.1 In Scope (v1.0)
- Full **Student Portal**: Registration, login, dashboard, food browsing & filtering, cart, checkout with simulated/recorded payment status (`PAID` / `PENDING` / `PAY_AT_COUNTER`), pickup slots, order tracking, order history, ratings & feedback, notifications, AI food assistant.
- Full **Admin Portal**: Secure login, KPI dashboard, menu management, order management & status workflow, inventory management & adjustments, recipe (BOM) management, food preparation batch tracking, wastage logging & analysis, downloadable/visual reports, AI recommendations approval queue, agent activity & tool-call monitor, system settings.
- **6 Integrated AI Modules**: Demand Prediction, Inventory Intelligence, Food Preparation Intelligence, Order Management Intelligence, Food Waste Reduction, and Customer AI Assistant.
- **SmartCanteen Intelligent Manager**: Central orchestrator, registered Python tools, execution verification, audit trail, optional LLM provider integration with deterministic fallback, event triggers, and singleton background scheduler.
- **Automated Verification**: Backend unit/integration/AI tests via Pytest and end-to-end UI tests via Playwright.

### 4.2 Out of Scope (v1.0)
- Live third-party payment gateway settlement (Stripe/Razorpay real money capture). Payment records are modeled realistically in the database as simulated/cash-at-counter states.
- Native iOS/Android mobile apps (responsive web design covers desktop, tablet, and mobile viewports).
- Multi-campus distributed microservices or external message brokers (SQLite + single FastAPI modular monolith fits individual SEPM deployment cleanly).
- Automated external supplier purchasing or EDI invoicing (the system generates approval-gated restock recommendations).

---

## 5. Design Identity — FRESH INTELLIGENCE

SmartCanteen AI uses a unified visual language called **FRESH INTELLIGENCE**, giving the Student and Admin portals distinct spatial personalities under one cohesive brand:

| Token Name | Hex | Role |
|---|---|---|
| **Deep Forest Green** | `#173D30` | Primary brand anchor, admin navigation rail, primary headings, high-contrast buttons |
| **Sage Green** | `#6E9D72` | Freshness indicators, positive trends, dietary tags, secondary actions |
| **Warm Cream** | `#F5F1E7` | Student portal background canvas, editorial cards, subtle warm surfaces |
| **Harvest Amber** | `#E9A45B` | Highlights, pending/warning alerts, low-stock notices, call-to-action accents |
| **Soft White** | `#FFFFFF` | Clean operational cards, input fields, modal surfaces, data tables |
| **Charcoal** | `#26332C` | Primary body text, high-readability data labels, chart axes |

- **Student Portal Personality:** Warm, appetizing, editorial — generous whitespace, Warm Cream canvas, modern food photography, smooth Framer Motion transitions, inviting pill filters, friendly meal discovery.
- **Admin Portal Personality:** Crisp, analytical, executive — Deep Forest Green command sidebar, Soft White high-density cards, structured tables, Recharts trend visualizations, clear Harvest Amber operational alerts, explicit Approve/Reject governance controls.

---

## 6. High-Level Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React.js, TypeScript, Vite, Tailwind CSS, shadcn/ui, Framer Motion, Lucide React, Recharts, React Router, TanStack Query |
| **Backend** | Python 3.12, FastAPI, SQLAlchemy 2.x, Pydantic v2, SQLite (WAL mode), PyJWT (JWT auth), bcrypt (password hashing) |
| **AI & ML** | Pandas, NumPy, Scikit-learn, central Python agent orchestrator, registered Python tool registry, optional LLM adapter with deterministic fallback, singleton APScheduler / lightweight Python background scheduler |
| **Testing** | Pytest, FastAPI TestClient / HTTPX, Playwright (E2E browser automation) |

---

## 7. Phased Development Roadmap

| Phase | Name | Status | Summary |
|---|---|---|---|
| **Phase 1** | Project Foundation & Architecture | **Completed** (awaiting approval) | Folder structure, roles, SRS, architecture, module specs, API plan, DB plan, `DEVELOPMENT_STATUS.md` |
| **Phase 2** | Backend Core, Database & Authentication | Planned | FastAPI bootstrap, SQLAlchemy models, SQLite setup, JWT auth, bcrypt hashing, RBAC, seed data, Pytest auth tests |
| **Phase 3** | Frontend Foundation & FRESH INTELLIGENCE UI | Planned | Vite/React/TS/Tailwind/shadcn setup, design tokens, routing, Auth screens, Student & Admin layout shells |
| **Phase 4** | Student Portal (End-to-End Ordering) | Planned | Menu browsing, cart, checkout, pickup slots, order tracking/history, feedback, notifications, API integration |
| **Phase 5** | Admin Operations Portal | Planned | Live dashboard, menu, recipe, inventory, orders, preparation batches, wastage logs, reports, settings |
| **Phase 6** | ML Pipelines & 6 AI Intelligence Modules | Planned | Historical feature engineering, Scikit-learn demand/waste models, inventory/prep/order intelligence, assistant logic |
| **Phase 7** | SmartCanteen Intelligent Manager & Scheduler | Planned | Agent orchestrator, registered tools, verification, approval workflow, singleton scheduler, event hooks, Admin Agent Console |
| **Phase 8** | Testing, Hardening & Final Release | Planned | Full Pytest + Playwright E2E suite, responsive & security audit, documentation finalization |

---

## 8. Success Criteria & KPIs

- **Functional Completeness:** 100% of Student, Admin, and AI agent workflows connected end-to-end to the database with zero hardcoded dashboard metrics.
- **Security & Governance:** Zero unprotected sensitive routes; 100% RBAC enforcement; zero autonomous execution of `APPROVAL_REQUIRED` actions.
- **Forecasting Quality:** Demand prediction model outperforms a naive baseline (e.g., 7-day moving average) evaluated via MAE and RMSE on held-out test records.
- **Reliability:** Singleton scheduler verifies single-instance execution and idempotent reruns with no duplicate alerts or recommendations.
- **Quality Assurance:** All Pytest backend/AI suites and core Playwright E2E journeys pass against a freshly seeded database.

---

## 9. Related Foundation Documents

- [SRS.md](./SRS.md) — Detailed Functional & Non-Functional Requirements and Traceability
- [SYSTEM_ARCHITECTURE.md](./SYSTEM_ARCHITECTURE.md) — Layered Architecture, Agent Orchestrator, Scheduler & Security
- [MODULE_SPECIFICATION.md](./MODULE_SPECIFICATION.md) — Module Catalog, Responsibilities & Dependency Matrix
- [API_PLAN.md](./API_PLAN.md) — Complete REST API Endpoint Contract (`/api/v1`)
- [DATABASE_PLAN.md](./DATABASE_PLAN.md) — Normalized Relational Schema, ER Diagram & Integrity Rules
- [../DEVELOPMENT_STATUS.md](../DEVELOPMENT_STATUS.md) — Phase-by-Phase Progress & Verification Tracker
