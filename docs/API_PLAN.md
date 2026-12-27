# SmartCanteen AI — API Planning Document

**Document Version:** `1.0.0` (Phase 1 Baseline)  
**Base URL:** `/api/v1`  
**Format:** JSON (`application/json`, UTF-8); CSV exports return `text/csv`  
**Interactive Docs (Runtime):** `/docs` (Swagger UI) & `/redoc`

---

## 1. Global Conventions

### 1.1 Authentication Header
All protected endpoints require:
```http
Authorization: Bearer <jwt_access_token>
```

### 1.2 Standard Error Response Format
```json
{
  "error": {
    "code": "INSUFFICIENT_STOCK",
    "message": "Only 2 portions of Masala Dosa are currently available.",
    "details": {
      "menu_item_id": 4,
      "requested": 3,
      "available": 2
    }
  }
}
```

### 1.3 Pagination Envelope (List Endpoints)
Query params: `?page=1&page_size=20&sort_by=created_at&sort_dir=desc`
```json
{
  "items": [],
  "total": 42,
  "page": 1,
  "page_size": 20,
  "total_pages": 3
}
```

### 1.4 HTTP Status Codes
| Code | Usage |
|---|---|
| `200 OK` | Successful read, update, transition, or action |
| `201 Created` | Resource created (user, order, menu item, batch, wastage log) |
| `400 Bad Request` | Business rule violation (e.g., invalid status transition, empty cart) |
| `401 Unauthorized` | Missing, invalid, or expired JWT |
| `403 Forbidden` | Authenticated user lacks required role or resource ownership |
| `404 Not Found` | Resource ID does not exist |
| `409 Conflict` | Duplicate email/SKU, full pickup slot, concurrent stock/state conflict |
| `422 Unprocessable Entity` | Pydantic schema validation failure |
| `500 Internal Server Error` | Unexpected error (generic safe message returned to client) |

### 1.5 Access Legend
- `PUBLIC` — No token required.
- `AUTH` — Any valid authenticated user (`STUDENT` or `ADMIN`).
- `STUDENT` — Requires `role == "STUDENT"` (row-level scoped to caller).
- `ADMIN` — Requires `role == "ADMIN"`.

---

## 2. Health & System Endpoints

