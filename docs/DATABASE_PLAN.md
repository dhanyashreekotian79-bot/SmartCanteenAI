# SmartCanteen AI — Database Planning Document

**Document Version:** `1.0.0` (Phase 1 Baseline)  
**Primary DBMS:** SQLite 3 (WAL mode, `PRAGMA foreign_keys = ON`)  
**ORM:** SQLAlchemy 2.x (PostgreSQL-portable types & constraints)  
**Total Planned Entities:** 26 normalized tables (updated in Phase 2 implementation)

> [!NOTE]
> **Phase 2 Implemented Table Names:** During Phase 2 implementation, several table names were refined to match exact project naming: `food_categories`, `food_items`, `ingredients`, `suppliers`, `food_preparation`, `food_wastage`, `agent_logs`, `agent_approval_requests`, `demand_predictions`, `scheduled_job_runs`, plus `revoked_tokens` for server-side JWT logout invalidation. All 26 tables are implemented in `backend/app/models/` and migrated via Alembic revision `9dc819b0d4eb`.

---

## 1. Database Design Principles

1. **Third Normal Form (3NF):** Minimize duplication while preserving historical financial snapshots (e.g., `order_items.unit_price_snapshot` so later menu price edits never alter past receipts).
2. **Referential Integrity:** Every foreign key enforced by SQLite `PRAGMA foreign_keys = ON`.
3. **Auditability & Soft Deletion:** Orders, inventory ledgers, wastage records, agent runs, and audit logs are never hard-deleted. Menu items and categories use `is_active` flags.
4. **Atomic Monetary & Quantity Integrity:** Store prices/costs cleanly as `Numeric(10, 2)` (never ambiguous floats for billing math) and quantities as `Numeric(10, 3)` to support grams/liters/portions.
5. **UTC Timestamps:** Every table includes `created_at` (and `updated_at` where mutable) in UTC ISO-8601 format.
6. **Agent Governance Built-In:** Tool calls, recommendations, approvals, and scheduler idempotency are first-class relational tables.

---

## 2. Entity-Relationship Diagram (Core Domains)

```mermaid
erDiagram
    users ||--o{ carts : owns
    users ||--o{ orders : places
    users ||--o{ feedback : submits
    users ||--o{ notifications : receives
    users ||--o{ agent_messages : writes
    users ||--o{ ai_recommendations : reviews

    categories ||--o{ menu_items : groups
    menu_items ||--o{ recipes : requires
    inventory_items ||--o{ recipes : used_in
    inventory_items ||--o{ inventory_transactions : tracks
    menu_items ||--o{ preparation_batches : prepared_as
    menu_items ||--o{ wastage_logs : records
    inventory_items ||--o{ wastage_logs : records
    preparation_batches ||--o{ wastage_logs : records

    carts ||--o{ cart_items : contains
    menu_items ||--o{ cart_items : selected
    pickup_slots ||--o{ orders : schedules
    orders ||--|{ order_items : contains
    menu_items ||--o{ order_items : sold_as
    orders ||--o{ order_status_history : logs
    orders ||--o| feedback : rated_by

    menu_items ||--o{ demand_forecasts : predicts
    agent_runs ||--o{ agent_tool_calls : invokes
    agent_runs ||--o{ ai_recommendations : proposes
    agent_runs ||--o{ agent_messages : generates
```

---

## 3. Complete Table Specifications

### 3.1 Identity & Access

#### 1. `users`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | Surrogate key |
| `full_name` | `VARCHAR(120)` | NOT NULL | Display name |
| `email` | `VARCHAR(180)` | UNIQUE, NOT NULL, INDEX | Login identifier (lowercased) |
| `password_hash` | `VARCHAR(255)` | NOT NULL | Salted bcrypt hash |
| `role` | `VARCHAR(20)` | NOT NULL, CHECK (`STUDENT`, `ADMIN`) | Strict RBAC role |
| `student_code` | `VARCHAR(40)` | UNIQUE, NULL | Optional campus roll/ID |
| `phone` | `VARCHAR(25)` | NULL | Optional contact |
| `dietary_preference` | `VARCHAR(30)` | NULL | e.g., `VEG`, `VEGAN`, `NON_VEG`, `NONE` |
| `is_active` | `BOOLEAN` | NOT NULL, DEFAULT `true` | Account enable flag |
| `last_login_at` | `DATETIME` | NULL | Last successful login |
| `created_at` / `updated_at` | `DATETIME` | NOT NULL | Audit timestamps |

