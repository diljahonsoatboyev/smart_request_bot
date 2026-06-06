import asyncio
from aiogram import Router, F, Bot
from aiogram.types import (
    Message, CallbackQuery,
    ContentType,
)
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext

import db
from config import ADMIN_IDS, SHOP_NAME, ORDER_STATUSES
from states import RegStates, CarStates, OrderStates
from keyboards import (
    kb_main, kb_phone, kb_cancel, kb_remove,
    kb_cars_menu, kb_request_type,
    ikb_car_list, ikb_new_order_for_employees,
)

router = Router()


# ───────────────────────────────────────────────────────────────────────────────
# YORDAMCHI FUNKSIYALAR
# ───────────────────────────────────────────────────────────────────────────────

async def notify_staff(bot: Bot, text: str, order_id: int) -> None:
    """Barcha admin va xodimlarga yangi buyurtma haqida xabar yuboradi."""
    from keyboards import ikb_new_order_for_employees
    kb = ikb_new_order_for_employees(order_id)

    recipients: set[int] = set(ADMIN_IDS)
    for emp in db.get_all_employees():
        recipients.add(emp["tg_id"])

    for tg_id in recipients:
        try:
            await bot.send_message(tg_id, text, reply_markup=kb)
            await asyncio.sleep(0.05)
        except Exception:
            pass


def format_order_notification(order: db.sqlite3.Row) -> str:
    """Buyurtma haqida xodim/adminga yuboriladigan xabar matni."""
    car_info = "—"
    if order["brand"]:
        car_info = f"{order['brand']} {order['model']} ({order['year']})"

    text = (
        f"🔔 <b>Yangi so'rov #{order['id']}</b>\n\n"
        f"👤 <b>Ism:</b> {order['full_name']}\n"
        f"📞 <b>Telefon:</b> {order['phone']}\n"
        f"🚗 <b>Avtomobil:</b> {car_info}\n"
    )
    if order["request_text"]:
        text += f"\n📝 <b>So'rov:</b>\n{order['request_text']}\n"
    if order["voice_file"]:
        text += "\n🎤 <i>Ovozli xabar ham yuborildi</i>\n"
    return text


# ───────────────────────────────────────────────────────────────────────────────
# /start — SALOMLASHISH VA REGISTRATSIYA
# ───────────────────────────────────────────────────────────────────────────────

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    tg_id = message.from_user.id

    # Admin yoki xodimmi?
    from config import ADMIN_IDS
    is_admin = tg_id in ADMIN_IDS
    is_emp   = db.is_employee(tg_id)

    if db.user_exists(tg_id):
        user = db.get_user(tg_id)
        greeting = (
            f"👋 Xush kelibsiz, <b>{user['full_name']}</b>!\n\n"
            f"🏪 <b>{SHOP_NAME}</b> botiga qayta kirdingiz.\n"
            f"Quyidagi menyudan foydalaning:"
        )
        if is_admin:
            from keyboards import kb_admin
            await message.answer(greeting, reply_markup=kb_admin())
        elif is_emp:
            from keyboards import kb_employee
            await message.answer(greeting, reply_markup=kb_employee())
        else:
            await message.answer(greeting, reply_markup=kb_main())
        return

    # Yangi foydalanuvchi — registratsiya boshlaydi
    welcome = (
        f"🎉 <b>{SHOP_NAME}</b> botiga xush kelibsiz!\n\n"
        "Bu bot orqali siz:\n"
        "✅ Avtomobillaringizni qo'shishingiz\n"
        "✅ Ehtiyot qism so'rashingiz\n"
        "✅ Buyurtma holatini kuzatishingiz mumkin!\n\n"
        "Ro'yxatdan o'tish uchun avval <b>ismingizni</b> yuboring:"
    )
    await message.answer(welcome, reply_markup=kb_remove())
    await state.set_state(RegStates.waiting_name)


# ───────────────────────────────────────────────────────────────────────────────
# REGISTRATSIYA — ISM
# ───────────────────────────────────────────────────────────────────────────────

@router.message(RegStates.waiting_name, F.text)
async def reg_name(message: Message, state: FSMContext) -> None:
    name = message.text.strip()
    if len(name) < 2:
        await message.answer("❗ Ism kamida 2 ta harfdan iborat bo'lishi kerak. Qaytadan kiriting:")
        return
    if len(name) > 64:
        await message.answer("❗ Ism juda uzun. Qaytadan kiriting:")
        return

    await state.update_data(full_name=name)
    await message.answer(
        f"✅ Rahmat, <b>{name}</b>!\n\n"
        "Endi telefon raqamingizni yuboring.\n"
        "📱 Pastdagi tugmani bosing:",
        reply_markup=kb_phone()
    )
    await state.set_state(RegStates.waiting_phone)