| Method | Path | Access | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/health` | `PUBLIC` | Liveness check + DB connectivity + scheduler running status (no secrets) |

---

## 3. Authentication & Profile (`/auth`)

| Method | Path | Access | Request / Query | Response / Notes |
|---|---|---|---|---|
| `POST` | `/auth/register` | `PUBLIC` | `full_name`, `email`, `password`, `phone?`, `student_code?` | Creates `STUDENT` account (ignores any `role` field). Returns user + `access_token`. `201` |
| `POST` | `/auth/login` | `PUBLIC` | `email`, `password` | Verifies bcrypt hash; returns `access_token`, `token_type`, `expires_in`, `user`. `200` |
| `GET` | `/auth/me` | `AUTH` | — | Returns current user profile & preferences. |
| `PATCH` | `/auth/me` | `AUTH` | `full_name?`, `phone?`, `dietary_preference?` | Updates allowed self-profile fields only. |
| `POST` | `/auth/change-password` | `AUTH` | `current_password`, `new_password` | Verifies current password before updating bcrypt hash. |

---

## 4. Menu & Categories (`/categories`, `/menu`)

| Method | Path | Access | Request / Query | Response / Notes |
|---|---|---|---|---|
| `GET` | `/categories` | `PUBLIC` | `active_only=true` | Lists food categories ordered by `display_order`. |
| `POST` | `/categories` | `ADMIN` | `name`, `description?`, `display_order?`, `is_active?` | Creates category. `201` |
| `PATCH` | `/categories/{id}` | `ADMIN` | Partial category fields | Updates category. |
| `DELETE` | `/categories/{id}` | `ADMIN` | — | Soft-disables category (prevents orphaned menu references). |
| `GET` | `/menu` | `PUBLIC` | `search`, `category_id`, `dietary_type`, `min_price`, `max_price`, `available_only`, `featured`, `sort_by`, `page`, `page_size` | Paginated menu items with live availability, rating avg, dietary tags, allergens, prep time. |
| `GET` | `/menu/{id}` | `PUBLIC` | — | Full item details including nutrition, allergens, rating summary, and estimated wait. |
| `POST` | `/menu` | `ADMIN` | Complete menu item payload | Creates new menu item. `201` |
| `PATCH` | `/menu/{id}` | `ADMIN` | Partial menu item fields | Updates price, metadata, image URL, tags, etc. |
| `PATCH` | `/menu/{id}/availability` | `ADMIN` | `{ "is_available": bool }` | Quick availability toggle. |
| `DELETE` | `/menu/{id}` | `ADMIN` | — | Soft-archives menu item (`is_active=false`, `is_available=false`). |

---

## 5. Student Dashboard, Cart & Pickup Slots

### 5.1 Student Dashboard
| Method | Path | Access | Purpose |
|---|---|---|---|
| `GET` | `/student/dashboard` | `STUDENT` | Live summary: active orders, recent orders, unread notification count, featured/near-expiry picks, current meal window wait estimate. |

### 5.2 Shopping Cart (`/cart`)
| Method | Path | Access | Request | Response / Notes |
|---|---|---|---|---|
| `GET` | `/cart` | `STUDENT` | — | Current server-backed cart with live DB prices, subtotals, availability warnings, and calculated total. |
| `POST` | `/cart/items` | `STUDENT` | `menu_item_id`, `quantity`, `notes?` | Adds/increments item after validating availability and stock. |
| `PATCH` | `/cart/items/{cart_item_id}` | `STUDENT` | `quantity`, `notes?` | Updates quantity (validates stock) or removes if `quantity == 0`. |
| `DELETE` | `/cart/items/{cart_item_id}` | `STUDENT` | — | Removes line item from caller's cart. |
| `DELETE` | `/cart` | `STUDENT` | — | Clears entire cart. |

### 5.3 Pickup Slots (`/pickup-slots`)
| Method | Path | Access | Request / Query | Response / Notes |
|---|---|---|---|---|
| `GET` | `/pickup-slots` | `AUTH` | `date=YYYY-MM-DD`, `meal_window?`, `available_only=true` | Lists slots with `max_capacity`, `reserved_count`, `remaining_capacity`, and status. |
| `POST` | `/pickup-slots` | `ADMIN` | `slot_date`, `start_time`, `end_time`, `meal_window`, `max_capacity` | Creates pickup slot. `201` |
| `PATCH` | `/pickup-slots/{id}` | `ADMIN` | `max_capacity?`, `is_active?` | Adjusts capacity (rejects lowering below `reserved_count`). |

---

## 6. Orders & Fulfillment (`/orders`)

| Method | Path | Access | Request / Query | Response / Notes |
|---|---|---|---|---|
| `POST` | `/orders/checkout` | `STUDENT` | `pickup_slot_id`, `payment_method` (`CAMPUS_WALLET`/`UPI_SIM`/`PAY_AT_COUNTER`), `special_instructions?` | Atomic transaction: recomputes totals from DB, checks slot capacity & stock, deducts recipe inventory/portions, records `order_status_history`, clears cart, emits `ORDER_CREATED`. `201` |
| `GET` | `/orders/my` | `STUDENT` | `status?`, `page`, `page_size` | Caller's paginated order history. |
| `GET` | `/orders/{id}` | `AUTH` | — | Order detail + items + status timeline (`STUDENT` restricted to own orders; `ADMIN` sees all). |
| `POST` | `/orders/{id}/reorder` | `STUDENT` | — | Copies currently available items from a past order into caller's cart with summary of skipped unavailable items. |
| `POST` | `/orders/{id}/cancel` | `AUTH` | `reason?` | `STUDENT`: only own `PENDING` unpaid/counter orders. `ADMIN`: authorized cancellation from `PENDING`/`CONFIRMED` (restores stock inside transaction, logs audit). |
| `GET` | `/admin/orders` | `ADMIN` | `status?`, `pickup_slot_id?`, `delayed_only?`, `date?`, `search?`, `page`, `page_size` | Operational order queue with wait-age minutes & delay flag. |
| `PATCH` | `/admin/orders/{id}/status` | `ADMIN` | `status`, `note?` | Validates legal state transition (`PENDING→CONFIRMED→PREPARING→READY→COMPLETED`), writes history, notifies student, emits `ORDER_STATUS_CHANGED`. |

---

## 7. Feedback & Notifications

| Method | Path | Access | Request / Query | Response / Notes |
|---|---|---|---|---|
| `POST` | `/orders/{order_id}/feedback` | `STUDENT` | `rating` (1–5), `comment?`, `item_ratings?` | Only for caller's `COMPLETED` order; updates menu item rating averages. `201` |
| `GET` | `/feedback` | `ADMIN` | `rating?`, `menu_item_id?`, `page`, `page_size` | View all student feedback with sentiment/rating summary. |
| `GET` | `/notifications` | `AUTH` | `unread_only=false`, `type?`, `page`, `page_size` | Lists user's notifications (`ADMIN` also receives operational/AI alerts). |
| `PATCH` | `/notifications/{id}/read` | `AUTH` | — | Marks single notification read. |
| `POST` | `/notifications/read-all` | `AUTH` | — | Marks all caller notifications read. |

---

## 8. Admin Inventory, Recipes, Preparation & Wastage

### 8.1 Inventory (`/admin/inventory`)
| Method | Path | Access | Request / Query | Response / Notes |
|---|---|---|---|---|
| `GET` | `/admin/inventory` | `ADMIN` | `search?`, `low_stock_only?`, `expiring_days?`, `page`, `page_size` | Stock items with status badge (`OK`, `LOW`, `CRITICAL`, `EXPIRING_SOON`). |
| `POST` | `/admin/inventory` | `ADMIN` | `name`, `sku`, `unit`, `current_stock`, `reorder_level`, `max_stock`, `unit_cost`, `expiry_date?`, `supplier_name?` | Creates inventory item + initial ledger entry. `201` |
| `PATCH` | `/admin/inventory/{id}` | `ADMIN` | Metadata/threshold/expiry updates | Updates item properties (direct quantity changes must use `/adjust`). |
| `POST` | `/admin/inventory/{id}/adjust` | `ADMIN` | `change_type` (`RESTOCK`/`MANUAL_ADD`/`MANUAL_DEDUCT`/`CORRECTION`), `quantity`, `reason`, `unit_cost?` | Transactional stock update + immutable `inventory_transactions` row + emits `INVENTORY_ADJUSTED`. |
| `GET` | `/admin/inventory/{id}/transactions` | `ADMIN` | `page`, `page_size` | Full audited ledger for an ingredient. |

### 8.2 Recipes / BOM (`/admin/recipes`)
| Method | Path | Access | Request | Response / Notes |
|---|---|---|---|---|
| `GET` | `/admin/recipes/menu/{menu_item_id}` | `ADMIN` | — | Returns recipe ingredients, computed ingredient cost, gross margin %, and max producible servings. |
| `PUT` | `/admin/recipes/menu/{menu_item_id}` | `ADMIN` | `ingredients: [{ inventory_item_id, quantity_required, unit }]` | Replaces/updates BOM atomically; validates compatible units & non-negative quantities. |

### 8.3 Food Preparation Batches (`/admin/preparation`)
| Method | Path | Access | Request / Query | Response / Notes |
|---|---|---|---|---|
| `GET` | `/admin/preparation` | `ADMIN` | `date?`, `meal_window?`, `status?`, `page`, `page_size` | Lists planned, in-progress, and completed batches. |
| `POST` | `/admin/preparation` | `ADMIN` | `menu_item_id`, `batch_date`, `meal_window`, `planned_quantity`, `notes?` | Creates batch (`PLANNED`). `201` |
| `PATCH` | `/admin/preparation/{id}/status` | `ADMIN` | `status` (`IN_PROGRESS`/`COMPLETED`/`CANCELLED`), `actual_quantity?`, `remaining_quantity?` | Updates batch lifecycle; deducts recipe ingredients if transitioning to `COMPLETED` with configured deduction mode. |

### 8.4 Wastage Management (`/admin/wastage`)
| Method | Path | Access | Request / Query | Response / Notes |
|---|---|---|---|---|
| `GET` | `/admin/wastage` | `ADMIN` | `date_from?`, `date_to?`, `reason?`, `page`, `page_size` | Lists wastage logs with totals and reason breakdown. |
| `POST` | `/admin/wastage` | `ADMIN` | `source_type` (`MENU_ITEM`/`INVENTORY_ITEM`/`PREP_BATCH`), `menu_item_id?`, `inventory_item_id?`, `preparation_batch_id?`, `quantity`, `unit`, `reason`, `notes?` | Calculates financial loss from DB unit cost, records log, deducts linked stock/remaining batch, emits `WASTAGE_LOGGED`. `201` |
| `DELETE` | `/admin/wastage/{id}` | `ADMIN` | — | Soft-voids/reverses an erroneous entry with audit trail (never hard-deletes). |

---

## 9. Admin Dashboard, Reports & Settings

| Method | Path | Access | Request / Query | Response / Notes |
|---|---|---|---|---|
| `GET` | `/admin/dashboard` | `ADMIN` | `date=YYYY-MM-DD?` | Live KPIs: revenue, order counts by status, delayed orders, low-stock count, expiring count, wastage cost, top sellers, pending AI approvals, scheduler health. |
| `GET` | `/admin/reports/sales` | `ADMIN` | `date_from`, `date_to`, `group_by=day|category|item|hour` | Time-series & category revenue analytics. |
| `GET` | `/admin/reports/wastage` | `ADMIN` | `date_from`, `date_to` | Loss trend, waste-to-prep ratio, top wasted items & reasons. |
| `GET` | `/admin/reports/inventory` | `ADMIN` | — | Turnover, days-of-cover, reorder urgency & near-expiry value. |
| `GET` | `/admin/reports/forecasts` | `ADMIN` | `date_from?`, `date_to?`, `menu_item_id?` | Predicted vs. actual demand with MAE & RMSE metrics. |
| `GET` | `/admin/reports/export` | `ADMIN` | `report_type` (`sales`/`wastage`/`inventory`/`orders`), `date_from`, `date_to` | Streams downloadable CSV (`text/csv`). |
| `GET` | `/admin/settings` | `ADMIN` | — | Returns all configurable operational & AI settings. |
| `PATCH` | `/admin/settings` | `ADMIN` | Key-value updates validated per setting type | Updates settings and writes `audit_logs`. |
| `GET` | `/admin/audit-logs` | `ADMIN` | `entity_type?`, `action?`, `page`, `page_size` | Paginated security & operational audit log. |

---

## 10. AI Agent, Recommendations & Scheduler (`/ai`, `/admin/agent`)

### 10.1 Student AI Food Assistant
| Method | Path | Access | Request | Response / Notes |
|---|---|---|---|---|
| `POST` | `/ai/assistant/chat` | `STUDENT` | `message`, `session_id?` | Executes SmartCanteen Intelligent Manager using caller-scoped `READ_ONLY` tools; returns reply, suggested `menu_items`, `session_id`, and `run_id`. |
| `GET` | `/ai/assistant/history` | `STUDENT` | `session_id?`, `limit=50` | Returns caller's own conversation messages only. |

### 10.2 Admin Agent Console & Governance
| Method | Path | Access | Request / Query | Response / Notes |
|---|---|---|---|---|
| `POST` | `/admin/agent/chat` | `ADMIN` | `message`, `session_id?` | Runs SmartCanteen Intelligent Manager with admin analytical tools; consequential actions are staged (never silently executed). |
| `POST` | `/admin/agent/run-analysis` | `ADMIN` | `analysis_type` (`DEMAND`/`INVENTORY`/`PREPARATION`/`DELAYS`/`WASTAGE`/`FULL_CHECK`) | Manually invokes a safe scheduled analysis on demand (returns `run_id` & summary). |
| `GET` | `/admin/agent/runs` | `ADMIN` | `trigger_source?`, `status?`, `page`, `page_size` | Lists all orchestrator runs with duration, mode (`LLM`/`FALLBACK`), and summary. |
| `GET` | `/admin/agent/runs/{run_id}` | `ADMIN` | — | Full trace including ordered `agent_tool_calls`, inputs, outputs, and verification checks. |
| `GET` | `/admin/agent/recommendations` | `ADMIN` | `status?` (`PENDING_APPROVAL`/`APPROVED`/`REJECTED`/`EXECUTED`/`FAILED`), `type?`, `page`, `page_size` | Lists AI proposals with evidence metrics, projected waste/cost impact, and payload preview. |
| `POST` | `/admin/agent/recommendations/{id}/approve` | `ADMIN` | `decision_note?` | Re-validates preconditions, executes guarded tool inside DB transaction, verifies outcome, logs `audit_logs`. |
| `POST` | `/admin/agent/recommendations/{id}/reject` | `ADMIN` | `decision_note?` | Marks `REJECTED` with reviewer metadata; zero operational mutation occurs. |
| `GET` | `/admin/agent/scheduler` | `ADMIN` | — | Returns singleton scheduler status, configured jobs, next run times, and recent `scheduler_job_runs`. |
| `POST` | `/admin/agent/scheduler/{job_name}/trigger` | `ADMIN` | `force=false` | Triggers one registered job safely honoring idempotency rules unless explicitly forced for testing. |

---

## 11. Versioning & Documentation Policy

- All endpoints use `/api/v1` so breaking changes can introduce `/api/v2` without disrupting existing consumers.
- Request/response models are authored in `backend/app/schemas/` using Pydantic v2 and automatically exported via FastAPI OpenAPI.
- No secret keys, password hashes, or internal stack traces are ever included in API responses.
