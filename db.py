import sqlite3
import os
from config import DB_PATH


# ═══════════════════════════════════════════════════════════════════════════════
# ULANISH
# ═══════════════════════════════════════════════════════════════════════════════

def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


# ═══════════════════════════════════════════════════════════════════════════════
# JADVALLARNI YARATISH
# ═══════════════════════════════════════════════════════════════════════════════

def init_db() -> None:
    conn = get_conn()
    cur = conn.cursor()

    # ── FOYDALANUVCHILAR ──────────────────────────────────────────────────────
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            tg_id      INTEGER UNIQUE NOT NULL,
            username   TEXT,
            full_name  TEXT NOT NULL,
            phone      TEXT NOT NULL,
            is_blocked INTEGER DEFAULT 0,
            created_at TEXT    DEFAULT (datetime('now','localtime'))
        )
    """)

    # ── AVTOMOBILLAR ──────────────────────────────────────────────────────────
    cur.execute("""
        CREATE TABLE IF NOT EXISTS cars (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    INTEGER NOT NULL,
            brand      TEXT    NOT NULL,
            model      TEXT    NOT NULL,
            year       INTEGER NOT NULL,
            created_at TEXT    DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (user_id) REFERENCES users(tg_id) ON DELETE CASCADE
        )
    """)

    # ── XODIMLAR ──────────────────────────────────────────────────────────────
    cur.execute("""
        CREATE TABLE IF NOT EXISTS employees (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            tg_id      INTEGER UNIQUE NOT NULL,
            full_name  TEXT,
            added_at   TEXT DEFAULT (datetime('now','localtime'))
        )
    """)

    # ── BUYURTMALAR ───────────────────────────────────────────────────────────
    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id      INTEGER NOT NULL,
            car_id       INTEGER,
            request_text TEXT,
            voice_file   TEXT,
            status       TEXT    DEFAULT 'new',
            employee_id  INTEGER,
            created_at   TEXT    DEFAULT (datetime('now','localtime')),
            updated_at   TEXT    DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (user_id)    REFERENCES users(tg_id),
            FOREIGN KEY (car_id)     REFERENCES cars(id),
            FOREIGN KEY (employee_id) REFERENCES employees(tg_id)
        )
    """)

    # ── FAOL CHATLAR (anti-conflict + routing) ────────────────────────────────
    cur.execute("""
        CREATE TABLE IF NOT EXISTS active_chats (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER UNIQUE NOT NULL,
            employee_id INTEGER NOT NULL,
            order_id    INTEGER,
            started_at  TEXT    DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (user_id)     REFERENCES users(tg_id),
            FOREIGN KEY (employee_id) REFERENCES employees(tg_id)
        )
    """)

    # ── SHABLONLAR ────────────────────────────────────────────────────────────
    cur.execute("""
        CREATE TABLE IF NOT EXISTS templates (
            id      INTEGER PRIMARY KEY AUTOINCREMENT,
            title   TEXT NOT NULL,
            content TEXT NOT NULL
        )
    """)

    # ── BROADCASTLAR ──────────────────────────────────────────────────────────
    cur.execute("""
        CREATE TABLE IF NOT EXISTS broadcasts (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            text       TEXT    NOT NULL,
            sent_count INTEGER DEFAULT 0,
            created_at TEXT    DEFAULT (datetime('now','localtime'))
        )
    """)

    # ── Default shablonlar (faqat bo'sh bo'lsa) ───────────────────────────────
    cur.execute("SELECT COUNT(*) FROM templates")
    if cur.fetchone()[0] == 0:
        default_templates = [
            ("Mahsulot mavjud",        "✅ Mahsulot mavjud. Narxi va yetkazib berish muddati haqida ma'lumot berish uchun siz bilan bog'lanamiz."),
            ("Mahsulot mavjud emas",   "❌ Afsuski, so'ralgan mahsulot hozirda bizda mavjud emas. Biroq biz siz uchun buyurtma qilishimiz mumkin."),
            ("Narx aniqlanmoqda",      "💰 Narxni aniqlab, tez orada siz bilan bog'lanamiz. Bir oz kuting."),
            ("Tez orada bog'lanamiz",  "📞 Xodimimiz tez orada siz bilan bog'lanadi. Iltimos, kuting."),
            ("Qo'shimcha ma'lumot",    "ℹ️ Qo'shimcha ma'lumot uchun: +998 XX XXX XX XX"),
        ]
        cur.executemany(
            "INSERT INTO templates (title, content) VALUES (?, ?)",
            default_templates
        )

    conn.commit()
    conn.close()


