import asyncio
import io
import os
from aiogram import Router, F, Bot
from aiogram.types import (
    Message, CallbackQuery,
    BufferedInputFile,
)
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext

import db
from config import ADMIN_IDS, SHOP_NAME, ORDER_STATUSES, BROADCAST_DELAY
from states import AdminStates, EmployeeChatStates, TemplateStates
from keyboards import (
    kb_admin, kb_employee, kb_employee_chat, kb_main, kb_cancel, kb_remove,
    ikb_admin_orders, ikb_order_status, ikb_employees,
    ikb_excel_export, ikb_templates, ikb_delete_templates,
    ikb_orders_for_employee, ikb_order_actions_employee,
    ikb_new_order_for_employees,
)

router = Router()


# ═══════════════════════════════════════════════════════════════════════════════
# YORDAMCHI FUNKSIYALAR
# ═══════════════════════════════════════════════════════════════════════════════

def is_admin(tg_id: int) -> bool:
    return tg_id in ADMIN_IDS


def is_staff(tg_id: int) -> bool:
    """Admin yoki xodim."""
    return tg_id in ADMIN_IDS or db.is_employee(tg_id)


def format_order_detail(order) -> str:
    """Buyurtma tafsilotlari matni."""
    car_info = "—"
    if order["brand"]:
        car_info = f"{order['brand']} {order['model']} ({order['year']})"

    status_label = ORDER_STATUSES.get(order["status"], order["status"])

    emp_info = "—"
    if order["employee_id"]:
        emp = db.get_employee(order["employee_id"])
        if emp:
            emp_info = emp["full_name"] or f"ID: {emp['tg_id']}"

    text = (
        f"📦 <b>Buyurtma #{order['id']}</b>\n"
        f"{'─' * 30}\n"
        f"👤 <b>Mijoz:</b> {order['full_name']}\n"
        f"📞 <b>Telefon:</b> {order['phone']}\n"
        f"🚗 <b>Avtomobil:</b> {car_info}\n"
        f"📊 <b>Status:</b> {status_label}\n"
        f"👨‍💼 <b>Xodim:</b> {emp_info}\n"
        f"📅 <b>Sana:</b> {order['created_at']}\n"
    )
    if order["request_text"]:
        text += f"\n📝 <b>So'rov:</b>\n{order['request_text']}\n"
    if order["voice_file"]:
        text += "\n🎤 <i>Ovozli xabar mavjud</i>\n"
    return text


# ═══════════════════════════════════════════════════════════════════════════════
# ADMIN — STATISTIKA
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(F.text == "📊 Statistika")
async def admin_statistics(message: Message) -> None:
    if not is_admin(message.from_user.id):
        return

    stats = db.get_statistics()

    text = (
        f"📊 <b>{SHOP_NAME} — Statistika</b>\n"
        f"{'═' * 30}\n\n"
        f"👥 <b>Foydalanuvchilar:</b> {stats['users']} ta\n"
        f"   ↳ Bugun yangi: +{stats['today_users']} ta\n\n"
        f"🚗 <b>Avtomobillar:</b> {stats['cars']} ta\n\n"
        f"📦 <b>Buyurtmalar:</b> {stats['orders']} ta\n"
        f"   ↳ Bugun: +{stats['today_orders']} ta\n\n"
        f"👨‍💼 <b>Xodimlar:</b> {stats['employees']} ta\n"
        f"💬 <b>Faol chatlar:</b> {stats['active_chats']} ta\n\n"
        f"{'─' * 30}\n"
        f"<b>Buyurtmalar holati:</b>\n"
        f"   🆕 Yangi: {stats['new']}\n"
        f"   ⚙️ Ishlanmoqda: {stats['processing']}\n"
        f"   ✅ Bajarildi: {stats['completed']}\n"
        f"   ❌ Bekor qilindi: {stats['cancelled']}\n"
    )
    await message.answer(text, reply_markup=kb_admin())


# ═══════════════════════════════════════════════════════════════════════════════
# ADMIN — BUYURTMALAR
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(F.text == "📦 Buyurtmalar")
async def admin_orders(message: Message) -> None:
    if not is_admin(message.from_user.id):
        return

    orders = db.get_orders_by_status()  # hammasi
    if not orders:
        await message.answer("📦 Hali buyurtma yo'q.", reply_markup=kb_admin())
        return

    await message.answer(
        f"📦 <b>Barcha buyurtmalar ({len(orders)} ta)</b>\n"
        f"Batafsil ko'rish uchun bosing:",
        reply_markup=ikb_admin_orders(orders)
    )