---

### 3.2 Menu, Inventory & Recipes

#### 2. `categories`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `name` | `VARCHAR(80)` | UNIQUE, NOT NULL | e.g., `Breakfast`, `Meals`, `Snacks`, `Beverages` |
| `description` | `TEXT` | NULL | Editorial subtitle |
| `display_order` | `INTEGER` | NOT NULL, DEFAULT `0` | UI ordering |
| `is_active` | `BOOLEAN` | NOT NULL, DEFAULT `true` | Soft disable |
| `created_at` / `updated_at` | `DATETIME` | NOT NULL | |

#### 3. `menu_items`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `category_id` | `INTEGER` | FK → `categories.id`, NOT NULL, INDEX | |
| `name` | `VARCHAR(120)` | NOT NULL, INDEX | Dish name |
| `slug` | `VARCHAR(140)` | UNIQUE, NOT NULL | URL-safe identifier |
| `description` | `TEXT` | NULL | Appealing description |
| `price` | `NUMERIC(10,2)` | NOT NULL, CHECK (`price >= 0`) | Selling price |
| `dietary_type` | `VARCHAR(20)` | NOT NULL, CHECK (`VEG`, `VEGAN`, `NON_VEG`, `EGG`) | Filter tag |
| `allergens` | `VARCHAR(255)` | NULL | Comma-separated or JSON array (e.g., `gluten,dairy,nuts`) |
| `calories` | `INTEGER` | NULL, CHECK (`calories >= 0`) | Optional nutrition |
| `prep_time_minutes` | `INTEGER` | NOT NULL, DEFAULT `10`, CHECK (`> 0`) | Typical prep duration |
| `image_url` | `VARCHAR(500)` | NULL | Food photography asset path/URL |
| `meal_windows` | `VARCHAR(100)` | NOT NULL, DEFAULT `'BREAKFAST,LUNCH,SNACKS,DINNER'` | Valid windows |
| `is_available` | `BOOLEAN` | NOT NULL, DEFAULT `true` | Live kitchen availability |
| `is_featured` | `BOOLEAN` | NOT NULL, DEFAULT `false` | Dashboard highlight |
| `is_active` | `BOOLEAN` | NOT NULL, DEFAULT `true` | Soft-archive flag |
| `avg_rating` | `NUMERIC(3,2)` | NOT NULL, DEFAULT `0.00` | Cached from `feedback` |
| `rating_count` | `INTEGER` | NOT NULL, DEFAULT `0` | Cached review count |
| `created_at` / `updated_at` | `DATETIME` | NOT NULL | |

#### 4. `inventory_items`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `sku` | `VARCHAR(40)` | UNIQUE, NOT NULL | e.g., `ING-RICE-01` |
| `name` | `VARCHAR(120)` | NOT NULL, INDEX | Ingredient name |
| `unit` | `VARCHAR(20)` | NOT NULL | e.g., `kg`, `g`, `L`, `ml`, `pcs` |
| `current_stock` | `NUMERIC(10,3)` | NOT NULL, CHECK (`>= 0`) | Live quantity on hand |
| `reorder_level` | `NUMERIC(10,3)` | NOT NULL, CHECK (`>= 0`) | Low-stock threshold |
| `max_stock` | `NUMERIC(10,3)` | NOT NULL, CHECK (`> 0`) | Storage capacity target |
| `unit_cost` | `NUMERIC(10,2)` | NOT NULL, CHECK (`>= 0`) | Cost per unit |
| `expiry_date` | `DATE` | NULL, INDEX | Earliest batch expiry |
| `supplier_name` | `VARCHAR(120)` | NULL | Optional supplier label |
| `is_active` | `BOOLEAN` | NOT NULL, DEFAULT `true` | |
| `created_at` / `updated_at` | `DATETIME` | NOT NULL | |

#### 5. `recipes` (Bill of Materials)
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `menu_item_id` | `INTEGER` | FK → `menu_items.id`, NOT NULL, INDEX | |
| `inventory_item_id` | `INTEGER` | FK → `inventory_items.id`, NOT NULL, INDEX | |
| `quantity_required` | `NUMERIC(10,3)` | NOT NULL, CHECK (`> 0`) | Amount per 1 portion |
| `unit` | `VARCHAR(20)` | NOT NULL | Matches ingredient unit |
| — | — | UNIQUE(`menu_item_id`, `inventory_item_id`) | One line per ingredient per dish |

