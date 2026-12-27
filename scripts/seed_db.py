"""Idempotent realistic college canteen seed script for SmartCanteen AI (DEV/DEMO ONLY).

Usage (from repository root):
    backend/.venv/Scripts/python.exe scripts/seed_db.py
"""

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path
import random
import sys

# Allow importing backend/app cleanly regardless of cwd
REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.orm import Session  # noqa: E402

from app.core.database import SessionLocal, init_db  # noqa: E402
from app.core.security import hash_password, utc_now  # noqa: E402
from app.models import (  # noqa: E402
    Feedback,
    FoodCategory,
    FoodItem,
    FoodPreparation,
    FoodWastage,
    Ingredient,
    InventoryTransaction,
    Notification,
    Order,
    OrderItem,
    OrderStatusHistory,
    PickupSlot,
    Recipe,
    Supplier,
    SystemSetting,
    User,
)
from app.utils.text import slugify  # noqa: E402

# ---------------------------------------------------------------------------
# Clearly labeled DEVELOPMENT / DEMO credentials (documented in README.md)
# NEVER use these credentials in a production deployment.
# ---------------------------------------------------------------------------
DEMO_USERS = [
    {
        "full_name": "Canteen Administrator (Demo)",
        "email": "admin@smartcanteen.demo",
        "password": "AdminDemo@2026",
        "role": "ADMIN",
        "student_code": None,
        "phone": "+91-9800000001",
        "dietary_preference": "VEG",
    },
    {
        "full_name": "Aarav Sharma (Demo Student)",
        "email": "aarav@smartcanteen.demo",
        "password": "StudentDemo@2026",
        "role": "STUDENT",
        "student_code": "STU-2026-001",
        "phone": "+91-9800000101",
        "dietary_preference": "VEG",
    },
    {
        "full_name": "Priya Nair (Demo Student)",
        "email": "priya@smartcanteen.demo",
        "password": "StudentDemo@2026",
        "role": "STUDENT",
        "student_code": "STU-2026-002",
        "phone": "+91-9800000102",
        "dietary_preference": "VEGAN",
    },
    {
        "full_name": "Rohan Verma (Demo Student)",
        "email": "rohan@smartcanteen.demo",
        "password": "StudentDemo@2026",
        "role": "STUDENT",
        "student_code": "STU-2026-003",
        "phone": "+91-9800000103",
        "dietary_preference": "NON_VEG",
    },
    {
        "full_name": "Meera Iyer (Demo Student)",
        "email": "meera@smartcanteen.demo",
        "password": "StudentDemo@2026",
        "role": "STUDENT",
        "student_code": "STU-2026-004",
        "phone": "+91-9800000104",
        "dietary_preference": "VEG",
    },
]

CATEGORIES = [
    ("Breakfast", "Warm morning staples and quick campus starts", 1),
    ("Lunch", "Wholesome thalis, rice bowls, and midday mains", 2),
    ("Snacks", "Light bites, rolls, and study-break favorites", 3),
    ("Beverages", "Fresh brews, chilled coolers, and energizing shakes", 4),
    ("Specials", "Chef-curated daily specials and seasonal campus plates", 5),
]

SUPPLIERS = [
    ("GreenValley Fresh Produce", "Kiran Patel", "orders@greenvalley.demo", "+91-9811112201", "Agri Market Rd, Sector 4", 1),
    ("Heritage Dairy Co-op", "Sunita Rao", "supply@heritagedairy.demo", "+91-9811112202", "Dairy Park, Industrial Area", 1),
    ("GoldenGrain Mills", "Deepak Joshi", "bulk@goldengrain.demo", "+91-9811112203", "Grain Yard, NH-48", 2),
    ("Campus Spice & Pantry", "Farhan Ali", "sales@campusspice.demo", "+91-9811112204", "Central Wholesale Hub", 3),
]