# ═══════════════════════════════════════════════════════════════════════════════
# USERS
# ═══════════════════════════════════════════════════════════════════════════════

def user_exists(tg_id: int) -> bool:
    conn = get_conn()
    row = conn.execute("SELECT id FROM users WHERE tg_id=?", (tg_id,)).fetchone()
    conn.close()
    return row is not None


def create_user(tg_id: int, username: str | None, full_name: str, phone: str) -> None:
    conn = get_conn()
    conn.execute(
        "INSERT OR IGNORE INTO users (tg_id, username, full_name, phone) VALUES (?,?,?,?)",
        (tg_id, username, full_name, phone)
    )
    conn.commit()
    conn.close()


def get_user(tg_id: int) -> sqlite3.Row | None:
    conn = get_conn()
    row = conn.execute("SELECT * FROM users WHERE tg_id=?", (tg_id,)).fetchone()
    conn.close()
    return row


def get_all_users() -> list[sqlite3.Row]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM users ORDER BY created_at DESC").fetchall()
    conn.close()
    return rows


def get_all_user_ids() -> list[int]:
    conn = get_conn()
    rows = conn.execute("SELECT tg_id FROM users WHERE is_blocked=0").fetchall()
    conn.close()
    return [r["tg_id"] for r in rows]


def count_users() -> int:
    conn = get_conn()
    n = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    conn.close()
    return n


# ═══════════════════════════════════════════════════════════════════════════════
# CARS
# ═══════════════════════════════════════════════════════════════════════════════

def add_car(user_id: int, brand: str, model: str, year: int) -> int:
    conn = get_conn()
    cur = conn.execute(
        "INSERT INTO cars (user_id, brand, model, year) VALUES (?,?,?,?)",
        (user_id, brand, model, year)
    )
    car_id = cur.lastrowid
    conn.commit()
    conn.close()
    return car_id


def get_user_cars(user_id: int) -> list[sqlite3.Row]:
    conn = get_conn()
    rows = conn.execute(
        "SELECT * FROM cars WHERE user_id=? ORDER BY id DESC",
        (user_id,)
    ).fetchall()
    conn.close()
    return rows


def get_car(car_id: int) -> sqlite3.Row | None:
    conn = get_conn()
    row = conn.execute("SELECT * FROM cars WHERE id=?", (car_id,)).fetchone()
    conn.close()
    return row


def delete_car(car_id: int, user_id: int) -> bool:
    conn = get_conn()
    cur = conn.execute(
        "DELETE FROM cars WHERE id=? AND user_id=?",
        (car_id, user_id)
    )
    deleted = cur.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def count_cars() -> int:
    conn = get_conn()
    n = conn.execute("SELECT COUNT(*) FROM cars").fetchone()[0]
    conn.close()
    return n


def get_all_cars() -> list[sqlite3.Row]:
    conn = get_conn()
    rows = conn.execute("""
        SELECT c.*, u.full_name, u.phone
        FROM cars c
        JOIN users u ON c.user_id = u.tg_id
        ORDER BY c.id DESC
    """).fetchall()
    conn.close()
    return rows


# ═══════════════════════════════════════════════════════════════════════════════
# EMPLOYEES
# ═══════════════════════════════════════════════════════════════════════════════

def add_employee(tg_id: int, full_name: str | None = None) -> bool:
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO employees (tg_id, full_name) VALUES (?,?)",
            (tg_id, full_name)
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def remove_employee(tg_id: int) -> bool:
    conn = get_conn()
    cur = conn.execute("DELETE FROM employees WHERE tg_id=?", (tg_id,))
    deleted = cur.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


def is_employee(tg_id: int) -> bool:
    conn = get_conn()
    row = conn.execute("SELECT id FROM employees WHERE tg_id=?", (tg_id,)).fetchone()
    conn.close()
    return row is not None


