from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardRemove,
)
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder
from config import ORDER_STATUSES


# ═══════════════════════════════════════════════════════════════════════════════
# UMUMIY
# ═══════════════════════════════════════════════════════════════════════════════

def kb_remove() -> ReplyKeyboardRemove:
    return ReplyKeyboardRemove()


# ═══════════════════════════════════════════════════════════════════════════════
# REGISTRATSIYA
# ═══════════════════════════════════════════════════════════════════════════════

def kb_phone() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="📱 Telefon raqamni yuborish", request_contact=True))
    builder.add(KeyboardButton(text="🔙 Bekor qilish"))
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=True)


# ═══════════════════════════════════════════════════════════════════════════════
# ASOSIY MENYU (oddiy user)
# ═══════════════════════════════════════════════════════════════════════════════

def kb_main() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="🔧 Ehtiyot qism so'rash"))
    builder.add(KeyboardButton(text="🚗 Avtomobillarim"))
    builder.add(KeyboardButton(text="👤 Profilim"))
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True)


# ═══════════════════════════════════════════════════════════════════════════════
# AVTOMOBIL
# ═══════════════════════════════════════════════════════════════════════════════

def kb_cars_menu() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="➕ Avtomobil qo'shish"))
    builder.add(KeyboardButton(text="📋 Ro'yxat"))
    builder.add(KeyboardButton(text="🔙 Ortga"))
    builder.adjust(2, 1)
    return builder.as_markup(resize_keyboard=True)


def kb_cancel() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="🔙 Bekor qilish"))
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True)


def ikb_car_list(cars: list, action: str = "delete") -> InlineKeyboardMarkup:
    """
    action='delete'  → avtomobil o'chirish uchun
    action='order'   → buyurtma berish uchun avtomobil tanlash
    """
    builder = InlineKeyboardBuilder()
    for car in cars:
        label = f"{car['brand']} {car['model']} ({car['year']})"
        if action == "delete":
            builder.add(InlineKeyboardButton(
                text=f"🗑 {label}",
                callback_data=f"del_car:{car['id']}"
            ))
        elif action == "order":
            builder.add(InlineKeyboardButton(
                text=f"🚗 {label}",
                callback_data=f"sel_car:{car['id']}"
            ))
    builder.adjust(1)
    return builder.as_markup()


# ═══════════════════════════════════════════════════════════════════════════════
# BUYURTMA
# ═══════════════════════════════════════════════════════════════════════════════

def kb_request_type() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="🔙 Bekor qilish"))
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True)


# ═══════════════════════════════════════════════════════════════════════════════
# ADMIN PANEL
# ═══════════════════════════════════════════════════════════════════════════════

def kb_admin() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="📊 Statistika"))
    builder.add(KeyboardButton(text="📦 Buyurtmalar"))
    builder.add(KeyboardButton(text="👨‍💼 Xodimlar"))
    builder.add(KeyboardButton(text="📢 Xabar tarqatish"))
    builder.add(KeyboardButton(text="📥 Excel yuklash"))
    builder.add(KeyboardButton(text="🏠 Asosiy menyu"))
    builder.adjust(2, 2, 2)
    return builder.as_markup(resize_keyboard=True)