@router.callback_query(F.data == "orders_list")
async def orders_list_callback(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q", show_alert=True)
        return

    orders = db.get_orders_by_status()
    if not orders:
        await callback.message.edit_text("📦 Hali buyurtma yo'q.")
        return

    await callback.message.edit_text(
        f"📦 <b>Barcha buyurtmalar ({len(orders)} ta)</b>",
        reply_markup=ikb_admin_orders(orders)
    )


@router.callback_query(F.data.startswith("order_detail:"))
async def order_detail_callback(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q", show_alert=True)
        return

    order_id = int(callback.data.split(":")[1])
    order = db.get_order(order_id)
    if not order:
        await callback.answer("❗ Buyurtma topilmadi", show_alert=True)
        return

    text = format_order_detail(order)
    await callback.message.edit_text(
        text,
        reply_markup=ikb_order_status(order_id, order["status"])
    )


@router.callback_query(F.data.startswith("set_status:"))
async def set_order_status_callback(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q", show_alert=True)
        return

    parts = callback.data.split(":")
    order_id = int(parts[1])
    new_status = parts[2]

    if new_status not in ORDER_STATUSES:
        await callback.answer("❗ Noto'g'ri status", show_alert=True)
        return

    db.update_order_status(order_id, new_status)
    order = db.get_order(order_id)
    status_label = ORDER_STATUSES[new_status]

    await callback.answer(f"✅ Status: {status_label}", show_alert=False)
    await callback.message.edit_text(
        format_order_detail(order),
        reply_markup=ikb_order_status(order_id, new_status)
    )

    # Mijozga ham xabar berish
    try:
        await callback.bot.send_message(
            order["user_id"],
            f"📊 <b>Buyurtmangiz #{order_id} holati o'zgardi!</b>\n\n"
            f"Yangi holat: {status_label}"
        )
    except Exception:
        pass


# ═══════════════════════════════════════════════════════════════════════════════
# ADMIN — XODIMLAR
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(F.text == "👨‍💼 Xodimlar")
async def admin_employees(message: Message) -> None:
    if not is_admin(message.from_user.id):
        return

    employees = db.get_all_employees()
    text = f"👨‍💼 <b>Xodimlar ({len(employees)} ta)</b>\n\n"

    if employees:
        for emp in employees:
            name = emp["full_name"] or "Ism yo'q"
            text += f"• {name} — <code>{emp['tg_id']}</code>\n"
        text += "\n🗑 O'chirish yoki ➕ qo'shish uchun tugmalardan foydalaning:"
    else:
        text += "Hali xodim qo'shilmagan."

    await message.answer(text, reply_markup=ikb_employees(employees))


@router.callback_query(F.data == "add_employee")
async def add_employee_start(callback: CallbackQuery, state: FSMContext) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q", show_alert=True)
        return

    await callback.message.answer(
        "👨‍💼 <b>Yangi xodim qo'shish</b>\n\n"
        "Xodimning <b>Telegram ID</b>sini yuboring.\n\n"
        "<i>Telegram ID ni bilish uchun xodim @userinfobot ga /start yubora oladi</i>",
        reply_markup=kb_cancel()
    )
    await state.set_state(AdminStates.adding_employee)


@router.message(AdminStates.adding_employee, F.text)
async def add_employee_id(message: Message, state: FSMContext, bot: Bot) -> None:
    if not is_admin(message.from_user.id):
        return

    text = message.text.strip()

    if text == "🔙 Bekor qilish":
        await state.clear()
        await message.answer("Bekor qilindi.", reply_markup=kb_admin())
        return

    if not text.isdigit():
        await message.answer("❗ Telegram ID faqat raqamlardan iborat bo'lishi kerak:")
        return

    emp_tg_id = int(text)

    if emp_tg_id in ADMIN_IDS:
        await message.answer("❗ Bu foydalanuvchi allaqachon admin!")
        return

    if db.is_employee(emp_tg_id):
        await message.answer("❗ Bu foydalanuvchi allaqachon xodim!")
        return

    # Telegram dan ism olishga urinish
    full_name = None
    try:
        chat = await bot.get_chat(emp_tg_id)
        full_name = chat.full_name
    except Exception:
        pass

    result = db.add_employee(emp_tg_id, full_name)
    await state.clear()

    if result:
        name_display = full_name or f"ID: {emp_tg_id}"
        await message.answer(
            f"✅ Xodim qo'shildi!\n\n"
            f"👤 Ism: {name_display}\n"
            f"🆔 ID: <code>{emp_tg_id}</code>",
            reply_markup=kb_admin()
        )
        # Xodimga xabar berish
        try:
            await bot.send_message(
                emp_tg_id,
                f"🎉 Siz <b>{SHOP_NAME}</b> botida xodim sifatida qo'shildingiz!\n\n"
                f"/start bosing.",
            )
        except Exception:
            pass
    else:
        await message.answer("❗ Xodim qo'shishda xatolik.", reply_markup=kb_admin())


@router.callback_query(F.data.startswith("del_emp:"))
async def delete_employee_callback(callback: CallbackQuery) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q", show_alert=True)
        return

    emp_tg_id = int(callback.data.split(":")[1])
    emp = db.get_employee(emp_tg_id)

    if not emp:
        await callback.answer("❗ Xodim topilmadi", show_alert=True)
        return

    # Agar xodimning faol chati bo'lsa, yopish
    db.unlock_chat_by_employee(emp_tg_id)

    db.remove_employee(emp_tg_id)
    name = emp["full_name"] or f"ID: {emp_tg_id}"
    await callback.answer(f"✅ {name} o'chirildi", show_alert=True)

    # Xodimga xabar
    try:
        await callback.bot.send_message(
            emp_tg_id,
            f"ℹ️ Siz <b>{SHOP_NAME}</b> botidan xodimlar ro'yxatidan chiqarildingiz."
        )
    except Exception:
        pass

    # Ro'yxatni yangilash
    employees = db.get_all_employees()
    text = f"👨‍💼 <b>Xodimlar ({len(employees)} ta)</b>\n\n"
    if employees:
        for e in employees:
            n = e["full_name"] or "Ism yo'q"
            text += f"• {n} — <code>{e['tg_id']}</code>\n"
    else:
        text += "Xodim qolmadi."

    await callback.message.edit_text(text, reply_markup=ikb_employees(employees))


# ═══════════════════════════════════════════════════════════════════════════════
# ADMIN — BROADCAST (xabar tarqatish)
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(F.text == "📢 Xabar tarqatish")
async def broadcast_start(message: Message, state: FSMContext) -> None:
    if not is_admin(message.from_user.id):
        return

    await message.answer(
        "📢 <b>Xabar tarqatish</b>\n\n"
        "Barcha foydalanuvchilarga yuboriladigan xabarni yozing:\n\n"
        "<i>HTML formatlash ishlaydi: &lt;b&gt;qalin&lt;/b&gt;, &lt;i&gt;kursiv&lt;/i&gt;</i>",
        reply_markup=kb_cancel()
    )
    await state.set_state(AdminStates.broadcast_message)


@router.message(AdminStates.broadcast_message, F.text)
async def broadcast_send(message: Message, state: FSMContext, bot: Bot) -> None:
    if not is_admin(message.from_user.id):
        return

    if message.text == "🔙 Bekor qilish":
        await state.clear()
        await message.answer("Bekor qilindi.", reply_markup=kb_admin())
        return

    broadcast_text = message.text.strip()
    if len(broadcast_text) < 3:
        await message.answer("❗ Xabar juda qisqa:")
        return

    await state.clear()

    user_ids = db.get_all_user_ids()
    total = len(user_ids)

    progress_msg = await message.answer(
        f"📤 Yuborilmoqda... 0/{total}",
        reply_markup=kb_admin()
    )

    sent = 0
    failed = 0

    for i, tg_id in enumerate(user_ids):
        try:
            await bot.send_message(
                tg_id,
                f"📢 <b>{SHOP_NAME}</b>\n\n{broadcast_text}"
            )
            sent += 1
        except Exception:
            failed += 1

        await asyncio.sleep(BROADCAST_DELAY)

        # Har 20 ta da progress yangilash
        if (i + 1) % 20 == 0 or (i + 1) == total:
            try:
                await progress_msg.edit_text(
                    f"📤 Yuborilmoqda... {i+1}/{total}"
                )
            except Exception:
                pass

    db.save_broadcast(broadcast_text, sent)

    await message.answer(
        f"✅ <b>Broadcast yakunlandi!</b>\n\n"
        f"📨 Yuborildi: {sent} ta\n"
        f"❌ Muvaffaqiyatsiz: {failed} ta\n"
        f"📊 Jami: {total} ta",
        reply_markup=kb_admin()
    )


# ═══════════════════════════════════════════════════════════════════════════════
# ADMIN — EXCEL EXPORT
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(F.text == "📥 Excel yuklash")
async def excel_menu(message: Message) -> None:
    if not is_admin(message.from_user.id):
        return

    await message.answer(
        "📥 <b>Excel yuklab olish</b>\n\nQaysi ma'lumotni yuklash kerak?",
        reply_markup=ikb_excel_export()
    )


@router.callback_query(F.data.startswith("excel:"))
async def excel_export_callback(callback: CallbackQuery, bot: Bot) -> None:
    if not is_admin(callback.from_user.id):
        await callback.answer("❌ Ruxsat yo'q", show_alert=True)
        return

    export_type = callback.data.split(":")[1]
    await callback.answer("⏳ Tayyorlanmoqda...")

    try:
        import openpyxl
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
        from openpyxl.utils import get_column_letter
    except ImportError:
        await callback.message.answer("❗ openpyxl o'rnatilmagan!")
        return

    wb = openpyxl.Workbook()
    ws = wb.active

    # ── Stil funksiyalari ────────────────────────────────────────────────────

    header_font    = Font(bold=True, color="FFFFFF", size=11)
    header_fill    = PatternFill("solid", fgColor="2C3E50")
    center_align   = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left_align     = Alignment(horizontal="left",   vertical="center", wrap_text=True)
    thin_side      = Side(style="thin", color="BDBDBD")
    thin_border    = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    alt_fill       = PatternFill("solid", fgColor="F2F2F2")

    def set_header(ws, headers: list[str]) -> None:
        ws.append(headers)
        for col_num, _ in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_num)
            cell.font      = header_font
            cell.fill      = header_fill
            cell.alignment = center_align
            cell.border    = thin_border
        ws.row_dimensions[1].height = 22

    def style_rows(ws, start_row: int = 2) -> None:
        for row_idx, row in enumerate(ws.iter_rows(min_row=start_row), start=start_row):
            fill = alt_fill if row_idx % 2 == 0 else None
            for cell in row:
                cell.alignment = left_align
                cell.border    = thin_border
                if fill:
                    cell.fill = fill
            ws.row_dimensions[row_idx].height = 18

    def auto_width(ws) -> None:
        for col in ws.columns:
            max_len = 0
            col_letter = get_column_letter(col[0].column)
            for cell in col:
                if cell.value:
                    max_len = max(max_len, len(str(cell.value)))
            ws.column_dimensions[col_letter].width = min(max_len + 4, 40)

    # ── USERS ────────────────────────────────────────────────────────────────
    if export_type == "users":
        ws.title = "Foydalanuvchilar"
        set_header(ws, ["#", "Telegram ID", "Username", "Ism", "Telefon", "Ro'yxat sanasi"])

        users = db.get_all_users()
        for i, u in enumerate(users, 1):
            username = f"@{u['username']}" if u["username"] else "—"
            ws.append([
                i,
                u["tg_id"],
                username,
                u["full_name"],
                u["phone"],
                u["created_at"],
            ])

        style_rows(ws)
        auto_width(ws)
        filename = "users.xlsx"
        caption  = f"👥 Foydalanuvchilar ro'yxati — {len(users)} ta"

    # ── CARS ─────────────────────────────────────────────────────────────────
    elif export_type == "cars":
        ws.title = "Avtomobillar"
        set_header(ws, ["#", "ID", "Egasi", "Telefon", "Marka", "Model", "Yil", "Qo'shilgan sana"])

        cars = db.get_all_cars()
        for i, c in enumerate(cars, 1):
            ws.append([
                i,
                c["id"],
                c["full_name"],
                c["phone"],
                c["brand"],
                c["model"],
                c["year"],
                c["created_at"],
            ])

        style_rows(ws)
        auto_width(ws)
        filename = "cars.xlsx"
        caption  = f"🚗 Avtomobillar ro'yxati — {len(cars)} ta"

    # ── ORDERS ───────────────────────────────────────────────────────────────
    elif export_type == "orders":
        ws.title = "Buyurtmalar"
        set_header(ws, [
            "#", "ID", "Mijoz", "Telefon",
            "Avtomobil", "Yil", "So'rov",
            "Status", "Xodim", "Sana"
        ])

        orders = db.get_all_orders()
        for i, o in enumerate(orders, 1):
            car_info = f"{o['brand']} {o['model']}" if o["brand"] else "—"
            year     = o["year"] if o["year"] else "—"
            status   = ORDER_STATUSES.get(o["status"], o["status"])
            emp_name = "—"
            if o["employee_id"]:
                emp = db.get_employee(o["employee_id"])
                if emp:
                    emp_name = emp["full_name"] or str(emp["tg_id"])

            ws.append([
                i,
                o["id"],
                o["full_name"],
                o["phone"],
                car_info,
                year,
                o["request_text"] or "Ovozli xabar",
                status,
                emp_name,
                o["created_at"],
            ])

        style_rows(ws)
        auto_width(ws)
        filename = "orders.xlsx"
        caption  = f"📦 Buyurtmalar ro'yxati — {len(orders)} ta"

    else:
        await callback.message.answer("❗ Noto'g'ri tur.")
        return

    # Faylni yuborish
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    await callback.message.answer_document(
        BufferedInputFile(buf.read(), filename=filename),
        caption=caption
    )


# ═══════════════════════════════════════════════════════════════════════════════
# XODIM PANEL — ASOSIY
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(F.text == "📥 Kelgan so'rovlar")
async def employee_orders(message: Message) -> None:
    tg_id = message.from_user.id
    if not db.is_employee(tg_id) and not is_admin(tg_id):
        return

    # Yangi va qayta ishlash statusidagi buyurtmalar
    new_orders = db.get_orders_by_status("new")
    proc_orders = db.get_orders_by_status("processing")
    all_active = new_orders + proc_orders

    if not all_active:
        await message.answer(
            "📭 Hozircha yangi so'rov yo'q.",
            reply_markup=kb_employee()
        )
        return

    text = (
        f"📥 <b>Faol so'rovlar ({len(all_active)} ta)</b>\n\n"
        f"🆕 Yangi: {len(new_orders)} ta\n"
        f"⚙️ Ishlanmoqda: {len(proc_orders)} ta\n\n"
        "Batafsil ko'rish uchun bosing:"
    )
    await message.answer(text, reply_markup=ikb_orders_for_employee(all_active))


@router.callback_query(F.data.startswith("emp_order:"))
async def employee_order_detail(callback: CallbackQuery) -> None:
    tg_id = callback.from_user.id
    if not db.is_employee(tg_id) and not is_admin(tg_id):
        await callback.answer("❌ Ruxsat yo'q", show_alert=True)
        return

    order_id = int(callback.data.split(":")[1])
    order = db.get_order(order_id)
    if not order:
        await callback.answer("❗ Buyurtma topilmadi", show_alert=True)
        return

    # Faol chatni tekshirish — boshqa xodim olganmi?
    active = db.get_active_chat_by_user(order["user_id"])
    if active and active["employee_id"] != tg_id:
        emp = db.get_employee(active["employee_id"])
        emp_name = emp["full_name"] if emp and emp["full_name"] else f"ID: {active['employee_id']}"
        await callback.answer(
            f"⚠️ Bu mijoz bilan boshqa xodim ishlayapti:\n{emp_name}",
            show_alert=True
        )
        return

    text = format_order_detail(order)

    # Ovozli xabar ham bor bo'lsa
    if order["voice_file"]:
        await callback.message.answer_voice(
            order["voice_file"],
            caption=f"🎤 So'rov #{order_id} ovozli xabari"
        )

    await callback.message.edit_text(
        text,
        reply_markup=ikb_order_actions_employee(order_id, order["user_id"])
    )


# ═══════════════════════════════════════════════════════════════════════════════
# ANTI-CONFLICT SYSTEM + CHAT ROUTING
# ═══════════════════════════════════════════════════════════════════════════════

@router.callback_query(F.data.startswith("accept_order:"))
async def accept_order(callback: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    """
    Xodim buyurtmani qabul qiladi.
    Anti-conflict: agar boshqa xodim allaqachon olgan bo'lsa — rad etiladi.
    """
    tg_id = callback.from_user.id
    if not db.is_employee(tg_id) and not is_admin(tg_id):
        await callback.answer("❌ Ruxsat yo'q", show_alert=True)
        return

    order_id = int(callback.data.split(":")[1])
    order = db.get_order(order_id)

    if not order:
        await callback.answer("❗ Buyurtma topilmadi", show_alert=True)
        return

    if order["status"] in ("completed", "cancelled"):
        await callback.answer(
            f"❗ Bu buyurtma allaqachon {ORDER_STATUSES.get(order['status'])} holatida.",
            show_alert=True
        )
        return

    # ── ANTI-CONFLICT TEKSHIRUV ──────────────────────────────────────────────
    # 1. Bu xodimning o'zi boshqa chatda band emasmi?
    my_chat = db.get_active_chat_by_employee(tg_id)
    if my_chat and my_chat["user_id"] != order["user_id"]:
        other_order = db.get_order(my_chat["order_id"]) if my_chat["order_id"] else None
        other_info = f"so'rov #{my_chat['order_id']}" if other_order else "boshqa so'rov"
        await callback.answer(
            f"⚠️ Siz hozir {other_info} bilan band siz!\n"
            f"Avval joriy chatni yoping.",
            show_alert=True
        )
        return

    # 2. Bu userning chati allaqachon band emasmi?
    existing = db.get_active_chat_by_user(order["user_id"])
    if existing and existing["employee_id"] != tg_id:
        emp = db.get_employee(existing["employee_id"])
        emp_name = emp["full_name"] if emp and emp["full_name"] else f"ID: {existing['employee_id']}"
        await callback.answer(
            f"⚠️ Bu mijoz bilan hozir boshqa xodim ishlayapti:\n👤 {emp_name}",
            show_alert=True
        )
        return

    # ── CHATNI BAND QILISH ───────────────────────────────────────────────────
    locked = db.lock_chat(order["user_id"], tg_id, order_id)

    if not locked:
        # Yana bir bor tekshirish — race condition
        existing = db.get_active_chat_by_user(order["user_id"])
        if existing and existing["employee_id"] != tg_id:
            emp = db.get_employee(existing["employee_id"])
            emp_name = emp["full_name"] if emp and emp["full_name"] else f"ID: {existing['employee_id']}"
            await callback.answer(
                f"⚠️ Bu mijoz bilan boshqa xodim ishlayapti:\n👤 {emp_name}",
                show_alert=True
            )
            return

    # Statusni yangilash
    db.update_order_status(order_id, "processing", tg_id)

    # Xodimga chat rejimiga o'tish
    await state.set_state(EmployeeChatStates.chatting)
    await state.update_data(
        active_user_id=order["user_id"],
        active_order_id=order_id
    )

    car_info = "—"
    if order["brand"]:
        car_info = f"{order['brand']} {order['model']} ({order['year']})"

    emp = db.get_employee(tg_id)
    emp_name = emp["full_name"] if emp and emp["full_name"] else f"ID: {tg_id}"

    await callback.message.answer(
        f"✅ <b>So'rov #{order_id} qabul qilindi!</b>\n\n"
        f"👤 <b>Mijoz:</b> {order['full_name']}\n"
        f"📞 <b>Tel:</b> {order['phone']}\n"
        f"🚗 <b>Avtomobil:</b> {car_info}\n\n"
        f"💬 Endi siz mijozga to'g'ridan-to'g'ri javob berishingiz mumkin.\n"
        f"Yuborganingiz xabar mijozga boradi.\n\n"
        f"Chatni tugatish uchun <b>«✅ Chatni yopish»</b> ni bosing.",
        reply_markup=kb_employee_chat()
    )

    # Mijozga xabar berish
    try:
        await bot.send_message(
            order["user_id"],
            f"👨‍💼 <b>{SHOP_NAME}</b>\n\n"
            f"Xodimimiz <b>{emp_name}</b> so'rovingiz #{order_id} bilan "
            f"ishlay boshladi. Savol va javoblar uchun yozing:"
        )
    except Exception:
        pass

    # Boshqa xodimlar/adminlarga xabar — buyurtma band qilindi
    recipients: set[int] = set(ADMIN_IDS)
    for e in db.get_all_employees():
        recipients.add(e["tg_id"])
    recipients.discard(tg_id)  # o'ziga yuborma

    for rid in recipients:
        try:
            await bot.send_message(
                rid,
                f"ℹ️ So'rov #{order_id} — <b>{order['full_name']}</b>\n"
                f"Xodim <b>{emp_name}</b> tomonidan qabul qilindi."
            )
            await asyncio.sleep(0.05)
        except Exception:
            pass


# ═══════════════════════════════════════════════════════════════════════════════
# XODIM — CHAT REJIMIDA ISHLASH (mijozga javob yuborish)
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(EmployeeChatStates.chatting, F.text == "✅ Chatni yopish")
async def employee_close_chat(message: Message, state: FSMContext, bot: Bot) -> None:
    """Xodim chatni yopadi."""
    tg_id = message.from_user.id
    data  = await state.get_data()
    active_user_id  = data.get("active_user_id")
    active_order_id = data.get("active_order_id")

    await state.clear()
    db.unlock_chat_by_employee(tg_id)

    if active_order_id:
        db.update_order_status(active_order_id, "completed", tg_id)

    await message.answer(
        f"✅ Chat yopildi. So'rov #{active_order_id} bajarildi deb belgilandi.",
        reply_markup=kb_employee()
    )

    # Mijozga xabar
    if active_user_id:
        try:
            await bot.send_message(
                active_user_id,
                f"✅ <b>So'rovingiz #{active_order_id} yopildi.</b>\n\n"
                f"Xodimlarimiz bilan muloqot uchun rahmat!\n"
                f"Yangi so'rov uchun botga qaytishingiz mumkin.",
            )
        except Exception:
            pass


@router.message(EmployeeChatStates.chatting, F.text == "📋 Shablonlar")
async def employee_chat_templates(message: Message) -> None:
    """Chat paytida shablon tanlash."""
    templates = db.get_templates()
    if not templates:
        await message.answer("📋 Hali shablon yo'q.")
        return
    await message.answer(
        "📋 <b>Shablonlar</b>\nBirini tanlang:",
        reply_markup=ikb_templates(templates)
    )


@router.message(EmployeeChatStates.chatting)
async def employee_send_to_user(message: Message, state: FSMContext, bot: Bot) -> None:
    """
    Xodim chat rejimida yuborganini mijozga yo'naltiradi.
    CHAT ROUTING: faqat o'sha mijozga boradi.
    """
    tg_id = message.from_user.id
    data  = await state.get_data()
    active_user_id  = data.get("active_user_id")
    active_order_id = data.get("active_order_id")

    if not active_user_id:
        await message.answer("❗ Faol chat topilmadi. Chatni qaytadan oching.")
        return

    # Double-check: DB da hali ham bu xodimning chati bormi?
    active = db.get_active_chat_by_employee(tg_id)
    if not active or active["user_id"] != active_user_id:
        await state.clear()
        await message.answer(
            "❗ Chat holati o'zgarib ketdi. Qaytadan boshlang.",
            reply_markup=kb_employee()
        )
        return

    # Ovozli xabar
    if message.voice:
        try:
            await bot.send_voice(
                active_user_id,
                voice=message.voice.file_id,
                caption=f"🎤 Xodimdan — So'rov #{active_order_id}"
            )
            await message.answer("✅ Ovozli xabar mijozga yuborildi.")
        except Exception:
            await message.answer("❗ Xabarni yuborishda xatolik.")
        return

    # Rasm
    if message.photo:
        photo = message.photo[-1]
        caption = message.caption or ""
        try:
            await bot.send_photo(
                active_user_id,
                photo=photo.file_id,
                caption=f"📸 Xodimdan — {caption}"
            )
            await message.answer("✅ Rasm mijozga yuborildi.")
        except Exception:
            await message.answer("❗ Rasmni yuborishda xatolik.")
        return

    # Hujjat
    if message.document:
        try:
            await bot.send_document(
                active_user_id,
                document=message.document.file_id,
                caption=f"📄 Xodimdan — So'rov #{active_order_id}"
            )
            await message.answer("✅ Hujjat mijozga yuborildi.")
        except Exception:
            await message.answer("❗ Hujjatni yuborishda xatolik.")
        return

    # Matn
    if message.text:
        emp = db.get_employee(tg_id)
        emp_name = emp["full_name"] if emp and emp["full_name"] else "Xodim"
        try:
            await bot.send_message(
                active_user_id,
                f"💬 <b>{SHOP_NAME}</b>\n\n{message.text}"
            )
            await message.answer("✅ Xabar mijozga yuborildi.")
        except Exception:
            await message.answer("❗ Xabarni yuborishda xatolik.")
        return

    await message.answer("❗ Bu turdagi xabarni yuborish mumkin emas.")


# ═══════════════════════════════════════════════════════════════════════════════
# SHABLONLAR (xodim va admin uchun)
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(F.text == "📋 Shablonlar")
async def show_templates(message: Message, state: FSMContext) -> None:
    tg_id = message.from_user.id
    if not is_staff(tg_id):
        return

    templates = db.get_templates()
    if not templates:
        await message.answer(
            "📋 Hali shablon yo'q.\n\nQo'shish uchun tugmani bosing:",
            reply_markup=ikb_templates([])
        )
        return

    await message.answer(
        f"📋 <b>Shablonlar ({len(templates)} ta)</b>\nBirini tanlang:",
        reply_markup=ikb_templates(templates)
    )


@router.callback_query(F.data.startswith("use_tmpl:"))
async def use_template(callback: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    """Shablonni ishlatish — chat paytida mijozga yuborish."""
    tg_id       = callback.from_user.id
    template_id = int(callback.data.split(":")[1])
    tmpl        = db.get_template(template_id)

    if not tmpl:
        await callback.answer("❗ Shablon topilmadi", show_alert=True)
        return

    current_state = await state.get_state()

    if current_state == EmployeeChatStates.chatting:
        # Chat paytida — mijozga yuborish
        data = await state.get_data()
        active_user_id  = data.get("active_user_id")
        active_order_id = data.get("active_order_id")

        if active_user_id:
            try:
                await bot.send_message(
                    active_user_id,
                    f"💬 <b>{SHOP_NAME}</b>\n\n{tmpl['content']}"
                )
                await callback.answer("✅ Shablon mijozga yuborildi!", show_alert=False)
                await callback.message.answer(
                    f"✅ Yuborildi:\n\n{tmpl['content']}",
                    reply_markup=kb_employee_chat()
                )
            except Exception:
                await callback.answer("❗ Yuborishda xatolik", show_alert=True)
        else:
            await callback.answer("❗ Faol chat topilmadi", show_alert=True)
    else:
        # Chat paytida emas — faqat ko'rish
        await callback.answer(f"📝 {tmpl['title']}", show_alert=False)
        await callback.message.answer(
            f"📝 <b>{tmpl['title']}</b>\n\n{tmpl['content']}"
        )


@router.callback_query(F.data == "add_template")
async def add_template_start(callback: CallbackQuery, state: FSMContext) -> None:
    tg_id = callback.from_user.id
    if not is_staff(tg_id):
        await callback.answer("❌ Ruxsat yo'q", show_alert=True)
        return

    await callback.message.answer(
        "📝 <b>Yangi shablon qo'shish</b>\n\nShablon nomini kiriting:",
        reply_markup=kb_cancel()
    )
    await state.set_state(TemplateStates.waiting_title)


@router.message(TemplateStates.waiting_title, F.text)
async def template_title(message: Message, state: FSMContext) -> None:
    if message.text == "🔙 Bekor qilish":
        await state.clear()
        tg_id = message.from_user.id
        if is_admin(tg_id):
            await message.answer("Bekor qilindi.", reply_markup=kb_admin())
        else:
            await message.answer("Bekor qilindi.", reply_markup=kb_employee())
        return

    title = message.text.strip()
    if len(title) < 2 or len(title) > 50:
        await message.answer("❗ Nom 2-50 ta harfdan iborat bo'lishi kerak:")
        return

    await state.update_data(title=title)
    await message.answer(
        f"✅ Nom: <b>{title}</b>\n\nEndi shablon matnini kiriting:"
    )
    await state.set_state(TemplateStates.waiting_content)


@router.message(TemplateStates.waiting_content, F.text)
async def template_content(message: Message, state: FSMContext) -> None:
    if message.text == "🔙 Bekor qilish":
        await state.clear()
        tg_id = message.from_user.id
        if is_admin(tg_id):
            await message.answer("Bekor qilindi.", reply_markup=kb_admin())
        else:
            await message.answer("Bekor qilindi.", reply_markup=kb_employee())
        return

    content = message.text.strip()
    if len(content) < 3:
        await message.answer("❗ Matn juda qisqa:")
        return

    data = await state.get_data()
    title = data["title"]

    db.add_template(title, content)
    await state.clear()

    tg_id = message.from_user.id
    if is_admin(tg_id):
        await message.answer(
            f"✅ Shablon qo'shildi!\n\n📝 <b>{title}</b>\n{content}",
            reply_markup=kb_admin()
        )
    else:
        await message.answer(
            f"✅ Shablon qo'shildi!\n\n📝 <b>{title}</b>\n{content}",
            reply_markup=kb_employee()
        )


@router.callback_query(F.data == "del_template_menu")
async def delete_template_menu(callback: CallbackQuery) -> None:
    tg_id = callback.from_user.id
    if not is_staff(tg_id):
        await callback.answer("❌ Ruxsat yo'q", show_alert=True)
        return

    templates = db.get_templates()
    if not templates:
        await callback.answer("❗ Hali shablon yo'q", show_alert=True)
        return

    await callback.message.edit_text(
        "🗑 <b>O'chiriladigan shablonni tanlang:</b>",
        reply_markup=ikb_delete_templates(templates)
    )


@router.callback_query(F.data == "back_templates")
async def back_to_templates(callback: CallbackQuery) -> None:
    templates = db.get_templates()
    await callback.message.edit_text(
        f"📋 <b>Shablonlar ({len(templates)} ta)</b>",
        reply_markup=ikb_templates(templates)
    )


@router.callback_query(F.data.startswith("del_tmpl:"))
async def delete_template(callback: CallbackQuery) -> None:
    tg_id = callback.from_user.id
    if not is_staff(tg_id):
        await callback.answer("❌ Ruxsat yo'q", show_alert=True)
        return

    template_id = int(callback.data.split(":")[1])
    tmpl = db.get_template(template_id)

    if not tmpl:
        await callback.answer("❗ Shablon topilmadi", show_alert=True)
        return

    db.delete_template(template_id)
    await callback.answer(f"✅ «{tmpl['title']}» o'chirildi", show_alert=True)

    templates = db.get_templates()
    if templates:
        await callback.message.edit_text(
            "🗑 <b>O'chiriladigan shablonni tanlang:</b>",
            reply_markup=ikb_delete_templates(templates)
        )
    else:
        await callback.message.edit_text(
            "📋 Shablonlar yo'q.",
            reply_markup=ikb_templates([])
        )


# ═══════════════════════════════════════════════════════════════════════════════
# XODIM /start — O'z menyusiga yo'naltirish
# (Bu handler handlers.py dagi cmd_start bilan birgalikda ishlaydi)
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(Command("panel"))
async def employee_panel_cmd(message: Message, state: FSMContext) -> None:
    tg_id = message.from_user.id
    if not is_staff(tg_id):
        return

    await state.clear()
    if is_admin(tg_id):
        await message.answer("👨‍💼 <b>Admin panel</b>", reply_markup=kb_admin())
    else:
        await message.answer("👨‍💼 <b>Xodim panel</b>", reply_markup=kb_employee())


# ═══════════════════════════════════════════════════════════════════════════════
# ADMIN — BUYURTMALAR FILTR (status bo'yicha)
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(F.text.in_(["🆕 Yangi", "⚙️ Ishlanmoqda", "✅ Bajarildi", "❌ Bekor qilindi"]))
async def filter_orders_by_status(message: Message) -> None:
    if not is_admin(message.from_user.id):
        return

    reverse_map = {v: k for k, v in ORDER_STATUSES.items()}
    status = reverse_map.get(message.text)
    if not status:
        return

    orders = db.get_orders_by_status(status)
    if not orders:
        await message.answer(f"📭 {message.text} buyurtma yo'q.")
        return

    await message.answer(
        f"{message.text} buyurtmalar ({len(orders)} ta):",
        reply_markup=ikb_admin_orders(orders)
    )