#### 6. `inventory_transactions` (Immutable Ledger)
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `inventory_item_id` | `INTEGER` | FK → `inventory_items.id`, NOT NULL, INDEX | |
| `change_type` | `VARCHAR(30)` | NOT NULL | `INITIAL`, `RESTOCK`, `ORDER_DEDUCTION`, `ORDER_RESTORE`, `PREP_DEDUCTION`, `WASTAGE`, `MANUAL_ADD`, `MANUAL_DEDUCT`, `CORRECTION` |
| `quantity_delta` | `NUMERIC(10,3)` | NOT NULL | Signed (+ / -) |
| `stock_after` | `NUMERIC(10,3)` | NOT NULL | Resulting balance |
| `unit_cost_snapshot` | `NUMERIC(10,2)` | NOT NULL | Cost at transaction time |
| `reference_type` | `VARCHAR(30)` | NULL | e.g., `ORDER`, `PREP_BATCH`, `WASTAGE`, `RECOMMENDATION` |
| `reference_id` | `INTEGER` | NULL | Linked entity ID |
| `reason` | `TEXT` | NULL | Audit note |
| `performed_by_user_id` | `INTEGER` | FK → `users.id`, NULL | Null for system/seed |
| `created_at` | `DATETIME` | NOT NULL, INDEX | |

---

### 3.3 Ordering, Carts & Pickup Slots

#### 7. `pickup_slots`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `slot_date` | `DATE` | NOT NULL, INDEX | Service date |
| `start_time` | `TIME` | NOT NULL | e.g., `12:30` |
| `end_time` | `TIME` | NOT NULL | e.g., `12:45` |
| `meal_window` | `VARCHAR(20)` | NOT NULL | `BREAKFAST`, `LUNCH`, `SNACKS`, `DINNER` |
| `max_capacity` | `INTEGER` | NOT NULL, CHECK (`> 0`) | Max orders in slot |
| `reserved_count` | `INTEGER` | NOT NULL, DEFAULT `0`, CHECK (`>= 0 AND <= max_capacity`) | Enforced atomically |
| `is_active` | `BOOLEAN` | NOT NULL, DEFAULT `true` | |
| — | — | UNIQUE(`slot_date`, `start_time`, `end_time`) | Prevent duplicate slots |

#### 8. `carts`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `user_id` | `INTEGER` | FK → `users.id`, UNIQUE, NOT NULL | One active cart per student |
| `updated_at` | `DATETIME` | NOT NULL | |

#### 9. `cart_items`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `cart_id` | `INTEGER` | FK → `carts.id` ON DELETE CASCADE, NOT NULL | |
| `menu_item_id` | `INTEGER` | FK → `menu_items.id`, NOT NULL | |
| `quantity` | `INTEGER` | NOT NULL, CHECK (`> 0`) | |
| `notes` | `VARCHAR(255)` | NULL | Special instructions |
| `created_at` / `updated_at` | `DATETIME` | NOT NULL | |
| — | — | UNIQUE(`cart_id`, `menu_item_id`) | Merge duplicate adds |

#### 10. `orders`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `order_number` | `VARCHAR(30)` | UNIQUE, NOT NULL, INDEX | Human-readable e.g. `SC-20261227-0042` |
| `user_id` | `INTEGER` | FK → `users.id`, NOT NULL, INDEX | Student owner |
| `pickup_slot_id` | `INTEGER` | FK → `pickup_slots.id`, NOT NULL, INDEX | Chosen pickup slot |
| `status` | `VARCHAR(20)` | NOT NULL, INDEX | `PENDING`, `CONFIRMED`, `PREPARING`, `READY`, `COMPLETED`, `CANCELLED` |
| `payment_method` | `VARCHAR(25)` | NOT NULL | `CAMPUS_WALLET`, `UPI_SIM`, `PAY_AT_COUNTER` |
| `payment_status` | `VARCHAR(20)` | NOT NULL | `PAID`, `PENDING`, `REFUNDED` |
| `subtotal_amount` | `NUMERIC(10,2)` | NOT NULL | DB-calculated sum |
| `tax_amount` | `NUMERIC(10,2)` | NOT NULL, DEFAULT `0.00` | Configured tax |
| `total_amount` | `NUMERIC(10,2)` | NOT NULL | `subtotal + tax` |
| `special_instructions` | `TEXT` | NULL | Order-level note |
| `cancellation_reason` | `TEXT` | NULL | Populated when cancelled |
| `placed_at` | `DATETIME` | NOT NULL, INDEX | Creation timestamp |
| `estimated_ready_at` | `DATETIME` | NULL | Derived from slot/queue |
| `completed_at` | `DATETIME` | NULL | Completion timestamp |
| `updated_at` | `DATETIME` | NOT NULL | |