def get_all_employees() -> list[sqlite3.Row]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM employees ORDER BY added_at DESC").fetchall()
    conn.close()
    return rows


def get_employee(tg_id: int) -> sqlite3.Row | None:
    conn = get_conn()
    row = conn.execute("SELECT * FROM employees WHERE tg_id=?", (tg_id,)).fetchone()
    conn.close()
    return row


def count_employees() -> int:
    conn = get_conn()
    n = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
    conn.close()
    return n


def update_employee_name(tg_id: int, full_name: str) -> None:
    conn = get_conn()
    conn.execute("UPDATE employees SET full_name=? WHERE tg_id=?", (full_name, tg_id))
    conn.commit()
    conn.close()


# ═══════════════════════════════════════════════════════════════════════════════
# ORDERS
# ═══════════════════════════════════════════════════════════════════════════════

def create_order(
    user_id: int,
    car_id: int | None,
    request_text: str | None,
    voice_file: str | None
) -> int:
    conn = get_conn()
    cur = conn.execute(
        """INSERT INTO orders (user_id, car_id, request_text, voice_file)
           VALUES (?,?,?,?)""",
        (user_id, car_id, request_text, voice_file)
    )
    order_id = cur.lastrowid
    conn.commit()
    conn.close()
    return order_id


def get_order(order_id: int) -> sqlite3.Row | None:
    conn = get_conn()
    row = conn.execute("""
        SELECT o.*, u.full_name, u.phone,
               c.brand, c.model, c.year
        FROM orders o
        JOIN users u ON o.user_id = u.tg_id
        LEFT JOIN cars c ON o.car_id = c.id
        WHERE o.id=?
    """, (order_id,)).fetchone()
    conn.close()
    return row


def get_orders_by_status(status: str | None = None) -> list[sqlite3.Row]:
    conn = get_conn()
    if status:
        rows = conn.execute("""
            SELECT o.*, u.full_name, u.phone,
                   c.brand, c.model, c.year
            FROM orders o
            JOIN users u ON o.user_id = u.tg_id
            LEFT JOIN cars c ON o.car_id = c.id
            WHERE o.status=?
            ORDER BY o.created_at DESC
        """, (status,)).fetchall()
    else:
        rows = conn.execute("""
            SELECT o.*, u.full_name, u.phone,
                   c.brand, c.model, c.year
            FROM orders o
            JOIN users u ON o.user_id = u.tg_id
            LEFT JOIN cars c ON o.car_id = c.id
            ORDER BY o.created_at DESC
        """).fetchall()
    conn.close()
    return rows


def update_order_status(order_id: int, status: str, employee_id: int | None = None) -> None:
    conn = get_conn()
    if employee_id is not None:
        conn.execute(
            "UPDATE orders SET status=?, employee_id=?, updated_at=datetime('now','localtime') WHERE id=?",
            (status, employee_id, order_id)
        )
    else:
        conn.execute(
            "UPDATE orders SET status=?, updated_at=datetime('now','localtime') WHERE id=?",
            (status, order_id)
        )
    conn.commit()
    conn.close()


def count_orders() -> int:
    conn = get_conn()
    n = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    conn.close()
    return n


def count_orders_by_status(status: str) -> int:
    conn = get_conn()
    n = conn.execute("SELECT COUNT(*) FROM orders WHERE status=?", (status,)).fetchone()[0]
    conn.close()
    return n


def get_all_orders() -> list[sqlite3.Row]:
    conn = get_conn()
    rows = conn.execute("""
        SELECT o.*, u.full_name, u.phone,
               c.brand, c.model, c.year
        FROM orders o
        JOIN users u ON o.user_id = u.tg_id
        LEFT JOIN cars c ON o.car_id = c.id
        ORDER BY o.created_at DESC
    """).fetchall()
    conn.close()
    return rows


# ═══════════════════════════════════════════════════════════════════════════════
# ACTIVE CHATS (anti-conflict + routing)
# ═══════════════════════════════════════════════════════════════════════════════