@router.message(RegStates.waiting_name)
async def reg_name_wrong(message: Message) -> None:
    await message.answer("❗ Iltimos, ismingizni <b>matn</b> ko'rinishida yuboring:")


# ───────────────────────────────────────────────────────────────────────────────
# REGISTRATSIYA — TELEFON (faqat contact orqali)
# ───────────────────────────────────────────────────────────────────────────────

@router.message(RegStates.waiting_phone, F.contact)
async def reg_phone(message: Message, state: FSMContext) -> None:
    contact = message.contact

    # Faqat o'zining raqamini yuborishi kerak
    if contact.user_id != message.from_user.id:
        await message.answer(
            "❗ Iltimos, faqat <b>o'z</b> telefon raqamingizni yuboring.",
            reply_markup=kb_phone()
        )
        return

    data = await state.get_data()
    full_name = data.get("full_name", message.from_user.full_name)
    phone = contact.phone_number
    # +998 formatga keltirish
    if not phone.startswith("+"):
        phone = "+" + phone

    db.create_user(
        tg_id=message.from_user.id,
        username=message.from_user.username,
        full_name=full_name,
        phone=phone
    )

    await state.clear()

    tg_id = message.from_user.id
    is_admin = tg_id in ADMIN_IDS
    is_emp   = db.is_employee(tg_id)

    success_text = (
        f"🎊 <b>Tabriklaymiz, {full_name}!</b>\n\n"
        f"Siz muvaffaqiyatli ro'yxatdan o'tdingiz.\n"
        f"📞 Raqam: <code>{phone}</code>\n\n"
        f"Endi botdan to'liq foydalanishingiz mumkin! 🚀"
    )

    if is_admin:
        from keyboards import kb_admin
        await message.answer(success_text, reply_markup=kb_admin())
    elif is_emp:
        from keyboards import kb_employee
        await message.answer(success_text, reply_markup=kb_employee())
    else:
        await message.answer(success_text, reply_markup=kb_main())


@router.message(RegStates.waiting_phone, F.text)
async def reg_phone_text_rejected(message: Message) -> None:
    """Qo'lda yozilgan raqamni rad etish."""
    await message.answer(
        "⛔ Telefon raqamni qo'lda kiritish mumkin emas!\n\n"
        "📱 Iltimos, pastdagi <b>«Telefon raqamni yuborish»</b> tugmasini bosing:",
        reply_markup=kb_phone()
    )


@router.message(RegStates.waiting_phone)
async def reg_phone_wrong(message: Message) -> None:
    await message.answer(
        "📱 Telefon raqamni yuborish uchun tugmani bosing:",
        reply_markup=kb_phone()
    )


# ───────────────────────────────────────────────────────────────────────────────
# BEKOR QILISH (universal)
# ───────────────────────────────────────────────────────────────────────────────

@router.message(F.text == "🔙 Bekor qilish")
async def cancel_action(message: Message, state: FSMContext) -> None:
    await state.clear()
    tg_id = message.from_user.id
    is_admin = tg_id in ADMIN_IDS
    is_emp   = db.is_employee(tg_id)

    if not db.user_exists(tg_id):
        await message.answer("Bekor qilindi.", reply_markup=kb_remove())
        return

    if is_admin:
        from keyboards import kb_admin
        await message.answer("🔙 Bekor qilindi.", reply_markup=kb_admin())
    elif is_emp:
        from keyboards import kb_employee
        await message.answer("🔙 Bekor qilindi.", reply_markup=kb_employee())
    else:
        await message.answer("🔙 Bekor qilindi.", reply_markup=kb_main())


# ───────────────────────────────────────────────────────────────────────────────
# ORTGA TUGMASI
# ───────────────────────────────────────────────────────────────────────────────

@router.message(F.text == "🔙 Ortga")
async def go_back(message: Message, state: FSMContext) -> None:
    await state.clear()
    tg_id = message.from_user.id
    is_admin = tg_id in ADMIN_IDS

    if not db.user_exists(tg_id):
        return

    if is_admin:
        from keyboards import kb_admin
        await message.answer("Asosiy menyu:", reply_markup=kb_admin())
    elif db.is_employee(tg_id):
        from keyboards import kb_employee
        await message.answer("Asosiy menyu:", reply_markup=kb_employee())
    else:
        await message.answer("Asosiy menyu:", reply_markup=kb_main())


