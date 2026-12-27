import type {
  AdminOverviewSummary,
  ApiErrorEnvelope,
  AssistantChatResponse,
  AssistantMessage,
  AuthTokenResponse,
  Cart,
  Feedback,
  FeedbackCategory,
  FoodCategory,
  FoodItem,
  FoodItemDetail,
  GeneralFeedback,
  HealthResponse,
  NotificationListResponse,
  NotificationRecord,
  Order,
  PaginatedResponse,
  PickupSlot,
  StudentDashboard,
  User,
} from "@/types/api";

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "/api/v1";
const TOKEN_KEY = "smartcanteen_access_token";

type UnauthorizedListener = (code: string) => void;
let unauthorizedListener: UnauthorizedListener | null = null;

export function setUnauthorizedListener(listener: UnauthorizedListener | null): void {
  unauthorizedListener = listener;
}

export class ApiError extends Error {
  status: number;
  code: string;

  constructor(message: string, status: number, code = "API_ERROR") {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export function getStoredToken(): string | null {
  return sessionStorage.getItem(TOKEN_KEY) ?? localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null, rememberSession = true): void {
  sessionStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(TOKEN_KEY);
  if (token) {
    if (rememberSession) {
      localStorage.setItem(TOKEN_KEY, token);
    } else {
      sessionStorage.setItem(TOKEN_KEY, token);
    }
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers ?? {});
  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(
      "Could not reach the SmartCanteen AI backend server. Ensure FastAPI is running on port 8000.",
      0,
      "NETWORK_ERROR"
    );
  }

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    let code = "HTTP_ERROR";
    try {
      const body = (await res.json()) as Partial<ApiErrorEnvelope>;
      if (body.error?.message) message = body.error.message;
      if (body.error?.code) code = body.error.code;
    } catch {
      // keep fallback message
    }

    if (
      res.status === 401 &&
      (code === "TOKEN_EXPIRED" || code === "TOKEN_REVOKED" || code === "TOKEN_INVALID") &&
      path !== "/auth/login"
    ) {
      setStoredToken(null);
      unauthorizedListener?.(code);
    }

    throw new ApiError(message, res.status, code);
  }

  return (await res.json()) as T;
}

export const api = {
  health: () => request<HealthResponse>("/health"),

  register: (payload: {
    full_name: string;
    email: string;
    password: string;
    phone?: string;
    student_code?: string;
    dietary_preference?: string;
  }) => request<AuthTokenResponse>("/auth/register", { method: "POST", body: JSON.stringify(payload) }),

  login: (payload: { email: string; password: string; remember_me?: boolean }) =>
    request<AuthTokenResponse>("/auth/login", { method: "POST", body: JSON.stringify(payload) }),

  forgotPassword: (email: string) =>
    request<{ reset_configured: boolean; message: string }>("/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify({ email }),
    }),

  logout: () => request<{ message: string }>("/auth/logout", { method: "POST" }),

  me: () => request<User>("/auth/me"),

  categories: () => request<FoodCategory[]>("/categories"),

  foodItems: (params?: {
    search?: string;
    category_id?: number;
    dietary_type?: string;
    featured_only?: boolean;
    available_only?: boolean;
    min_price?: number;
    max_price?: number;
    sort_by?: string;
    sort_dir?: string;
    page?: number;
    page_size?: number;
  }) => {
    const query = new URLSearchParams();
    if (params?.search) query.set("search", params.search);
    if (params?.category_id) query.set("category_id", String(params.category_id));
    if (params?.dietary_type) query.set("dietary_type", params.dietary_type);
    if (params?.featured_only) query.set("featured_only", "true");
    if (params?.available_only) query.set("available_only", "true");
    if (params?.min_price !== undefined) query.set("min_price", String(params.min_price));
    if (params?.max_price !== undefined) query.set("max_price", String(params.max_price));
    if (params?.sort_by) query.set("sort_by", params.sort_by);
    if (params?.sort_dir) query.set("sort_dir", params.sort_dir);
    query.set("page", String(params?.page ?? 1));
    query.set("page_size", String(params?.page_size ?? 12));
    return request<PaginatedResponse<FoodItem>>(`/food-items?${query.toString()}`);
  },

  foodItemDetail: (id: number) => request<FoodItemDetail>(`/food-items/${id}`),

  studentDashboard: () => request<StudentDashboard>("/student/dashboard"),

  pickupSlots: () => request<PickupSlot[]>("/pickup-slots?available_only=true"),

  cart: () => request<Cart>("/cart"),

  addToCart: (payload: { food_item_id: number; quantity: number; notes?: string }) =>
    request<Cart>("/cart/items", { method: "POST", body: JSON.stringify(payload) }),

  updateCartItem: (cartItemId: number, payload: { quantity: number; notes?: string }) =>
    request<Cart>(`/cart/items/${cartItemId}`, { method: "PATCH", body: JSON.stringify(payload) }),

  removeCartItem: (cartItemId: number) =>
    request<Cart>(`/cart/items/${cartItemId}`, { method: "DELETE" }),

  clearCart: () => request<Cart>("/cart", { method: "DELETE" }),

  checkout: (payload: { pickup_slot_id: number; payment_method: string; special_instructions?: string }) =>
    request<Order>("/orders/checkout", { method: "POST", body: JSON.stringify(payload) }),

  myOrders: (params?: { status?: string; page?: number; page_size?: number }) => {
    const query = new URLSearchParams();
    if (params?.status) query.set("status", params.status);
    query.set("page", String(params?.page ?? 1));
    query.set("page_size", String(params?.page_size ?? 15));
    return request<PaginatedResponse<Order>>(`/orders/my?${query.toString()}`);
  },

  cancelOrder: (orderId: number, reason: string) =>
    request<Order>(`/orders/${orderId}/cancel`, { method: "POST", body: JSON.stringify({ reason }) }),

  reorder: (orderId: number) =>
    request<{ added_count: number; skipped_items: string[]; cart: Cart }>(`/orders/${orderId}/reorder`, {
      method: "POST",
    }),

  submitFeedback: (orderId: number, payload: { rating: number; comment?: string }) =>
    request<Feedback>(`/orders/${orderId}/feedback`, { method: "POST", body: JSON.stringify(payload) }),

  submitGeneralFeedback: (payload: { rating: number; category: FeedbackCategory; comment?: string }) =>
    request<GeneralFeedback>("/student/feedback", { method: "POST", body: JSON.stringify(payload) }),

  myGeneralFeedback: (limit = 10) =>
    request<GeneralFeedback[]>(`/student/feedback?limit=${limit}`),

  notifications: (unreadOnly = false) =>
    request<NotificationListResponse>(`/notifications?unread_only=${unreadOnly}`),

  markNotificationRead: (id: number) =>
    request<NotificationRecord>(`/notifications/${id}/read`, { method: "PATCH" }),

  markAllNotificationsRead: () =>
    request<{ message: string }>("/notifications/read-all", { method: "POST" }),

  assistantChat: (payload: { message: string; session_id?: string }) =>
    request<AssistantChatResponse>("/ai/assistant/chat", { method: "POST", body: JSON.stringify(payload) }),

  assistantHistory: (sessionId?: string) => {
    const qs = sessionId ? `?session_id=${encodeURIComponent(sessionId)}` : "";
    return request<AssistantMessage[]>(`/ai/assistant/history${qs}`);
  },

  adminOverview: () => request<AdminOverviewSummary>("/admin/overview"),
};