#### 11. `order_items`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `order_id` | `INTEGER` | FK → `orders.id`, NOT NULL, INDEX | |
| `menu_item_id` | `INTEGER` | FK → `menu_items.id`, NOT NULL | |
| `item_name_snapshot` | `VARCHAR(120)` | NOT NULL | Historical name |
| `unit_price_snapshot` | `NUMERIC(10,2)` | NOT NULL | Historical price |
| `quantity` | `INTEGER` | NOT NULL, CHECK (`> 0`) | |
| `line_total` | `NUMERIC(10,2)` | NOT NULL | `unit_price * quantity` |
| `notes` | `VARCHAR(255)` | NULL | |

#### 12. `order_status_history`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `order_id` | `INTEGER` | FK → `orders.id`, NOT NULL, INDEX | |
| `from_status` | `VARCHAR(20)` | NULL | Null for initial `PENDING` |
| `to_status` | `VARCHAR(20)` | NOT NULL | New status |
| `changed_by_user_id` | `INTEGER` | FK → `users.id`, NULL | Actor |
| `note` | `TEXT` | NULL | Optional transition note |
| `created_at` | `DATETIME` | NOT NULL | Exact transition time |

---

### 3.4 Kitchen Operations & Feedback

#### 13. `preparation_batches`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `menu_item_id` | `INTEGER` | FK → `menu_items.id`, NOT NULL, INDEX | |
| `batch_date` | `DATE` | NOT NULL, INDEX | |
| `meal_window` | `VARCHAR(20)` | NOT NULL | `BREAKFAST`, `LUNCH`, `SNACKS`, `DINNER` |
| `planned_quantity` | `INTEGER` | NOT NULL, CHECK (`> 0`) | Target portions |
| `actual_quantity` | `INTEGER` | NULL, CHECK (`>= 0`) | Actual cooked |
| `remaining_quantity` | `INTEGER` | NOT NULL, DEFAULT `0`, CHECK (`>= 0`) | Unsold portions left |
| `status` | `VARCHAR(20)` | NOT NULL | `PLANNED`, `IN_PROGRESS`, `COMPLETED`, `CANCELLED` |
| `source_recommendation_id` | `INTEGER` | FK → `ai_recommendations.id`, NULL | Traceability to AI |
| `created_by_user_id` | `INTEGER` | FK → `users.id`, NULL | |
| `notes` | `TEXT` | NULL | |
| `created_at` / `updated_at` | `DATETIME` | NOT NULL | |

#### 14. `wastage_logs`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `source_type` | `VARCHAR(20)` | NOT NULL | `MENU_ITEM`, `INVENTORY_ITEM`, `PREP_BATCH` |
| `menu_item_id` | `INTEGER` | FK → `menu_items.id`, NULL, INDEX | |
| `inventory_item_id` | `INTEGER` | FK → `inventory_items.id`, NULL, INDEX | |
| `preparation_batch_id` | `INTEGER` | FK → `preparation_batches.id`, NULL | |
| `quantity` | `NUMERIC(10,3)` | NOT NULL, CHECK (`> 0`) | Wasted amount |
| `unit` | `VARCHAR(20)` | NOT NULL | `portions`, `kg`, `L`, etc. |
| `reason` | `VARCHAR(25)` | NOT NULL, INDEX | `OVER_PREP`, `EXPIRED`, `SPOILED`, `DAMAGED`, `RETURNED` |
| `estimated_cost_loss` | `NUMERIC(10,2)` | NOT NULL, CHECK (`>= 0`) | Computed from recipe/unit cost |
| `logged_date` | `DATE` | NOT NULL, INDEX | Reporting date |
| `is_voided` | `BOOLEAN` | NOT NULL, DEFAULT `false` | Reversal flag |
| `notes` | `TEXT` | NULL | |
| `logged_by_user_id` | `INTEGER` | FK → `users.id`, NOT NULL | |
| `created_at` | `DATETIME` | NOT NULL | |