# ───────────────────────────────────────────────────────────────────────────────
# ASOSIY MENYU TUGMASI
# ───────────────────────────────────────────────────────────────────────────────

@router.message(F.text == "🏠 Asosiy menyu")
async def home_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    tg_id = message.from_user.id

    if not db.user_exists(tg_id):
        await cmd_start(message, state)
        return

    if tg_id in ADMIN_IDS:
        from keyboards import kb_admin
        await message.answer("🏠 Asosiy menyu:", reply_markup=kb_admin())
    elif db.is_employee(tg_id):
        from keyboards import kb_employee
        await message.answer("🏠 Asosiy menyu:", reply_markup=kb_employee())
    else:
        await message.answer("🏠 Asosiy menyu:", reply_markup=kb_main())


# ───────────────────────────────────────────────────────────────────────────────
# PROFIL
# ───────────────────────────────────────────────────────────────────────────────

@router.message(F.text == "👤 Profilim")
async def show_profile(message: Message) -> None:
    tg_id = message.from_user.id
    if not db.user_exists(tg_id):
        await message.answer("❗ Avval ro'yxatdan o'ting. /start")
        return

    user = db.get_user(tg_id)
    cars = db.get_user_cars(tg_id)

    cars_text = ""
    if cars:
        cars_list = "\n".join(
            f"   🚗 {c['brand']} {c['model']} ({c['year']})"
            for c in cars
        )
        cars_text = f"\n\n🚗 <b>Avtomobillari ({len(cars)} ta):</b>\n{cars_list}"
    else:
        cars_text = "\n\n🚗 <b>Avtomobil yo'q</b>"

    text = (
        f"👤 <b>Profilingiz</b>\n\n"
        f"📛 <b>Ism:</b> {user['full_name']}\n"
        f"📞 <b>Telefon:</b> {user['phone']}\n"
        f"🆔 <b>Telegram ID:</b> <code>{user['tg_id']}</code>\n"
        f"📅 <b>Ro'yxatdan o'tgan:</b> {user['created_at']}"
        f"{cars_text}"
    )
    await message.answer(text)


# ═══════════════════════════════════════════════════════════════════════════════
# AVTOMOBILLAR
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(F.text == "🚗 Avtomobillarim")
async def cars_menu(message: Message) -> None:
    tg_id = message.from_user.id
    if not db.user_exists(tg_id):
        await message.answer("❗ Avval ro'yxatdan o'ting. /start")
        return
    await message.answer("🚗 <b>Avtomobillar bo'limi</b>", reply_markup=kb_cars_menu())


# ── Avtomobil qo'shish ────────────────────────────────────────────────────────

@router.message(F.text == "➕ Avtomobil qo'shish")
async def add_car_start(message: Message, state: FSMContext) -> None:
    tg_id = message.from_user.id
    if not db.user_exists(tg_id):
        await message.answer("❗ Avval ro'yxatdan o'ting. /start")
        return
    await message.answer(
        "🚗 Avtomobil markasini kiriting:\n"
        "<i>Masalan: Chevrolet, Toyota, BMW</i>",
        reply_markup=kb_cancel()
    )
    await state.set_state(CarStates.waiting_brand)


@router.message(CarStates.waiting_brand, F.text)
async def car_brand(message: Message, state: FSMContext) -> None:
    brand = message.text.strip()
    if len(brand) < 2 or len(brand) > 50:
        await message.answer("❗ Marka nomi 2-50 ta harfdan iborat bo'lishi kerak:")
        return
    await state.update_data(brand=brand)
    await message.answer(
        f"✅ Marka: <b>{brand}</b>\n\n"
        "Endi modelini kiriting:\n"
        "<i>Masalan: Cobalt, Camry, 3-series</i>"
    )
    await state.set_state(CarStates.waiting_model)


@router.message(CarStates.waiting_model, F.text)
async def car_model(message: Message, state: FSMContext) -> None:
    model = message.text.strip()
    if len(model) < 1 or len(model) > 50:
        await message.answer("❗ Model nomi 1-50 ta harfdan iborat bo'lishi kerak:")
        return
    await state.update_data(model=model)
    await message.answer(
        f"✅ Model: <b>{model}</b>\n\n"
        "Endi ishlab chiqarilgan <b>yilini</b> kiriting:\n"
        "<i>Masalan: 2020</i>"
    )
    await state.set_state(CarStates.waiting_year)