def _seed_users(db: Session) -> dict[str, User]:
    users_by_email: dict[str, User] = {}
    for entry in DEMO_USERS:
        existing = db.query(User).filter(User.email == entry["email"]).first()
        if existing is None:
            existing = User(
                full_name=entry["full_name"],
                email=entry["email"],
                password_hash=hash_password(entry["password"]),
                role=entry["role"],
                student_code=entry["student_code"],
                phone=entry["phone"],
                dietary_preference=entry["dietary_preference"],
                is_active=True,
                is_demo=True,
            )
            db.add(existing)
            db.flush()
        users_by_email[entry["email"]] = existing
    return users_by_email


def _seed_categories(db: Session) -> dict[str, FoodCategory]:
    cats: dict[str, FoodCategory] = {}
    for name, desc, order in CATEGORIES:
        slug = slugify(name)
        existing = db.query(FoodCategory).filter(FoodCategory.slug == slug).first()
        if existing is None:
            existing = FoodCategory(name=name, slug=slug, description=desc, display_order=order, is_active=True)
            db.add(existing)
            db.flush()
        cats[name] = existing
    return cats


def _seed_suppliers(db: Session) -> dict[str, Supplier]:
    suppliers: dict[str, Supplier] = {}
    for name, contact, email, phone, address, lead in SUPPLIERS:
        existing = db.query(Supplier).filter(Supplier.name == name).first()
        if existing is None:
            existing = Supplier(
                name=name,
                contact_person=contact,
                email=email,
                phone=phone,
                address=address,
                lead_time_days=lead,
                is_active=True,
            )
            db.add(existing)
            db.flush()
        suppliers[name] = existing
    return suppliers