#### 15. `feedback`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `order_id` | `INTEGER` | FK → `orders.id`, UNIQUE, NOT NULL | One feedback per completed order |
| `user_id` | `INTEGER` | FK → `users.id`, NOT NULL, INDEX | |
| `menu_item_id` | `INTEGER` | FK → `menu_items.id`, NULL, INDEX | Primary rated dish (optional) |
| `rating` | `INTEGER` | NOT NULL, CHECK (`rating >= 1 AND rating <= 5`) | Star rating |
| `comment` | `TEXT` | NULL | Student review |
| `created_at` | `DATETIME` | NOT NULL | |

#### 16. `notifications`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `user_id` | `INTEGER` | FK → `users.id`, NOT NULL, INDEX | Recipient |
| `notification_type` | `VARCHAR(30)` | NOT NULL | `ORDER_UPDATE`, `ORDER_DELAY`, `LOW_STOCK`, `EXPIRY_ALERT`, `WASTAGE_ALERT`, `AI_RECOMMENDATION`, `SYSTEM` |
| `severity` | `VARCHAR(15)` | NOT NULL, DEFAULT `'INFO'` | `INFO`, `WARNING`, `CRITICAL`, `SUCCESS` |
| `title` | `VARCHAR(160)` | NOT NULL | Short headline |
| `message` | `TEXT` | NOT NULL | Details |
| `related_entity_type` | `VARCHAR(30)` | NULL | e.g., `ORDER`, `RECOMMENDATION` |
| `related_entity_id` | `INTEGER` | NULL | Deep-link target |
| `is_read` | `BOOLEAN` | NOT NULL, DEFAULT `false`, INDEX | |
| `created_at` | `DATETIME` | NOT NULL, INDEX | |

---

### 3.5 AI Agent, Forecasting, Governance & System Operations

#### 17. `demand_forecasts`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `menu_item_id` | `INTEGER` | FK → `menu_items.id`, NOT NULL, INDEX | |
| `forecast_date` | `DATE` | NOT NULL, INDEX | Target date |
| `meal_window` | `VARCHAR(20)` | NOT NULL | `BREAKFAST`, `LUNCH`, `SNACKS`, `DINNER` |
| `predicted_quantity` | `NUMERIC(10,2)` | NOT NULL, CHECK (`>= 0`) | Forecasted portions |
| `actual_quantity` | `INTEGER` | NULL | Backfilled after service for accuracy tracking |
| `model_name` | `VARCHAR(60)` | NOT NULL | e.g., `RandomForestRegressor` or `MovingAverageFallback` |
| `mae_score` | `NUMERIC(10,4)` | NULL | Model validation MAE |
| `rmse_score` | `NUMERIC(10,4)` | NULL | Model validation RMSE |
| `confidence_level` | `VARCHAR(15)` | NOT NULL, DEFAULT `'MEDIUM'` | `LOW`, `MEDIUM`, `HIGH` |
| `agent_run_id` | `INTEGER` | FK → `agent_runs.id`, NULL | Producing run |
| `created_at` | `DATETIME` | NOT NULL | |
| — | — | UNIQUE(`menu_item_id`, `forecast_date`, `meal_window`) | Upsert cleanly on rerun (idempotent) |

#### 18. `agent_runs`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `trigger_source` | `VARCHAR(20)` | NOT NULL, INDEX | `CHAT`, `EVENT`, `SCHEDULED`, `MANUAL` |
| `actor_user_id` | `INTEGER` | FK → `users.id`, NULL | Null for autonomous scheduler |
| `actor_role` | `VARCHAR(20)` | NOT NULL | `STUDENT`, `ADMIN`, `SYSTEM_AGENT` |
| `execution_mode` | `VARCHAR(20)` | NOT NULL | `LLM`, `DETERMINISTIC_FALLBACK` |
| `intent` | `VARCHAR(80)` | NOT NULL | Classified task/intent |
| `user_prompt` | `TEXT` | NULL | Original query (if chat) |
| `final_summary` | `TEXT` | NULL | Synthesized answer/outcome |
| `status` | `VARCHAR(20)` | NOT NULL, INDEX | `RUNNING`, `COMPLETED`, `PARTIAL`, `FAILED` |
| `duration_ms` | `INTEGER` | NULL | Execution time |
| `started_at` | `DATETIME` | NOT NULL, INDEX | |
| `completed_at` | `DATETIME` | NULL | |

