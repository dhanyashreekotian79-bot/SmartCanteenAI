# SmartCanteen AI — Security Testing Report

**Document Version:** `1.0.0` (Phase 10 Verification)

---

## 1. Security Controls Verified (Automated Execution)

| Control Area | Test Executed | Result | Evidence |
|---|---|---|---|
| **Password Hashing** | Verified stored hash in SQLite starts with `$2` (`bcrypt`, cost 12), differs from plaintext, verifies valid/invalid passwords properly | **PASS** | `test_password_hashing_and_no_plaintext` |
| **Malformed / Forged JWT** | Sent malformed Bearer string and token forged with attacker secret to `/auth/me` and `/admin/overview` | **PASS** (`401`) | `test_invalid_malformed_and_expired_jwt_rejected` |
| **Expired Session Handling** | Sent expired JWT signed with valid secret to `/auth/me` | **PASS** (`401 TOKEN_EXPIRED`) | `test_invalid_malformed_and_expired_jwt_rejected` |
| **Server-Side Logout Revocation** | Called `POST /auth/logout`, reused same JWT against `/auth/me` | **PASS** (`401 TOKEN_REVOKED`) | `test_logout_revokes_token_server_side` |
| **Role Escalation Prevention** | Submitted `"role": "ADMIN"` on `POST /auth/register` and `PATCH /auth/me` | **PASS** (forced `STUDENT`) | `test_student_registration_ignores_client_role`, `test_login_and_user_retrieval` |
| **Unauthorized Admin Access** | Called 15+ `/admin/*` endpoints (overview, users, ingredients, suppliers, dashboard, orders, preparation, wastage, reports, settings, audit-logs, announcements, agent status/tools) with `STUDENT` JWT | **PASS** (`403` on all) | `test_role_based_authorization_enforced`, `test_student_blocked_from_all_admin_ops_endpoints`, `test_agent_admin_api_endpoints_and_student_block` |
| **Cross-User Order Isolation** | Student B attempted `GET` and `POST /cancel` on Student A's order | **PASS** (`403`) | `test_cancel_pending_order_restores_stock_and_enforces_ownership` |
| **AI Tool RBAC Enforcement** | `STUDENT` role attempted direct execution of `check_inventory` via `ToolRegistry` | **PASS** (`ToolExecutionError`) | `test_tool_registry_rbac_and_prep_quantity_floor` |
| **SQL Injection Resistance** | Submitted `' OR '1'='1` on login password and `' OR '1'='1' --` on food search | **PASS** (`401` / safe `0` results) | `test_sql_injection_resistance` |
| **Secret Management Hygiene** | Scanned `frontend/src/**/*.{ts,tsx,css}` for `JWT_SECRET_KEY` and `LLM_API_KEY`; confirmed `backend/.env` is gitignored | **PASS** (0 leaks) | `test_no_backend_secrets_exposed_in_frontend` |
| **Input Validation** | Tested weak passwords, negative/zero quantities, duplicate email/SKU/student code | **PASS** (`422` / `409` / `400`) | Phase 2, 4, 6 & 10 suites |
| **Paid Order Protection** | Students cannot self-cancel `PAID` orders; AI agent has no autonomous order-cancellation tool | **PASS** | `order_service.py` + `manager_tools.py` |

---

## 2. Residual Hardening Notes (Before Production Deployment)
1. **Demo Credentials:** Seeded dev/demo accounts (`admin@smartcanteen.demo`, `aarav@smartcanteen.demo`) are displayed on local login forms for academic evaluation. Remove demo helper boxes and rotate passwords/secrets before any public deployment.
2. **HTTPS & Rate Limiting:** Add reverse-proxy TLS termination and rate limiting (e.g., `slowapi`) on `/auth/login`, `/auth/register`, and `/ai/*` in production.
3. **CORS Allowlist:** Update `CORS_ORIGINS` in `backend/.env` to match the deployed production domain exclusively.
4. **Upstream npm Audit:** `npm install` reported 2 upstream moderate/high advisories (deferred to avoid breaking Vite/Recharts major versions during project build).
5. **Browser Security Testing (Pending):** Automated XSS/CSP/cookie checks in a live browser await Playwright installation.