def ikb_admin_orders(orders: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    from config import ORDER_STATUSES
    for o in orders[:20]:  # ko'p bo'lsa ham 20 ta
        status_emoji = ORDER_STATUSES.get(o["status"], o["status"])
        car_info = ""
        if o["brand"]:
            car_info = f" | {o['brand']} {o['model']}"
        builder.add(InlineKeyboardButton(
            text=f"#{o['id']} {o['full_name']}{car_info} — {status_emoji}",
            callback_data=f"order_detail:{o['id']}"
        ))
    builder.adjust(1)
    return builder.as_markup()


def ikb_order_status(order_id: int, current_status: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for key, label in ORDER_STATUSES.items():
        prefix = "✅ " if key == current_status else ""
        builder.add(InlineKeyboardButton(
            text=f"{prefix}{label}",
            callback_data=f"set_status:{order_id}:{key}"
        ))
    builder.add(InlineKeyboardButton(text="🔙 Ortga", callback_data="orders_list"))
    builder.adjust(2, 2, 2, 1)
    return builder.as_markup()


def ikb_employees(employees: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for emp in employees:
        name = emp["full_name"] or f"ID: {emp['tg_id']}"
        builder.add(InlineKeyboardButton(
            text=f"🗑 {name}",
            callback_data=f"del_emp:{emp['tg_id']}"
        ))
    builder.add(InlineKeyboardButton(
        text="➕ Xodim qo'shish",
        callback_data="add_employee"
    ))
    builder.adjust(1)
    return builder.as_markup()


def ikb_excel_export() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(text="👥 Foydalanuvchilar", callback_data="excel:users"))
    builder.add(InlineKeyboardButton(text="🚗 Avtomobillar",     callback_data="excel:cars"))
    builder.add(InlineKeyboardButton(text="📦 Buyurtmalar",      callback_data="excel:orders"))
    builder.adjust(1)
    return builder.as_markup()


# ═══════════════════════════════════════════════════════════════════════════════
# XODIM PANEL
# ═══════════════════════════════════════════════════════════════════════════════

def kb_employee() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="📥 Kelgan so'rovlar"))
    builder.add(KeyboardButton(text="📋 Shablonlar"))
    builder.add(KeyboardButton(text="🏠 Asosiy menyu"))
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True)


def kb_employee_chat() -> ReplyKeyboardMarkup:
    """Xodim chat rejimida ishlayotganida ko'rinadigan tugmalar."""
    builder = ReplyKeyboardBuilder()
    builder.add(KeyboardButton(text="📋 Shablonlar"))
    builder.add(KeyboardButton(text="✅ Chatni yopish"))
    builder.adjust(2)
    return builder.as_markup(resize_keyboard=True)


def ikb_new_order_for_employees(order_id: int) -> InlineKeyboardMarkup:
    """Yangi buyurtma kelganda xodimlarga ko'rsatiladigan tugma."""
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(
        text="✋ Qabul qilish",
        callback_data=f"accept_order:{order_id}"
    ))
    builder.adjust(1)
    return builder.as_markup()


def ikb_templates(templates: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for tmpl in templates:
        builder.add(InlineKeyboardButton(
            text=f"📝 {tmpl['title']}",
            callback_data=f"use_tmpl:{tmpl['id']}"
        ))
    builder.add(InlineKeyboardButton(text="➕ Yangi shablon", callback_data="add_template"))
    builder.add(InlineKeyboardButton(text="🗑 O'chirish",     callback_data="del_template_menu"))
    builder.adjust(1)
    return builder.as_markup()


def ikb_delete_templates(templates: list) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for tmpl in templates:
        builder.add(InlineKeyboardButton(
            text=f"🗑 {tmpl['title']}",
            callback_data=f"del_tmpl:{tmpl['id']}"
        ))
    builder.add(InlineKeyboardButton(text="🔙 Ortga", callback_data="back_templates"))
    builder.adjust(1)
    return builder.as_markup()


def ikb_orders_for_employee(orders: list) -> InlineKeyboardMarkup:
    """Xodimga ko'rsatiladigan buyurtmalar ro'yxati."""
    builder = InlineKeyboardBuilder()
    from config import ORDER_STATUSES
    for o in orders[:15]:
        status_label = ORDER_STATUSES.get(o["status"], o["status"])
        builder.add(InlineKeyboardButton(
            text=f"#{o['id']} — {o['full_name']} | {status_label}",
            callback_data=f"emp_order:{o['id']}"
        ))
    builder.adjust(1)
    return builder.as_markup()


def ikb_order_actions_employee(order_id: int, user_id: int) -> InlineKeyboardMarkup:
    """Xodim buyurtma ko'rganda ko'rsatiladigan amallar."""
    builder = InlineKeyboardBuilder()
    builder.add(InlineKeyboardButton(
        text="✋ Qabul qilish va javob berish",
        callback_data=f"accept_order:{order_id}"
    ))
    builder.adjust(1)
    return builder.as_markup()