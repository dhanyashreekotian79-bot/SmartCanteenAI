import { getStoredToken } from "@/services/api";
import type { AdminFeedbackSummary, FoodItemDetail, Order, PickupSlot } from "@/types/api";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "/api/v1";

async function adminReq<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers ?? {});
  const isFormData = init.body instanceof FormData;
  if (!isFormData && init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.error?.message) message = body.error.message;
    } catch {
      // ignore
    }
    throw new Error(message);
  }
  return (await res.json()) as T;
}

export interface IngredientDetailed {
  id: number;
  sku: string;
  name: string;
  unit: string;
  current_stock: string;
  reorder_level: string;
  max_stock: string;
  unit_cost: string;
  expiry_date?: string | null;
  last_restocked_date?: string | null;
  storage_info?: string | null;
  supplier_id?: number | null;
  supplier_name?: string | null;
  status: string;
  is_active: boolean;
}

export interface Supplier {
  id: number;
  name: string;
  contact_person?: string | null;
  email?: string | null;
  phone?: string | null;
  lead_time_days: number;
}

export interface InventoryTx {
  id: number;
  change_type: string;
  quantity_delta: string;
  stock_after: string;
  unit_cost_snapshot: string;
  reason?: string | null;
  created_at: string;
}

export interface RestockSuggestion {
  ingredient_id: number;
  sku: string;
  name: string;
  unit: string;
  current_stock: string;
  reorder_level: string;
  suggested_order_qty: string;
  estimated_cost: string;
  supplier_name?: string | null;
  urgency: string;
}

export interface RecipeDetail {
  food_item_id: number;
  food_item_name: string;
  selling_price: string;
  estimated_unit_cost: string;
  estimated_margin_percent: string;
  max_producible_servings?: number | null;
  lines: {
    ingredient_id: number;
    ingredient_name: string;
    sku: string;
    quantity_required: string;
    unit: string;
    unit_cost: string;
    line_cost: string;
    available_stock: string;
  }[];
}

export interface RecipeCalcLine {
  ingredient_id: number;
  ingredient_name: string;
  unit: string;
  required_total: string;
  available_stock: string;
  shortfall: string;
}

export interface PreparationItem {
  id: number;
  food_item_id: number;
  food_item_name: string;
  batch_date: string;
  meal_window: string;
  predicted_demand?: number | null;
  current_orders: number;
  recommended_quantity: number;
  planned_quantity: number;
  actual_quantity?: number | null;
  remaining_quantity: number;
  status: string;
  notes?: string | null;
}

export interface WastageSummary {
  daily_loss: string;
  daily_quantity: string;
  weekly_loss: string;
  weekly_quantity: string;
  by_reason: { reason: string; loss: number; quantity: number }[];
  items: {
    id: number;
    source_type: string;
    item_name: string;
    quantity: string;
    unit: string;
    reason: string;
    estimated_cost_loss: string;
    logged_date: string;
    logged_by_name: string;
    notes?: string | null;
  }[];
}

export interface AdminDashboardData {
  target_date: string;
  orders_today: number;
  sales_today: string;
  pending_orders: number;
  accepted_orders: number;
  preparing_orders: number;
  ready_orders: number;
  completed_orders: number;
  cancelled_orders: number;
  predicted_demand_today: number;
  wastage_today_cost: string;
  wastage_weekly_cost: string;
  low_stock_count: number;
  expiring_soon_count: number;
  pending_ai_approvals: number;
  agent_status: string;
  most_popular_items: { id: number; name: string; units_sold: number; revenue: number }[];
  least_popular_items: { id: number; name: string; units_sold: number; revenue: number }[];
  low_stock_alerts: IngredientDetailed[];
  daily_sales_chart: { label: string; sales: number; orders: number }[];
  weekly_sales_chart: { label: string; sales: number; orders: number }[];
  order_status_distribution: { status: string; count: number }[];
  inventory_status_chart: { status: string; count: number }[];
  wastage_chart: { reason: string; loss: number }[];
  recommendations: { id: string; title: string; category: string; priority: string; rationale: string }[];
  recent_activity: { id: number; action: string; entity: string; role: string; created_at: string }[];
}

export interface SettingItem {
  key: string;
  value: string;
  value_type: string;
  description: string;
  updated_at: string;
}

export interface AuditLogItem {
  id: number;
  actor_role: string;
  action: string;
  entity_type: string;
  entity_id?: string | null;
  details_json?: string | null;
  created_at: string;
}

