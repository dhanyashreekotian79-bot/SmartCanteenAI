export type UserRole = "STUDENT" | "ADMIN";
export type DietaryType = "VEG" | "VEGAN" | "NON_VEG" | "EGG";

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
  };
}

export interface HealthResponse {
  status: string;
  app_name: string;
  version: string;
  environment: string;
  database_connected: boolean;
  scheduler_enabled: boolean;
}

export interface User {
  id: number;
  full_name: string;
  email: string;
  role: UserRole;
  student_code?: string | null;
  phone?: string | null;
  dietary_preference?: string | null;
  is_active: boolean;
  is_demo: boolean;
  last_login_at?: string | null;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  expires_in_seconds: number;
  user: User;
}

export interface FoodCategory {
  id: number;
  name: string;
  slug: string;
  description?: string | null;
  display_order: number;
  is_active: boolean;
}

export interface FoodItem {
  id: number;
  category_id: number;
  category?: {
    id: number;
    name: string;
    slug: string;
  } | null;
  name: string;
  slug: string;
  description?: string | null;
  price: string;
  dietary_type: DietaryType;
  allergens?: string | null;
  calories?: number | null;
  prep_time_minutes: number;
  image_url?: string | null;
  meal_windows: string;
  is_special: boolean;
  is_featured: boolean;
  is_available: boolean;
  available_quantity?: number | null;
  is_active: boolean;
  avg_rating: string;
  rating_count: number;
  created_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface AdminOverviewSummary {
  total_users: number;
  total_students: number;
  total_admins: number;
  total_food_categories: number;
  total_food_items: number;
  total_ingredients: number;
  total_suppliers: number;
  total_orders: number;
  database_engine: string;
}

export interface RecipeIngredientSummary {
  ingredient_id: number;
  ingredient_name: string;
  sku: string;
  quantity_required: string;
  unit: string;
}

export interface FoodItemDetail extends FoodItem {
  recipe_ingredients: RecipeIngredientSummary[];
}

export interface PickupSlot {
  id: number;
  slot_date: string;
  start_time: string;
  end_time: string;
  meal_window: string;
  max_capacity: number;
  reserved_count: number;
  remaining_capacity: number;
  is_active: boolean;
}

export interface CartItem {
  id: number;
  food_item_id: number;
  name: string;
  slug: string;
  image_url?: string | null;
  dietary_type: DietaryType;
  unit_price: string;
  quantity: number;
  line_total: string;
  prep_time_minutes: number;
  is_available: boolean;
  notes?: string | null;
}

export interface Cart {
  id: number;
  items: CartItem[];
  item_count: number;
  subtotal_amount: string;
  tax_rate_percent: string;
  tax_amount: string;
  total_amount: string;
}

export interface OrderItem {
  id: number;
  food_item_id: number;
  item_name_snapshot: string;
  unit_price_snapshot: string;
  quantity: number;
  line_total: string;
  notes?: string | null;
}

export interface OrderStatusHistoryItem {
  id: number;
  from_status?: string | null;
  to_status: string;
  note?: string | null;
  created_at: string;
}

export interface Feedback {
  id: number;
  order_id: number;
  user_id: number;
  food_item_id?: number | null;
  rating: number;
  comment?: string | null;
  created_at: string;
}

export type FeedbackCategory =
  | "GENERAL"
  | "FOOD_QUALITY"
  | "SERVICE"
  | "APP_EXPERIENCE"
  | "SUGGESTION";

export interface GeneralFeedback {
  id: number;
  user_id: number;
  category: FeedbackCategory;
  rating: number;
  comment?: string | null;
  created_at: string;
}

export interface AdminFeedbackItem {
  id: string;
  source: "DASHBOARD" | "ORDER";
  student_name: string;
  student_email: string;
  category: string;
  rating: number;
  comment?: string | null;
  order_number?: string | null;
  created_at: string;
}

export interface AdminFeedbackSummary {
  total_count: number;
  avg_rating: number;
  items: AdminFeedbackItem[];
}

export interface Order {
  id: number;
  order_number: string;
  user_id: number;
  pickup_slot: PickupSlot;
  status: "PENDING" | "CONFIRMED" | "PREPARING" | "READY" | "COMPLETED" | "CANCELLED";
  payment_method: string;
  payment_status: string;
  subtotal_amount: string;
  tax_amount: string;
  total_amount: string;
  special_instructions?: string | null;
  cancellation_reason?: string | null;
  placed_at: string;
  estimated_ready_at?: string | null;
  completed_at?: string | null;
  items: OrderItem[];
  status_history: OrderStatusHistoryItem[];
  feedback?: Feedback | null;
}

export interface NotificationRecord {
  id: number;
  notification_type: string;
  severity: "INFO" | "WARNING" | "CRITICAL" | "SUCCESS";
  title: string;
  message: string;
  related_entity_type?: string | null;
  related_entity_id?: number | null;
  is_read: boolean;
  created_at: string;
}

export interface NotificationListResponse {
  items: NotificationRecord[];
  unread_count: number;
  total: number;
}

export interface CanteenInfo {
  open_time: string;
  close_time: string;
  is_open: boolean;
  estimated_wait_minutes: number;
  cancellation_allowed_for_pending: boolean;
}

export interface StudentDashboard {
  active_orders: Order[];
  recent_orders: Order[];
  featured_items: FoodItem[];
  special_items: FoodItem[];
  recommended_items: FoodItem[];
  unread_notifications: number;
  total_orders_placed: number;
  estimated_kitchen_wait_minutes: number;
  canteen_info: CanteenInfo;
}

export interface AssistantToolUsed {
  tool_name: string;
  safety_level: string;
  duration_ms: number;
}

export interface AssistantChatResponse {
  session_id: string;
  run_id: number;
  reply: string;
  intent: string;
  tools_used: AssistantToolUsed[];
  suggested_items: FoodItem[];
}

export interface AssistantMessage {
  id: number;
  session_id: string;
  role: "USER" | "ASSISTANT";
  content: string;
  created_at: string;
}