#### 19. `agent_tool_calls`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `agent_run_id` | `INTEGER` | FK → `agent_runs.id` ON DELETE CASCADE, NOT NULL, INDEX | |
| `tool_name` | `VARCHAR(80)` | NOT NULL, INDEX | Registered Python tool name |
| `safety_level` | `VARCHAR(25)` | NOT NULL | `READ_ONLY`, `ADVISORY_WRITE`, `APPROVAL_REQUIRED` |
| `input_json` | `TEXT` | NOT NULL | Validated tool arguments (sanitized) |
| `output_json` | `TEXT` | NULL | Structured result summary |
| `execution_status` | `VARCHAR(20)` | NOT NULL | `SUCCESS`, `STAGED`, `BLOCKED`, `ERROR` |
| `verification_status` | `VARCHAR(20)` | NOT NULL | `VERIFIED`, `NOT_APPLICABLE`, `FAILED` |
| `verification_note` | `TEXT` | NULL | Evidence of post-execution check |
| `duration_ms` | `INTEGER` | NULL | |
| `created_at` | `DATETIME` | NOT NULL | |

#### 20. `ai_recommendations` (Human-in-the-Loop Approvals)
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `agent_run_id` | `INTEGER` | FK → `agent_runs.id`, NULL | Originating agent run |
| `recommendation_type` | `VARCHAR(40)` | NOT NULL, INDEX | `RESTOCK`, `PREP_BATCH`, `WASTE_REDUCTION`, `MENU_PROMO`, `MENU_AVAILABILITY`, `DELAY_MITIGATION` |
| `title` | `VARCHAR(160)` | NOT NULL | Clear action title |
| `rationale` | `TEXT` | NOT NULL | Evidence-backed reasoning |
| `action_tool_name` | `VARCHAR(80)` | NULL | Guarded tool executed upon approval |
| `action_payload_json` | `TEXT` | NULL | Exact parameters previewed to admin |
| `evidence_json` | `TEXT` | NULL | Metrics (stock, forecast, waste ratio, etc.) |
| `priority` | `VARCHAR(15)` | NOT NULL, DEFAULT `'MEDIUM'` | `LOW`, `MEDIUM`, `HIGH`, `CRITICAL` |
| `status` | `VARCHAR(25)` | NOT NULL, INDEX | `PENDING_APPROVAL`, `APPROVED`, `EXECUTED`, `REJECTED`, `FAILED`, `EXPIRED` |
| `dedupe_key` | `VARCHAR(120)` | UNIQUE, NULL | Prevents duplicate active proposals per window |
| `reviewed_by_user_id` | `INTEGER` | FK → `users.id`, NULL | Approving/rejecting `ADMIN` |
| `decision_note` | `TEXT` | NULL | Admin comment |
| `reviewed_at` | `DATETIME` | NULL | |
| `executed_at` | `DATETIME` | NULL | |
| `execution_result_json` | `TEXT` | NULL | Verification output post-execution |
| `created_at` / `updated_at` | `DATETIME` | NOT NULL | |

#### 21. `agent_messages`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `session_id` | `VARCHAR(64)` | NOT NULL, INDEX | Conversation thread ID |
| `user_id` | `INTEGER` | FK → `users.id`, NOT NULL, INDEX | Owner of chat thread |
| `portal` | `VARCHAR(20)` | NOT NULL | `STUDENT`, `ADMIN` |
| `role` | `VARCHAR(15)` | NOT NULL | `USER`, `ASSISTANT` |
| `content` | `TEXT` | NOT NULL | Message body |
| `metadata_json` | `TEXT` | NULL | Suggested item IDs, cited metrics |
| `agent_run_id` | `INTEGER` | FK → `agent_runs.id`, NULL | Linked execution trace |
| `created_at` | `DATETIME` | NOT NULL, INDEX | |

#### 22. `system_settings`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `key` | `VARCHAR(80)` | PK | e.g., `order_delay_threshold_minutes` |
| `value` | `TEXT` | NOT NULL | Serialized value |
| `value_type` | `VARCHAR(20)` | NOT NULL | `INT`, `FLOAT`, `BOOL`, `STRING`, `JSON` |
| `description` | `VARCHAR(255)` | NOT NULL | Admin UI helper text |
| `updated_by_user_id` | `INTEGER` | FK → `users.id`, NULL | |
| `updated_at` | `DATETIME` | NOT NULL | |