def lock_chat(user_id: int, employee_id: int, order_id: int) -> bool:
    """
    Chatni band qiladi.
    Agar shu user_id allaqachon active_chats da bo'lsa — False qaytaradi.
    Bu UNIQUE(user_id) constraint orqali himoyalanadi.
    """
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO active_chats (user_id, employee_id, order_id) VALUES (?,?,?)",
            (user_id, employee_id, order_id)
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def get_active_chat_by_user(user_id: int) -> sqlite3.Row | None:
    conn = get_conn()
    row = conn.execute(
        "SELECT * FROM active_chats WHERE user_id=?", (user_id,)
    ).fetchone()
    conn.close()
    return row


def get_active_chat_by_employee(employee_id: int) -> sqlite3.Row | None:
    """Xodim hozir qaysi user bilan gaplashayotganini qaytaradi."""
    conn = get_conn()
    row = conn.execute(
        "SELECT * FROM active_chats WHERE employee_id=?", (employee_id,)
    ).fetchone()
    conn.close()
    return row


def unlock_chat(user_id: int) -> None:
    conn = get_conn()
    conn.execute("DELETE FROM active_chats WHERE user_id=?", (user_id,))
    conn.commit()
    conn.close()


def unlock_chat_by_employee(employee_id: int) -> None:
    conn = get_conn()
    conn.execute("DELETE FROM active_chats WHERE employee_id=?", (employee_id,))
    conn.commit()
    conn.close()


def get_all_active_chats() -> list[sqlite3.Row]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM active_chats").fetchall()
    conn.close()
    return rows


# ═══════════════════════════════════════════════════════════════════════════════
# TEMPLATES
# ═══════════════════════════════════════════════════════════════════════════════

def get_templates() -> list[sqlite3.Row]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM templates ORDER BY id").fetchall()
    conn.close()
    return rows


def get_template(template_id: int) -> sqlite3.Row | None:
    conn = get_conn()
    row = conn.execute("SELECT * FROM templates WHERE id=?", (template_id,)).fetchone()
    conn.close()
    return row


def add_template(title: str, content: str) -> None:
    conn = get_conn()
    conn.execute("INSERT INTO templates (title, content) VALUES (?,?)", (title, content))
    conn.commit()
    conn.close()


def delete_template(template_id: int) -> bool:
    conn = get_conn()
    cur = conn.execute("DELETE FROM templates WHERE id=?", (template_id,))
    deleted = cur.rowcount > 0
    conn.commit()
    conn.close()
    return deleted


# ═══════════════════════════════════════════════════════════════════════════════
# BROADCASTS
# ═══════════════════════════════════════════════════════════════════════════════

def save_broadcast(text: str, sent_count: int) -> None:
    conn = get_conn()
    conn.execute(
        "INSERT INTO broadcasts (text, sent_count) VALUES (?,?)",
        (text, sent_count)
    )
    conn.commit()
    conn.close()


def get_broadcasts() -> list[sqlite3.Row]:
    conn = get_conn()
    rows = conn.execute("SELECT * FROM broadcasts ORDER BY created_at DESC LIMIT 20").fetchall()
    conn.close()
    return rows


# ═══════════════════════════════════════════════════════════════════════════════
# STATISTIKA
# ═══════════════════════════════════════════════════════════════════════════════

def get_statistics() -> dict:
    conn = get_conn()
    stats = {
        "users":       conn.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "cars":        conn.execute("SELECT COUNT(*) FROM cars").fetchone()[0],
        "orders":      conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
        "employees":   conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0],
        "new":         conn.execute("SELECT COUNT(*) FROM orders WHERE status='new'").fetchone()[0],
        "processing":  conn.execute("SELECT COUNT(*) FROM orders WHERE status='processing'").fetchone()[0],
        "completed":   conn.execute("SELECT COUNT(*) FROM orders WHERE status='completed'").fetchone()[0],
        "cancelled":   conn.execute("SELECT COUNT(*) FROM orders WHERE status='cancelled'").fetchone()[0],
        "active_chats":conn.execute("SELECT COUNT(*) FROM active_chats").fetchone()[0],
        "today_orders":conn.execute(
            "SELECT COUNT(*) FROM orders WHERE date(created_at)=date('now','localtime')"
        ).fetchone()[0],
        "today_users": conn.execute(
            "SELECT COUNT(*) FROM users WHERE date(created_at)=date('now','localtime')"
        ).fetchone()[0],
    }
    conn.close()
    return stats