def _seed_ingredients(db: Session, suppliers: dict[str, Supplier], admin: User) -> dict[str, Ingredient]:
    today = date.today()
    # (sku, name, unit, current_stock, reorder_level, max_stock, unit_cost, days_to_expiry, supplier_name)
    raw_items = [
        ("ING-RICE-01", "Basmati Rice", "kg", "28.000", "10.000", "60.000", "88.00", 180, "GoldenGrain Mills"),
        ("ING-FLR-01", "Whole Wheat Flour", "kg", "22.000", "8.000", "50.000", "46.00", 120, "GoldenGrain Mills"),
        ("ING-BATT-01", "Dosa Batter", "kg", "4.500", "6.000", "25.000", "55.00", 2, "GoldenGrain Mills"),  # Low + expiring
        ("ING-POHA-01", "Flattened Rice (Poha)", "kg", "7.000", "3.000", "18.000", "62.00", 90, "GoldenGrain Mills"),
        ("ING-DAL-01", "Toor Dal", "kg", "12.000", "5.000", "30.000", "135.00", 150, "GoldenGrain Mills"),
        ("ING-PANR-01", "Fresh Paneer", "kg", "3.200", "5.000", "18.000", "340.00", 3, "Heritage Dairy Co-op"),  # Low + expiring
        ("ING-MILK-01", "Toned Milk", "L", "14.000", "10.000", "40.000", "58.00", 2, "Heritage Dairy Co-op"),  # Near expiry
        ("ING-CURD-01", "Fresh Curd", "kg", "9.500", "4.000", "22.000", "72.00", 3, "Heritage Dairy Co-op"),
        ("ING-BTR-01", "Butter", "kg", "3.800", "2.000", "10.000", "480.00", 45, "Heritage Dairy Co-op"),
        ("ING-CHKN-01", "Boneless Chicken", "kg", "6.000", "5.000", "20.000", "260.00", 2, "GreenValley Fresh Produce"),
        ("ING-EGG-01", "Farm Eggs", "pcs", "140.000", "60.000", "300.000", "7.50", 10, "GreenValley Fresh Produce"),
        ("ING-POT-01", "Potatoes", "kg", "18.000", "8.000", "45.000", "28.00", 20, "GreenValley Fresh Produce"),
        ("ING-ONN-01", "Onions", "kg", "16.000", "7.000", "40.000", "34.00", 21, "GreenValley Fresh Produce"),
        ("ING-TOM-01", "Tomatoes", "kg", "5.500", "6.000", "25.000", "42.00", 4, "GreenValley Fresh Produce"),  # Low
        ("ING-SPIN-01", "Baby Spinach", "kg", "2.400", "2.000", "10.000", "60.00", 2, "GreenValley Fresh Produce"),
        ("ING-BRD-01", "Multigrain Bread Loaves", "pcs", "18.000", "12.000", "50.000", "45.00", 3, "GoldenGrain Mills"),
        ("ING-NOOD-01", "Hakka Noodles", "kg", "9.000", "4.000", "22.000", "95.00", 140, "Campus Spice & Pantry"),
        ("ING-OIL-01", "Refined Sunflower Oil", "L", "15.000", "5.000", "35.000", "142.00", 210, "Campus Spice & Pantry"),
        ("ING-TEA-01", "Assam Tea Leaves", "kg", "3.500", "1.500", "8.000", "420.00", 240, "Campus Spice & Pantry"),
        ("ING-COF-01", "Filter Coffee Blend", "kg", "1.800", "2.000", "8.000", "560.00", 180, "Campus Spice & Pantry"),  # Low
        ("ING-SUG-01", "Raw Cane Sugar", "kg", "12.000", "4.000", "30.000", "52.00", 300, "Campus Spice & Pantry"),
        ("ING-MINT-01", "Fresh Mint & Lemons", "kg", "3.000", "1.500", "8.000", "95.00", 4, "GreenValley Fresh Produce"),
    ]
    ingredients: dict[str, Ingredient] = {}
    for sku, name, unit, cur, reord, mx, cost, exp_days, sup_name in raw_items:
        existing = db.query(Ingredient).filter(Ingredient.sku == sku).first()
        if existing is None:
            existing = Ingredient(
                sku=sku,
                name=name,
                unit=unit,
                current_stock=Decimal(cur),
                reorder_level=Decimal(reord),
                max_stock=Decimal(mx),
                unit_cost=Decimal(cost),
                expiry_date=today + timedelta(days=exp_days),
                supplier_id=suppliers[sup_name].id,
                is_active=True,
            )
            db.add(existing)
            db.flush()
            db.add(
                InventoryTransaction(
                    ingredient_id=existing.id,
                    change_type="INITIAL",
                    quantity_delta=Decimal(cur),
                    stock_after=Decimal(cur),
                    unit_cost_snapshot=Decimal(cost),
                    reference_type="SEED",
                    reason="Initial development inventory baseline",
                    performed_by_user_id=admin.id,
                )
            )
        ingredients[sku] = existing
    return ingredients