@router.message(CarStates.waiting_year, F.text)
async def car_year(message: Message, state: FSMContext) -> None:
    year_text = message.text.strip()
    if not year_text.isdigit():
        await message.answer("❗ Yil raqam bo'lishi kerak. Masalan: 2020")
        return
    year = int(year_text)
    if year < 1980 or year > 2026:
        await message.answer("❗ Yil 1980 dan 2026 gacha bo'lishi kerak:")
        return

    data = await state.get_data()
    brand = data["brand"]
    model = data["model"]

    car_id = db.add_car(
        user_id=message.from_user.id,
        brand=brand,
        model=model,
        year=year
    )
    await state.clear()

    await message.answer(
        f"✅ <b>Avtomobil qo'shildi!</b>\n\n"
        f"🚗 {brand} {model} ({year})\n"
        f"🆔 Raqam: #{car_id}",
        reply_markup=kb_cars_menu()
    )


# ── Avtomobillar ro'yxati ─────────────────────────────────────────────────────

@router.message(F.text == "📋 Ro'yxat")
async def car_list(message: Message) -> None:
    tg_id = message.from_user.id
    if not db.user_exists(tg_id):
        await message.answer("❗ Avval ro'yxatdan o'ting. /start")
        return

    cars = db.get_user_cars(tg_id)
    if not cars:
        await message.answer(
            "🚗 Hali avtomobil qo'shilmagan.\n"
            "«➕ Avtomobil qo'shish» tugmasini bosing.",
            reply_markup=kb_cars_menu()
        )
        return

    text = f"🚗 <b>Sizning avtomobillaringiz ({len(cars)} ta):</b>\n\n"
    for i, car in enumerate(cars, 1):
        text += f"{i}. {car['brand']} {car['model']} ({car['year']})\n"

    text += "\n🗑 O'chirish uchun quyidagi tugmalardan birini bosing:"
    await message.answer(text, reply_markup=ikb_car_list(cars, action="delete"))


@router.callback_query(F.data.startswith("del_car:"))
async def delete_car_callback(callback: CallbackQuery) -> None:
    car_id = int(callback.data.split(":")[1])
    car = db.get_car(car_id)

    if not car or car["user_id"] != callback.from_user.id:
        await callback.answer("❗ Bu avtomobil sizniki emas!", show_alert=True)
        return

    db.delete_car(car_id, callback.from_user.id)
    await callback.answer(
        f"✅ {car['brand']} {car['model']} ({car['year']}) o'chirildi!",
        show_alert=True
    )

    # Ro'yxatni yangilash
    cars = db.get_user_cars(callback.from_user.id)
    if cars:
        text = f"🚗 <b>Sizning avtomobillaringiz ({len(cars)} ta):</b>\n\n"
        for i, c in enumerate(cars, 1):
            text += f"{i}. {c['brand']} {c['model']} ({c['year']})\n"
        text += "\n🗑 O'chirish uchun tugmani bosing:"
        await callback.message.edit_text(text, reply_markup=ikb_car_list(cars, action="delete"))
    else:
        await callback.message.edit_text("🚗 Avtomobil qolmadi.")


# ═══════════════════════════════════════════════════════════════════════════════
# EHTIYOT QISM SO'RASH
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(F.text == "🔧 Ehtiyot qism so'rash")
async def order_start(message: Message, state: FSMContext) -> None:
    tg_id = message.from_user.id
    if not db.user_exists(tg_id):
        await message.answer("❗ Avval ro'yxatdan o'ting. /start")
        return

    cars = db.get_user_cars(tg_id)
    if not cars:
        await message.answer(
            "🚗 <b>Avtomobil topilmadi!</b>\n\n"
            "So'rov yuborish uchun avval avtomobilingizni qo'shing.\n"
            "«🚗 Avtomobillarim» → «➕ Avtomobil qo'shish»",
            reply_markup=kb_main()
        )
        return

    text = "🚗 <b>Qaysi avtomobil uchun so'rov berasiz?</b>\nAntiqasini tanlang:"
    await message.answer(text, reply_markup=ikb_car_list(cars, action="order"))
    await state.set_state(OrderStates.choosing_car)


