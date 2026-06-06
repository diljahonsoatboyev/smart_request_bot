from aiogram.fsm.state import State, StatesGroup


# ───────────────────────────────────────────────
# REGISTRATSIYA
# ───────────────────────────────────────────────
class RegStates(StatesGroup):
    waiting_name  = State()
    waiting_phone = State()


# ───────────────────────────────────────────────
# AVTOMOBIL QO'SHISH
# ───────────────────────────────────────────────
class CarStates(StatesGroup):
    waiting_brand = State()
    waiting_model = State()
    waiting_year  = State()


# ───────────────────────────────────────────────
# EHTIYOT QISM SO'RASH
# ───────────────────────────────────────────────
class OrderStates(StatesGroup):
    choosing_car    = State()
    waiting_request = State()   # matn yoki ovoz


# ───────────────────────────────────────────────
# XODIM CHAT (mijozga javob)
# ───────────────────────────────────────────────
class EmployeeChatStates(StatesGroup):
    chatting = State()


# ───────────────────────────────────────────────
# ADMIN — XODIM QO'SHISH
# ───────────────────────────────────────────────
class AdminStates(StatesGroup):
    adding_employee   = State()
    broadcast_message = State()


# ───────────────────────────────────────────────
# ADMIN — STATUS O'ZGARTIRISH
# ───────────────────────────────────────────────
class StatusStates(StatesGroup):
    choosing_status = State()


# ───────────────────────────────────────────────
# SHABLON QO'SHISH
# ───────────────────────────────────────────────
class TemplateStates(StatesGroup):
    waiting_title   = State()
    waiting_content = State()