def _seed_food_items_and_recipes(
    db: Session,
    cats: dict[str, FoodCategory],
    ings: dict[str, Ingredient],
) -> dict[str, FoodItem]:
    # (cat, name, desc, price, dietary, allergens, calories, prep_min, windows, is_special, is_featured, rating, count)
    menu_data = [
        ("Breakfast", "Masala Dosa", "Crisp golden rice crepe stuffed with spiced potato mash, served with fresh chutney and sambar.", "65.00", "VEGAN", "none", 360, 8, "BREAKFAST,SNACKS", False, True, "4.70", 42),
        ("Breakfast", "Indori Poha", "Light flattened rice tossed with turmeric, mustard seeds, onions, coriander, and crunchy sev.", "40.00", "VEGAN", "peanuts", 270, 6, "BREAKFAST", False, False, "4.40", 28),
        ("Breakfast", "Idli Sambar Plate", "Three steamed fluffy idlis paired with hot vegetable sambar and coconut chutney.", "45.00", "VEGAN", "none", 240, 5, "BREAKFAST", False, False, "4.50", 31),
        ("Breakfast", "Egg Bhurji Toast", "Spiced scrambled farm eggs served with buttered multigrain toast.", "60.00", "EGG", "eggs,gluten,dairy", 390, 9, "BREAKFAST,SNACKS", False, False, "4.30", 19),
        ("Lunch", "Paneer Butter Masala Bowl", "Creamy tomato-cashew paneer curry over fragrant basmati rice with kachumber salad.", "120.00", "VEG", "dairy,nuts", 540, 12, "LUNCH,DINNER", False, True, "4.80", 54),
        ("Lunch", "Campus Veg Thali", "Balanced midday plate with dal tadka, seasonal sabzi, 3 wheat rotis, jeera rice, and curd.", "100.00", "VEG", "gluten,dairy", 620, 10, "LUNCH,DINNER", False, True, "4.60", 63),
        ("Lunch", "Classic Chicken Curry Rice", "Homestyle spiced boneless chicken gravy paired with steamed basmati rice.", "140.00", "NON_VEG", "none", 580, 14, "LUNCH,DINNER", False, False, "4.65", 37),
        ("Lunch", "Dal Khichdi Comfort Bowl", "Slow-cooked moong-toor dal and rice finished with a hint of cumin ghee and pickle.", "85.00", "VEG", "dairy", 410, 8, "LUNCH,DINNER", False, False, "4.35", 22),
        ("Snacks", "Veg Hakka Noodles", "Wok-tossed noodles with crisp seasonal vegetables, soy glaze, and spring onions.", "80.00", "VEGAN", "gluten,soy", 430, 10, "SNACKS,DINNER", False, False, "4.45", 35),
        ("Snacks", "Grilled Paneer Spinach Sandwich", "Toasted multigrain sandwich filled with herbed paneer, baby spinach, and mint spread.", "75.00", "VEG", "gluten,dairy", 380, 7, "BREAKFAST,SNACKS", False, True, "4.55", 26),
        ("Snacks", "Crispy Potato Samosa Duo", "Two flaky spiced potato turnovers served warm with tangy tamarind chutney.", "30.00", "VEGAN", "gluten", 310, 4, "SNACKS", False, False, "4.50", 48),
        ("Beverages", "Masala Cutting Chai", "Freshly brewed Assam tea simmered with ginger, cardamom, and toned milk.", "20.00", "VEG", "dairy", 90, 4, "BREAKFAST,SNACKS,DINNER", False, False, "4.75", 71),
        ("Beverages", "South Indian Filter Coffee", "Rich aromatic decoction frothed smoothly with warm milk.", "30.00", "VEG", "dairy", 110, 4, "BREAKFAST,SNACKS", False, True, "4.85", 49),
        ("Beverages", "Fresh Mint Nimbu Pani", "Chilled campus lemonade crushed with garden mint leaves and roasted cumin.", "25.00", "VEGAN", "none", 65, 3, "LUNCH,SNACKS", False, False, "4.40", 33),
        ("Beverages", "Mango Lassi", "Velvety chilled curd yogurt blended with ripe sweet mango pulp.", "50.00", "VEG", "dairy", 210, 4, "LUNCH,SNACKS", False, False, "4.60", 29),
        ("Specials", "Harvest Millet Buddha Bowl", "Chef special nourishing bowl with spiced dal, roasted potatoes, fresh greens, and curd drizzle.", "130.00", "VEG", "dairy", 470, 12, "LUNCH,DINNER", True, True, "4.90", 18),
        ("Specials", "Smoky Chicken Tikka Wrap", "Char-grilled spiced chicken rolled in warm wheat wrap with mint yogurt slaw.", "135.00", "NON_VEG", "gluten,dairy", 490, 11, "LUNCH,SNACKS,DINNER", True, True, "4.75", 24),
        ("Specials", "Fresh Garden Spinach Poha Bowl", "Limited waste-smart special using crisp baby spinach folded into warm lemon poha.", "55.00", "VEGAN", "peanuts", 260, 6, "BREAKFAST,SNACKS", True, False, "4.50", 12),
    ]

    items: dict[str, FoodItem] = {}
    for cat, name, desc, price, dietary, allergens, cal, prep, windows, special, featured, rating, rcount in menu_data:
        slug = slugify(name)
        existing = db.query(FoodItem).filter(FoodItem.slug == slug).first()
        if existing is None:
            existing = FoodItem(
                category_id=cats[cat].id,
                name=name,
                slug=slug,
                description=desc,
                price=Decimal(price),
                dietary_type=dietary,
                allergens=allergens,
                calories=cal,
                prep_time_minutes=prep,
                image_url=f"/images/{slug}.jpg",
                meal_windows=windows,
                is_special=special,
                is_featured=featured,
                is_available=True,
                is_active=True,
                avg_rating=Decimal(rating),
                rating_count=rcount,
            )
            db.add(existing)
            db.flush()
        items[name] = existing

    # Bill of materials linking menu items to raw ingredients
    recipe_map = {
        "Masala Dosa": [("ING-BATT-01", "0.180"), ("ING-POT-01", "0.120"), ("ING-ONN-01", "0.050"), ("ING-OIL-01", "0.020")],
        "Indori Poha": [("ING-POHA-01", "0.100"), ("ING-ONN-01", "0.040"), ("ING-OIL-01", "0.015")],
        "Idli Sambar Plate": [("ING-BATT-01", "0.200"), ("ING-DAL-01", "0.060"), ("ING-TOM-01", "0.040")],
        "Egg Bhurji Toast": [("ING-EGG-01", "2.000"), ("ING-BRD-01", "0.150"), ("ING-BTR-01", "0.015"), ("ING-ONN-01", "0.030")],
        "Paneer Butter Masala Bowl": [("ING-PANR-01", "0.120"), ("ING-RICE-01", "0.130"), ("ING-TOM-01", "0.100"), ("ING-BTR-01", "0.020")],
        "Campus Veg Thali": [("ING-FLR-01", "0.120"), ("ING-RICE-01", "0.100"), ("ING-DAL-01", "0.070"), ("ING-CURD-01", "0.080")],
        "Classic Chicken Curry Rice": [("ING-CHKN-01", "0.160"), ("ING-RICE-01", "0.140"), ("ING-ONN-01", "0.060"), ("ING-TOM-01", "0.060")],
        "Dal Khichdi Comfort Bowl": [("ING-RICE-01", "0.110"), ("ING-DAL-01", "0.080"), ("ING-BTR-01", "0.010")],
        "Veg Hakka Noodles": [("ING-NOOD-01", "0.140"), ("ING-ONN-01", "0.050"), ("ING-OIL-01", "0.020")],
        "Grilled Paneer Spinach Sandwich": [("ING-BRD-01", "0.200"), ("ING-PANR-01", "0.080"), ("ING-SPIN-01", "0.050"), ("ING-BTR-01", "0.015")],
        "Crispy Potato Samosa Duo": [("ING-FLR-01", "0.080"), ("ING-POT-01", "0.120"), ("ING-OIL-01", "0.030")],
        "Masala Cutting Chai": [("ING-TEA-01", "0.008"), ("ING-MILK-01", "0.120"), ("ING-SUG-01", "0.015")],
        "South Indian Filter Coffee": [("ING-COF-01", "0.012"), ("ING-MILK-01", "0.140"), ("ING-SUG-01", "0.015")],
        "Fresh Mint Nimbu Pani": [("ING-MINT-01", "0.030"), ("ING-SUG-01", "0.020")],
        "Mango Lassi": [("ING-CURD-01", "0.180"), ("ING-SUG-01", "0.025")],
        "Harvest Millet Buddha Bowl": [("ING-DAL-01", "0.070"), ("ING-POT-01", "0.100"), ("ING-SPIN-01", "0.060"), ("ING-CURD-01", "0.060")],
        "Smoky Chicken Tikka Wrap": [("ING-CHKN-01", "0.140"), ("ING-FLR-01", "0.090"), ("ING-CURD-01", "0.040"), ("ING-ONN-01", "0.040")],
        "Fresh Garden Spinach Poha Bowl": [("ING-POHA-01", "0.100"), ("ING-SPIN-01", "0.060"), ("ING-MINT-01", "0.015")],
    }
    for item_name, pairs in recipe_map.items():
        food = items[item_name]
        for sku, qty in pairs:
            ing = ings[sku]
            exists = (
                db.query(Recipe.id)
                .filter(Recipe.food_item_id == food.id, Recipe.ingredient_id == ing.id)
                .first()
            )
            if exists is None:
                db.add(
                    Recipe(
                        food_item_id=food.id,
                        ingredient_id=ing.id,
                        quantity_required=Decimal(qty),
                        unit=ing.unit,
                    )
                )
    return items