*Planned Default Settings:* `canteen_open_time`, `canteen_close_time`, `canteen_timezone`, `tax_rate_percent`, `order_delay_threshold_minutes`, `low_stock_buffer_percent`, `expiry_alert_days`, `prep_safety_buffer_percent`, `daily_wastage_alert_amount`, `scheduler_enabled`, `llm_mode_enabled`.

#### 23. `audit_logs`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `actor_user_id` | `INTEGER` | FK → `users.id`, NULL | Null for system jobs |
| `actor_role` | `VARCHAR(20)` | NOT NULL | |
| `action` | `VARCHAR(80)` | NOT NULL, INDEX | e.g., `ORDER_CANCELLED`, `RECOMMENDATION_APPROVED`, `SETTING_UPDATED` |
| `entity_type` | `VARCHAR(40)` | NOT NULL, INDEX | Affected table/domain |
| `entity_id` | `VARCHAR(40)` | NULL | Affected record ID |
| `details_json` | `TEXT` | NULL | Sanitized before/after summary |
| `created_at` | `DATETIME` | NOT NULL, INDEX | |

#### 24. `scheduler_job_runs` (Singleton Idempotency Ledger)
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `INTEGER` | PK, AI | |
| `job_name` | `VARCHAR(80)` | NOT NULL, INDEX | e.g., `job_daily_demand_analysis` |
| `window_key` | `VARCHAR(40)` | NOT NULL | e.g., `2026-12-27` or `2026-12-27T12:30` |
| `status` | `VARCHAR(20)` | NOT NULL | `RUNNING`, `SUCCESS`, `SKIPPED`, `FAILED` |
| `agent_run_id` | `INTEGER` | FK → `agent_runs.id`, NULL | Linked orchestrator run |
| `summary` | `TEXT` | NULL | Outcome message |
| `started_at` | `DATETIME` | NOT NULL | |
| `completed_at` | `DATETIME` | NULL | |
| — | — | UNIQUE(`job_name`, `window_key`) | Hard DB guarantee against duplicate execution |

---

## 4. Indexing Strategy Summary

Composite and single-column indexes are planned on high-frequency access paths:
- `orders(user_id, placed_at DESC)` — Fast student order history.
- `orders(status, placed_at ASC)` — Fast admin live queue & delay monitor.
- `orders(pickup_slot_id, status)` — Fast slot utilization lookup.
- `menu_items(category_id, is_active, is_available)` — Fast browsing filters.
- `inventory_items(current_stock, reorder_level)` & `inventory_items(expiry_date)` — Fast low-stock & expiry scans.
- `notifications(user_id, is_read, created_at DESC)` — Fast unread bell badge & inbox.
- `wastage_logs(logged_date, reason)` — Fast analytics & waste trend charts.
- `demand_forecasts(forecast_date, meal_window, menu_item_id)` — Fast prep calculations & upserts.
- `ai_recommendations(status, priority, created_at DESC)` — Fast admin approval queue.

---

## 5. Seed Data Strategy (Phase 2)

An idempotent script (`scripts/seed_db.py`) will populate realistic operational data so every chart, AI module, and approval workflow runs on live database records immediately:
- 1 `ADMIN` account + 3 `STUDENT` demo accounts (credentials documented in `README.md`, never hardcoded secrets in prod).
- 5 menu categories & 16–20 diverse campus food items with curated imagery, dietary tags, allergens, nutrition, and pricing.
- 25+ `inventory_items` (including deliberate low-stock & near-expiry examples to trigger real AI alerts).
- Complete `recipes` (BOM) mapping menu items to ingredients.
- Rolling 30 days of realistic historical `orders`, `order_items`, `order_status_history`, `preparation_batches`, `wastage_logs`, and `feedback` — exhibiting clear weekday vs. weekend and breakfast/lunch/snack peaks so Scikit-learn forecasts learn genuine patterns.
- Upcoming pickup slots for today and tomorrow.
- Baseline `system_settings`.

---

## 6. Backup & Migration Plan

- SQLite file stored outside VCS (`backend/data/smartcanteen.db`, gitignored).
- Schema initialization & future alterations tracked in `backend/migrations/` (Alembic or versioned SQLAlchemy migration scripts introduced in Phase 2).
- Simple backup helper script (`scripts/backup_db.py`) using SQLite's safe online `.backup()` API so WAL snapshots are always consistent.