@router.callback_query(OrderStates.choosing_car, F.data.startswith("sel_car:"))
async def order_car_selected(callback: CallbackQuery, state: FSMContext) -> None:
    car_id = int(callback.data.split(":")[1])
    car = db.get_car(car_id)

    if not car or car["user_id"] != callback.from_user.id:
        await callback.answer("❗ Bu avtomobil sizniki emas!", show_alert=True)
        return

    await state.update_data(car_id=car_id)
    await callback.message.edit_text(
        f"✅ Tanlandi: <b>{car['brand']} {car['model']} ({car['year']})</b>\n\n"
        f"📝 Endi ehtiyot qism haqida <b>matn</b> yoki "
        f"<b>ovozli xabar</b> yuboring:\n\n"
        f"<i>Masalan: «Orqa amortizator kerak» yoki ovozli tushuntirish yuboring</i>"
    )
    await callback.message.answer(
        "✍️ Matn yoki 🎤 ovozli xabar yuboring:",
        reply_markup=kb_request_type()
    )
    await state.set_state(OrderStates.waiting_request)


@router.message(
    OrderStates.waiting_request,
    F.content_type.in_({ContentType.TEXT, ContentType.VOICE})
)
async def order_request(message: Message, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    car_id = data.get("car_id")

    request_text: str | None = None
    voice_file:   str | None = None

    if message.content_type == ContentType.TEXT:
        if message.text == "🔙 Bekor qilish":
            await state.clear()
            await message.answer("🔙 Bekor qilindi.", reply_markup=kb_main())
            return
        request_text = message.text.strip()
        if len(request_text) < 3:
            await message.answer("❗ So'rov juda qisqa. Batafsil yozing:")
            return
    elif message.content_type == ContentType.VOICE:
        voice_file = message.voice.file_id

    order_id = db.create_order(
        user_id=message.from_user.id,
        car_id=car_id,
        request_text=request_text,
        voice_file=voice_file
    )
    await state.clear()

    # Foydalanuvchiga tasdiqlash
    await message.answer(
        f"✅ <b>So'rovingiz #{order_id} qabul qilindi!</b>\n\n"
        "Xodimlarimiz tez orada siz bilan bog'lanadi.\n"
        "⏰ Ish vaqti: 09:00 — 18:00",
        reply_markup=kb_main()
    )

    # Xodimlarga va adminlarga yuborish
    order = db.get_order(order_id)
    notif_text = format_order_notification(order)

    await notify_staff(bot, notif_text, order_id)

    # Agar ovozli xabar bo'lsa, uni ham yuborish
    if voice_file:
        recipients: set[int] = set(ADMIN_IDS)
        for emp in db.get_all_employees():
            recipients.add(emp["tg_id"])
        for tg_id in recipients:
            try:
                await bot.send_voice(
                    tg_id,
                    voice=voice_file,
                    caption=f"🎤 Ovozli xabar — So'rov #{order_id}"
                )
                await asyncio.sleep(0.05)
            except Exception:
                pass


@router.message(OrderStates.waiting_request)
async def order_wrong_type(message: Message) -> None:
    await message.answer(
        "❗ Faqat <b>matn</b> yoki <b>ovozli xabar</b> yuboring.",
        reply_markup=kb_request_type()
    )


# ═══════════════════════════════════════════════════════════════════════════════
# MIJOZ — XODIMDAN KELGAN JAVOBNI QABUL QILISH
# ═══════════════════════════════════════════════════════════════════════════════

@router.message(F.text & ~F.text.startswith("/"))
async def user_message_in_chat(message: Message, state: FSMContext, bot: Bot) -> None:
    """
    Agar user oddiy xabar yuborsа va u aktiv chatda bo'lsa —
    xodimga yo'naltiriladi.
    """
    tg_id = message.from_user.id

    # Ro'yxatdan o'tmagan bo'lsa
    if not db.user_exists(tg_id):
        return

    # Bu oddiy menyu tugmalari emas ekanligini tekshirish kerak emas,
    # chunki menyu tugmalari yuqorida alohida handle qilingan.
    # Bu handler faqat boshqa matnlarni ushlaydi.

    active = db.get_active_chat_by_user(tg_id)
    if not active:
        # Faol chat yo'q — bu menyu bo'lmagan matn
        # Asosiy menyuga qaytarish
        await message.answer(
            "Quyidagi menyudan foydalaning:",
            reply_markup=kb_main()
        )
        return

    # Faol chat bor — xodimga yo'naltirish
    employee_id = active["employee_id"]
    user = db.get_user(tg_id)

    forward_text = (
        f"💬 <b>Mijozdan xabar:</b>\n"
        f"👤 {user['full_name']} (#{active['order_id']})\n\n"
        f"{message.text}"
    )
    try:
        await bot.send_message(employee_id, forward_text)
        await message.answer("✅ Xabaringiz xodimga yuborildi.")
    except Exception:
        await message.answer("❗ Xodim bilan bog'lanishda muammo. Keyinroq urinib ko'ring.")