def _seed_pickup_slots(db: Session) -> list[PickupSlot]:
    today = date.today()
    windows = [
        (time(8, 30), time(9, 0), "BREAKFAST", 20),
        (time(9, 0), time(9, 30), "BREAKFAST", 25),
        (time(12, 15), time(12, 45), "LUNCH", 30),
        (time(12, 45), time(13, 15), "LUNCH", 35),
        (time(13, 15), time(13, 45), "LUNCH", 25),
        (time(16, 30), time(17, 0), "SNACKS", 25),
        (time(19, 30), time(20, 0), "DINNER", 25),
    ]
    slots: list[PickupSlot] = []
    for day_offset in (0, 1):
        slot_date = today + timedelta(days=day_offset)
        for st, et, window, cap in windows:
            existing = (
                db.query(PickupSlot)
                .filter(
                    PickupSlot.slot_date == slot_date,
                    PickupSlot.start_time == st,
                    PickupSlot.end_time == et,
                )
                .first()
            )
            if existing is None:
                existing = PickupSlot(
                    slot_date=slot_date,
                    start_time=st,
                    end_time=et,
                    meal_window=window,
                    max_capacity=cap,
                    reserved_count=0,
                    is_active=True,
                )
                db.add(existing)
                db.flush()
            slots.append(existing)
    return slots