export const adminApi = {
  dashboard: (targetDate?: string) =>
    adminReq<AdminDashboardData>(`/admin/dashboard${targetDate ? `?target_date=${targetDate}` : ""}`),

  createFood: (payload: Record<string, unknown>) =>
    adminReq<FoodItemDetail>("/admin/food-items", { method: "POST", body: JSON.stringify(payload) }),
  updateFood: (id: number, payload: Record<string, unknown>) =>
    adminReq<FoodItemDetail>(`/admin/food-items/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  setAvailability: (id: number, is_available: boolean, available_quantity?: number) =>
    adminReq<FoodItemDetail>(`/admin/food-items/${id}/availability`, {
      method: "PATCH",
      body: JSON.stringify({ is_available, available_quantity }),
    }),
  deactivateFood: (id: number) => adminReq<{ message: string }>(`/admin/food-items/${id}`, { method: "DELETE" }),
  uploadFoodImage: (id: number, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return adminReq<FoodItemDetail>(`/admin/food-items/${id}/image`, { method: "POST", body: fd });
  },

  orders: (params?: { status?: string; search?: string }) => {
    const q = new URLSearchParams();
    if (params?.status) q.set("status", params.status);
    if (params?.search) q.set("search", params.search);
    return adminReq<Order[]>(`/admin/orders?${q.toString()}`);
  },
  updateOrderStatus: (id: number, status: string, note?: string, mark_paid = false) =>
    adminReq<Order>(`/admin/orders/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status, note, mark_paid }),
    }),
  createSlot: (payload: Record<string, unknown>) =>
    adminReq<PickupSlot>("/admin/pickup-slots", { method: "POST", body: JSON.stringify(payload) }),
  updateSlot: (id: number, payload: Record<string, unknown>) =>
    adminReq<PickupSlot>(`/admin/pickup-slots/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),

  suppliers: () => adminReq<Supplier[]>("/admin/suppliers"),
  createSupplier: (payload: Record<string, unknown>) =>
    adminReq<Supplier>("/admin/suppliers", { method: "POST", body: JSON.stringify(payload) }),

  ingredients: () => adminReq<IngredientDetailed[]>("/admin/ingredients/detailed"),
  createIngredient: (payload: Record<string, unknown>) =>
    adminReq<IngredientDetailed>("/admin/ingredients", { method: "POST", body: JSON.stringify(payload) }),
  updateIngredient: (id: number, payload: Record<string, unknown>) =>
    adminReq<IngredientDetailed>(`/admin/ingredients/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),
  adjustIngredient: (id: number, payload: { change_type: string; quantity: number; reason: string; unit_cost?: number }) =>
    adminReq<IngredientDetailed>(`/admin/ingredients/${id}/adjust`, { method: "POST", body: JSON.stringify(payload) }),
  ingredientTransactions: (id: number) => adminReq<InventoryTx[]>(`/admin/ingredients/${id}/transactions`),
  restockSuggestions: () => adminReq<RestockSuggestion[]>("/admin/ingredients/restock-suggestions"),

  getRecipe: (foodId: number) => adminReq<RecipeDetail>(`/admin/recipes/${foodId}`),
  saveRecipe: (foodId: number, lines: { ingredient_id: number; quantity_required: number; unit: string }[]) =>
    adminReq<RecipeDetail>(`/admin/recipes/${foodId}`, { method: "PUT", body: JSON.stringify({ lines }) }),
  calcRecipe: (foodId: number, planned_quantity: number) =>
    adminReq<RecipeCalcLine[]>(`/admin/recipes/${foodId}/calculate`, {
      method: "POST",
      body: JSON.stringify({ planned_quantity }),
    }),

  preparations: (batchDate?: string) =>
    adminReq<PreparationItem[]>(`/admin/preparation${batchDate ? `?batch_date=${batchDate}` : ""}`),
  createPreparation: (payload: Record<string, unknown>) =>
    adminReq<PreparationItem>("/admin/preparation", { method: "POST", body: JSON.stringify(payload) }),
  updatePreparation: (id: number, payload: Record<string, unknown>) =>
    adminReq<PreparationItem>(`/admin/preparation/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),

  wastage: (dateFrom?: string, dateTo?: string) => {
    const q = new URLSearchParams();
    if (dateFrom) q.set("date_from", dateFrom);
    if (dateTo) q.set("date_to", dateTo);
    return adminReq<WastageSummary>(`/admin/wastage?${q.toString()}`);
  },
  logWastage: (payload: Record<string, unknown>) =>
    adminReq<WastageSummary["items"][number]>("/admin/wastage", { method: "POST", body: JSON.stringify(payload) }),

  report: (reportType: string, dateFrom: string, dateTo: string) =>
    adminReq<{ report_type: string; rows: Record<string, unknown>[]; total_revenue?: number; total_loss?: number }>(
      `/admin/reports?report_type=${reportType}&date_from=${dateFrom}&date_to=${dateTo}`
    ),
  exportCsv: async (reportType: string, dateFrom: string, dateTo: string) => {
    const token = getStoredToken();
    const res = await fetch(
      `${API_BASE}/admin/reports/export?report_type=${reportType}&date_from=${dateFrom}&date_to=${dateTo}`,
      { headers: token ? { Authorization: `Bearer ${token}` } : {} }
    );
    if (!res.ok) throw new Error("CSV export failed.");
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `smartcanteen-${reportType}-${dateFrom}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  },

  settings: () => adminReq<SettingItem[]>("/admin/settings"),
  updateSettings: (updates: Record<string, string>) =>
    adminReq<SettingItem[]>("/admin/settings", { method: "PATCH", body: JSON.stringify({ updates }) }),
  auditLogs: () => adminReq<AuditLogItem[]>("/admin/audit-logs"),
  feedback: (limit = 40) => adminReq<AdminFeedbackSummary>(`/admin/feedback?limit=${limit}`),
};