def _seed_orders_and_operations(
    db: Session,
    users: dict[str, User],
    items: dict[str, FoodItem],
    slots: list[PickupSlot],
) -> None:
    if db.query(Order.id).first() is not None:
        return  # Already seeded — preserve idempotency

    rng = random.Random(42)
    admin = users["admin@smartcanteen.demo"]
    students = [u for u in users.values() if u.role == "STUDENT"]
    all_foods = list(items.values())
    now = utc_now()
    today_slots = [s for s in slots if s.slot_date == date.today()]
    lunch_slot = next((s for s in today_slots if s.meal_window == "LUNCH"), slots[0])

    # Create 18 realistic historical & active orders across past 7 days + today
    statuses_seq = [
        ("COMPLETED", 6), ("COMPLETED", 5), ("COMPLETED", 5), ("COMPLETED", 4),
        ("COMPLETED", 4), ("COMPLETED", 3), ("COMPLETED", 3), ("COMPLETED", 2),
        ("COMPLETED", 2), ("COMPLETED", 1), ("COMPLETED", 1), ("COMPLETED", 1),
        ("COMPLETED", 0), ("READY", 0), ("PREPARING", 0), ("CONFIRMED", 0),
        ("PENDING", 0), ("PENDING", 0),
    ]
    for idx, (status, days_ago) in enumerate(statuses_seq, start=1):
        student = students[idx % len(students)]
        placed_at = now - timedelta(days=days_ago, hours=rng.randint(0, 6), minutes=rng.randint(5, 50))
        chosen_foods = rng.sample(all_foods, k=rng.randint(1, 3))
        subtotal = Decimal("0.00")
        order_items_to_add = []
        for f in chosen_foods:
            qty = rng.randint(1, 2)
            line_total = (f.price * qty).quantize(Decimal("0.01"))
            subtotal += line_total
            order_items_to_add.append((f, qty, line_total))

        tax = (subtotal * Decimal("0.05")).quantize(Decimal("0.01"))
        total = subtotal + tax
        order_number = f"SC-DEMO-{placed_at.strftime('%Y%m%d')}-{idx:04d}"
        payment_method = rng.choice(["CAMPUS_WALLET", "UPI_SIM", "PAY_AT_COUNTER"])
        payment_status = "PENDING" if payment_method == "PAY_AT_COUNTER" and status != "COMPLETED" else "PAID"

        order = Order(
            order_number=order_number,
            user_id=student.id,
            pickup_slot_id=lunch_slot.id,
            status=status,
            payment_method=payment_method,
            payment_status=payment_status,
            subtotal_amount=subtotal,
            tax_amount=tax,
            total_amount=total,
            placed_at=placed_at,
            estimated_ready_at=placed_at + timedelta(minutes=15),
            completed_at=(placed_at + timedelta(minutes=18)) if status == "COMPLETED" else None,
        )
        db.add(order)
        db.flush()

        for f, qty, line_total in order_items_to_add:
            db.add(
                OrderItem(
                    order_id=order.id,
                    food_item_id=f.id,
                    item_name_snapshot=f.name,
                    unit_price_snapshot=f.price,
                    quantity=qty,
                    line_total=line_total,
                )
            )

        db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=None,
                to_status="PENDING",
                changed_by_user_id=student.id,
                note="Order placed (demo seed)",
                created_at=placed_at,
            )
        )
        if status != "PENDING":
            db.add(
                OrderStatusHistory(
                    order_id=order.id,
                    from_status="PENDING",
                    to_status=status,
                    changed_by_user_id=admin.id,
                    note=f"Status progressed to {status} (demo seed)",
                    created_at=placed_at + timedelta(minutes=8),
                )
            )
        if status == "COMPLETED" and idx <= 6:
            first_food = order_items_to_add[0][0]
            db.add(
                Feedback(
                    order_id=order.id,
                    user_id=student.id,
                    food_item_id=first_food.id,
                    rating=rng.choice([4, 5, 5, 4]),
                    comment="Freshly prepared and right on pickup schedule!",
                )
            )

    # Update slot reserved count accurately for today's active demo orders
    lunch_slot.reserved_count = min(lunch_slot.max_capacity, 6)

    # Sample food preparation batches & wastage logs
    today = date.today()
    dosa = items["Masala Dosa"]
    thali = items["Campus Veg Thali"]
    paneer_bowl = items["Paneer Butter Masala Bowl"]

    db.add(
        FoodPreparation(
            food_item_id=dosa.id,
            batch_date=today,
            meal_window="BREAKFAST",
            planned_quantity=40,
            actual_quantity=40,
            remaining_quantity=4,
            status="COMPLETED",
            created_by_user_id=admin.id,
            notes="Morning breakfast service batch",
        )
    )
    db.add(
        FoodPreparation(
            food_item_id=thali.id,
            batch_date=today,
            meal_window="LUNCH",
            planned_quantity=55,
            actual_quantity=None,
            remaining_quantity=0,
            status="PLANNED",
            created_by_user_id=admin.id,
            notes="Midday peak batch",
        )
    )
    db.add(
        FoodWastage(
            source_type="FOOD_ITEM",
            food_item_id=paneer_bowl.id,
            quantity=Decimal("3.000"),
            unit="portions",
            reason="OVER_PREP",
            estimated_cost_loss=Decimal("240.00"),
            logged_date=today - timedelta(days=1),
            notes="Late afternoon demand dip after exam slot",
            logged_by_user_id=admin.id,
        )
    )
    db.add(
        Notification(
            user_id=admin.id,
            notification_type="LOW_STOCK",
            severity="WARNING",
            title="Low stock alert: Fresh Paneer & Dosa Batter",
            message="Seeded demo alert: multiple ingredients are below reorder threshold.",
            related_entity_type="ingredients",
            is_read=False,
        )
    )


def _seed_settings(db: Session, admin: User) -> None:
    defaults = [
        ("canteen_open_time", "07:30", "STRING", "Daily canteen opening time (HH:MM)"),
        ("canteen_close_time", "21:30", "STRING", "Daily canteen closing time (HH:MM)"),
        ("canteen_timezone", "Asia/Kolkata", "STRING", "Operational timezone for meal windows"),
        ("tax_rate_percent", "5.0", "FLOAT", "GST/Tax percentage applied at checkout"),
        ("order_delay_threshold_minutes", "15", "INT", "Minutes before a pending/preparing order triggers a delay alert"),
        ("low_stock_buffer_percent", "20", "INT", "Extra percentage safety cushion above reorder level"),
        ("expiry_alert_days", "3", "INT", "Days prior to expiry to flag ingredients"),
        ("prep_safety_buffer_percent", "10", "INT", "Safety buffer applied to demand forecast for batch sizing"),
        ("daily_wastage_alert_amount", "500.0", "FLOAT", "Daily wastage cost threshold triggering alert"),
        ("scheduler_enabled", "true", "BOOL", "Enable autonomous singleton background jobs"),
        ("llm_mode_enabled", "false", "BOOL", "Use external LLM when API key is configured; else deterministic fallback"),
    ]
    for key, value, val_type, desc in defaults:
        if db.query(SystemSetting).filter(SystemSetting.key == key).first() is None:
            db.add(
                SystemSetting(
                    key=key,
                    value=value,
                    value_type=val_type,
                    description=desc,
                    updated_by_user_id=admin.id,
                )
            )


def seed_all(db: Session | None = None) -> dict[str, int]:
    """Run idempotent full database seed and return final table counts."""
    init_db()
    owns_session = db is None
    session = db or SessionLocal()
    try:
        users = _seed_users(session)
        admin = users["admin@smartcanteen.demo"]
        cats = _seed_categories(session)
        suppliers = _seed_suppliers(session)
        ings = _seed_ingredients(session, suppliers, admin)
        foods = _seed_food_items_and_recipes(session, cats, ings)
        slots = _seed_pickup_slots(session)
        _seed_orders_and_operations(session, users, foods, slots)
        _seed_settings(session, admin)
        session.commit()

        return {
            "users": session.query(User).count(),
            "food_categories": session.query(FoodCategory).count(),
            "food_items": session.query(FoodItem).count(),
            "suppliers": session.query(Supplier).count(),
            "ingredients": session.query(Ingredient).count(),
            "recipes": session.query(Recipe).count(),
            "pickup_slots": session.query(PickupSlot).count(),
            "orders": session.query(Order).count(),
            "order_items": session.query(OrderItem).count(),
            "food_preparation": session.query(FoodPreparation).count(),
            "food_wastage": session.query(FoodWastage).count(),
            "feedback": session.query(Feedback).count(),
            "system_settings": session.query(SystemSetting).count(),
        }
    except Exception:
        session.rollback()
        raise
    finally:
        if owns_session:
            session.close()


if __name__ == "__main__":
    counts = seed_all()
    print("SmartCanteen AI demo seed completed successfully:")
    for table_name, count in counts.items():
        print(f"  - {table_name}: {count}")
    print("\nDEV/DEMO ACCOUNTS (for local testing ONLY):")
    print("  ADMIN   -> admin@smartcanteen.demo / AdminDemo@2026")
    print("  STUDENT -> aarav@smartcanteen.demo / StudentDemo@2026")
