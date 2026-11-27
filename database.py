import aiosqlite
from pathlib import Path

DB_PATH = Path(__file__).parent / "bot.db"


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                full_name TEXT,
                balance REAL DEFAULT 0.0,
                language TEXT DEFAULT 'ru',
                referrer_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        try:
            await db.execute("ALTER TABLE users ADD COLUMN referrer_id INTEGER")
        except:
            pass

        await db.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                subcategory TEXT,
                country TEXT,
                title TEXT NOT NULL,
                description TEXT,
                phone TEXT,
                session_info TEXT,
                online_status TEXT,
                origin TEXT,
                premium TEXT,
                password_2fa TEXT,
                channels TEXT,
                contacts TEXT,
                price REAL NOT NULL,
                is_sold INTEGER DEFAULT 0,
                session_ready INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        for col, typ in [("country", "TEXT"), ("session_ready", "INTEGER DEFAULT 0"),
                         ("reg_year", "TEXT"), ("refunded_at", "TIMESTAMP")]:
            try:
                await db.execute(f"ALTER TABLE products ADD COLUMN {col} {typ}")
            except:
                pass

        await db.execute("""
            CREATE TABLE IF NOT EXISTS purchases (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                product_id INTEGER,
                price REAL,
                status TEXT DEFAULT 'waiting_code',
                code_requests INTEGER DEFAULT 0,
                purchased_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        for col, typ in [
            ("status", "TEXT DEFAULT 'waiting_code'"),
            ("code_requests", "INTEGER DEFAULT 0"),
            ("message_id", "INTEGER"),
        ]:
            try:
                await db.execute(f"ALTER TABLE purchases ADD COLUMN {col} {typ}")
            except:
                pass

        await db.execute("""
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                amount REAL,
                method TEXT,
                external_id TEXT,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS contests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                description TEXT,
                prize TEXT,
                is_active INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS contest_participants (
                contest_id INTEGER,
                user_id INTEGER,
                PRIMARY KEY (contest_id, user_id)
            )
        """)

        await db.execute("""
            CREATE TABLE IF NOT EXISTS screen_extra (
                chat_id INTEGER PRIMARY KEY,
                message_id INTEGER
            )
        """)

        await db.commit()


async def get_or_create_user(user_id: int, username: str = None, full_name: str = None, referrer_id: int = None):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)) as cursor:
            user = await cursor.fetchone()
            if user:
                return {
                    "user_id": user[0], "username": user[1], "full_name": user[2],
                    "balance": user[3], "language": user[4],
                    "referrer_id": user[5] if len(user) > 5 else None,
                }
        await db.execute(
            "INSERT INTO users (user_id, username, full_name, referrer_id) VALUES (?, ?, ?, ?)",
            (user_id, username, full_name, referrer_id)
        )
        await db.commit()
        return {
            "user_id": user_id, "username": username, "full_name": full_name,
            "balance": 0.0, "language": "ru", "referrer_id": referrer_id,
        }


async def get_user(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)) as cursor:
            user = await cursor.fetchone()
            if not user:
                return None
            return {
                "user_id": user[0], "username": user[1], "full_name": user[2],
                "balance": user[3], "language": user[4],
                "referrer_id": user[5] if len(user) > 5 else None,
            }


async def update_balance(user_id: int, amount: float):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, user_id))
        await db.commit()


async def try_deduct_balance(user_id: int, amount: float) -> bool:
    """Атомарное списание. False если на балансе не хватает."""
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "UPDATE users SET balance = balance - ? WHERE user_id = ? AND balance >= ?",
            (amount, user_id, amount),
        )
        await db.commit()
        return cur.rowcount == 1


async def get_referral_count(user_id: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT COUNT(*) FROM users WHERE referrer_id = ?", (user_id,)) as c:
            row = await c.fetchone()
            return row[0] if row else 0


async def add_product(data: dict) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("""
            INSERT INTO products (
                category, subcategory, country, title, description, phone,
                session_info, online_status, origin, premium,
                password_2fa, channels, contacts, price, session_ready
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data.get("category"), data.get("subcategory"), data.get("country"),
            data.get("title"), data.get("description"), data.get("phone"),
            data.get("session_info"), data.get("online_status"), data.get("origin"),
            data.get("premium"), data.get("password_2fa"), data.get("channels"),
            data.get("contacts"), data.get("price"), data.get("session_ready", 0),
        ))
        await db.commit()
        return cursor.lastrowid


async def set_session_ready(product_id: int, ready: int = 1):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE products SET session_ready = ? WHERE id = ?", (ready, product_id))
        await db.commit()


async def get_products(category: str = None, subcategory: str = None, country: str = None,
                       only_available: bool = True, only_ready: bool = False,
                       min_price: float = None, max_price: float = None,
                       premium_only: bool = False, order: str = "price_asc",
                       cooldown_seconds: int = 0):
    """
    cooldown_seconds — отсекает лоты, которые недавно вернулись из refund
    (refunded_at моложе cooldown). Даёт покупателю доиграть старую сессию,
    пока новый покупатель не влез.
    """
    async with aiosqlite.connect(DB_PATH) as db:
        query = "SELECT * FROM products WHERE 1=1"
        params = []
        if category:
            query += " AND category = ?"; params.append(category)
        if subcategory:
            query += " AND subcategory = ?"; params.append(subcategory)
        if country:
            query += " AND country = ?"; params.append(country)
        if only_available:
            query += " AND is_sold = 0"
        if only_ready:
            query += " AND session_ready = 1"
        if min_price is not None:
            query += " AND price >= ?"; params.append(min_price)
        if max_price is not None:
            query += " AND price <= ?"; params.append(max_price)
        if premium_only:
            query += " AND (premium LIKE '%Да%' OR premium LIKE '%Yes%' OR premium LIKE '%Premium%')"
        if cooldown_seconds > 0:
            query += " AND (refunded_at IS NULL OR refunded_at <= datetime('now', ?))"
            params.append(f"-{int(cooldown_seconds)} seconds")

        query += " ORDER BY price DESC" if order == "price_desc" else " ORDER BY price ASC"

        async with db.execute(query, params) as cursor:
            rows = await cursor.fetchall()
            return [{
                "id": r[0], "category": r[1], "subcategory": r[2], "country": r[3],
                "title": r[4], "description": r[5], "phone": r[6], "session_info": r[7],
                "online_status": r[8], "origin": r[9], "premium": r[10],
                "password_2fa": r[11], "channels": r[12], "contacts": r[13],
                "price": r[14], "is_sold": r[15],
                "session_ready": r[16] if len(r) > 16 else 0,
                "reg_year": r[18] if len(r) > 18 else None,
            } for r in rows]


async def get_product(product_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT * FROM products WHERE id = ?", (product_id,)) as cursor:
            r = await cursor.fetchone()
            if not r: return None
            return {
                "id": r[0], "category": r[1], "subcategory": r[2], "country": r[3],
                "title": r[4], "description": r[5], "phone": r[6], "session_info": r[7],
                "online_status": r[8], "origin": r[9], "premium": r[10],
                "password_2fa": r[11], "channels": r[12], "contacts": r[13],
                "price": r[14], "is_sold": r[15],
                "session_ready": r[16] if len(r) > 16 else 0,
                "reg_year": r[18] if len(r) > 18 else None,
            }


async def mark_sold(product_id: int, user_id: int, price: float) -> int | None:
    """
    Атомарно: помечает лот проданным и создаёт purchase.
    None — если лот уже куплен (гонка).
    """
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "UPDATE products SET is_sold = 1 WHERE id = ? AND is_sold = 0",
            (product_id,),
        )
        if cur.rowcount != 1:
            await db.rollback()
            return None
        cur2 = await db.execute(
            "INSERT INTO purchases (user_id, product_id, price, status) "
            "VALUES (?, ?, ?, 'waiting_code')",
            (user_id, product_id, price),
        )
        await db.commit()
        return cur2.lastrowid


async def unclaim_product(product_id: int):
    """Возврат лота в продажу при refund. Ставит refunded_at для кулдауна."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE products SET is_sold = 0, refunded_at = CURRENT_TIMESTAMP WHERE id = ?",
            (product_id,),
        )
        await db.commit()


async def get_purchase(purchase_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT p.id, p.user_id, p.product_id, p.price, p.status, p.purchased_at,
                   pr.phone, pr.title, pr.country, p.code_requests
            FROM purchases p JOIN products pr ON p.product_id = pr.id
            WHERE p.id = ?
        """, (purchase_id,)) as cursor:
            r = await cursor.fetchone()
            if not r: return None
            return {
                "id": r[0], "user_id": r[1], "product_id": r[2], "price": r[3],
                "status": r[4], "purchased_at": r[5], "phone": r[6], "title": r[7],
                "country": r[8], "code_requests": r[9] or 0,
            }


async def get_purchase_by_phone(phone: str):
    clean = "".join(c for c in phone if c.isdigit())
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT p.id, p.user_id, p.product_id, p.price, p.status, p.purchased_at,
                   pr.phone, pr.title, pr.country, p.code_requests
            FROM purchases p JOIN products pr ON p.product_id = pr.id
            WHERE p.status = 'waiting_code' ORDER BY p.purchased_at DESC
        """) as cursor:
            for r in await cursor.fetchall():
                p_phone = "".join(c for c in (r[6] or "") if c.isdigit())
                if p_phone.endswith(clean[-10:]) or clean.endswith(p_phone[-10:]):
                    return {
                        "id": r[0], "user_id": r[1], "product_id": r[2], "price": r[3],
                        "status": r[4], "purchased_at": r[5], "phone": r[6], "title": r[7],
                        "country": r[8], "code_requests": r[9] or 0,
                    }
    return None


async def update_purchase_status(purchase_id: int, status: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE purchases SET status = ? WHERE id = ?", (status, purchase_id))
        await db.commit()


async def save_purchase_message_id(purchase_id: int, message_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE purchases SET message_id = ? WHERE id = ?",
            (message_id, purchase_id),
        )
        await db.commit()


async def get_purchase_message_id(purchase_id: int) -> int | None:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT message_id FROM purchases WHERE id = ?", (purchase_id,)
        ) as cur:
            row = await cur.fetchone()
            return row[0] if row and row[0] else None


async def increment_code_requests(purchase_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE purchases SET code_requests = code_requests + 1 WHERE id = ?", (purchase_id,))
        await db.commit()


async def get_user_purchases(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("""
            SELECT p.id, pr.title, pr.phone, p.price, p.purchased_at, p.status, pr.country, p.code_requests
            FROM purchases p JOIN products pr ON p.product_id = pr.id
            WHERE p.user_id = ? ORDER BY p.purchased_at DESC
        """, (user_id,)) as cursor:
            return [{
                "id": r[0], "title": r[1], "phone": r[2], "price": r[3],
                "date": r[4], "status": r[5], "country": r[6], "code_requests": r[7] or 0,
            } for r in await cursor.fetchall()]


async def create_payment(user_id: int, amount: float, method: str, external_id: str = None) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "INSERT INTO payments (user_id, amount, method, external_id, status) VALUES (?, ?, ?, ?, 'pending')",
            (user_id, amount, method, external_id)
        )
        await db.commit()
        return cur.lastrowid


async def complete_payment(payment_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE payments SET status = 'completed' WHERE id = ?", (payment_id,))
        await db.commit()


async def get_stats():
    async with aiosqlite.connect(DB_PATH) as db:
        stats = {}
        async with db.execute("SELECT COUNT(*) FROM users") as c:
            stats["users"] = (await c.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM products") as c:
            stats["total_lots"] = (await c.fetchone())[0]
        async with db.execute("SELECT COUNT(*) FROM products WHERE is_sold = 0 AND session_ready = 1") as c:
            stats["available"] = (await c.fetchone())[0]
        async with db.execute("SELECT COUNT(*), COALESCE(SUM(price),0) FROM purchases") as c:
            row = await c.fetchone()
            stats["sold"] = row[0]
            stats["revenue"] = row[1]
        async with db.execute("SELECT COUNT(*) FROM purchases WHERE status = 'waiting_code'") as c:
            stats["waiting_code"] = (await c.fetchone())[0]
        async with db.execute("""
            SELECT country, COUNT(*) FROM products
            WHERE is_sold = 0 AND session_ready = 1 AND country IS NOT NULL
            GROUP BY country ORDER BY COUNT(*) DESC LIMIT 10
        """) as c:
            stats["by_country"] = await c.fetchall()
        return stats


async def get_active_contest():
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT * FROM contests WHERE is_active = 1 ORDER BY id DESC LIMIT 1") as c:
            r = await c.fetchone()
            if not r: return None
            return {"id": r[0], "title": r[1], "description": r[2], "prize": r[3]}


async def set_contest(title: str, description: str, prize: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE contests SET is_active = 0")
        await db.execute("INSERT INTO contests (title, description, prize, is_active) VALUES (?, ?, ?, 1)", (title, description, prize))
        await db.commit()


async def participate_in_contest(user_id: int, contest_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        try:
            await db.execute("INSERT INTO contest_participants (contest_id, user_id) VALUES (?, ?)", (contest_id, user_id))
            await db.commit()
            return True
        except:
            return False


async def get_available_countries(category: str = "telegram", subcategory: str = None):
    """
    [(country, available_count), ...] — все страны, где когда-либо был хотя бы
    один продукт этой категории/подкатегории. available_count=0 — если сейчас
    доступных нет (все проданы или не готовы).
    """
    async with aiosqlite.connect(DB_PATH) as db:
        q = """
            SELECT country,
                   SUM(CASE WHEN is_sold = 0 AND session_ready = 1 THEN 1 ELSE 0 END) AS available
            FROM products
            WHERE category = ? AND country IS NOT NULL AND country != ''
        """
        params = [category]
        if subcategory:
            q += " AND subcategory = ?"; params.append(subcategory)
        q += " GROUP BY country ORDER BY available DESC, country ASC"
        async with db.execute(q, params) as c:
            return [(r[0], int(r[1] or 0)) for r in await c.fetchall() if r[0]]


async def get_all_ready_phones():
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT phone FROM products WHERE session_ready = 1 AND phone IS NOT NULL") as c:
            return [r[0] for r in await c.fetchall() if r[0]]


async def phone_exists(phone: str) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT 1 FROM products WHERE phone = ? LIMIT 1", (phone,)) as cur:
            return await cur.fetchone() is not None


async def claim_payment(payment_id: int) -> bool:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "UPDATE payments SET status = 'completed' WHERE id = ? AND status = 'pending'",
            (payment_id,),
        )
        await db.commit()
        return cur.rowcount == 1


async def set_payment_status(payment_id: int, status: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE payments SET status = ? WHERE id = ?", (status, payment_id))
        await db.commit()


async def get_payment(payment_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT id, user_id, amount, method, external_id, status FROM payments WHERE id = ?",
            (payment_id,),
        ) as cur:
            r = await cur.fetchone()
    if not r:
        return None
    return {"id": r[0], "user_id": r[1], "amount": r[2], "method": r[3], "external_id": r[4], "status": r[5]}


async def get_pending_payments(method: str, max_age_hours: int = 3):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT id, user_id, amount, external_id FROM payments "
            "WHERE method = ? AND status = 'pending' "
            "AND created_at >= datetime('now', ?)",
            (method, f"-{int(max_age_hours)} hours"),
        ) as cur:
            rows = await cur.fetchall()
    return [{"id": r[0], "user_id": r[1], "amount": r[2], "external_id": r[3]} for r in rows]


async def get_screen_extra(chat_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT message_id FROM screen_extra WHERE chat_id = ?", (chat_id,)) as cur:
            r = await cur.fetchone()
    return r[0] if r else None


async def set_screen_extra(chat_id: int, message_id):
    async with aiosqlite.connect(DB_PATH) as db:
        if message_id:
            await db.execute(
                "INSERT INTO screen_extra (chat_id, message_id) VALUES (?, ?) "
                "ON CONFLICT(chat_id) DO UPDATE SET message_id = excluded.message_id",
                (chat_id, message_id),
            )
        else:
            await db.execute("DELETE FROM screen_extra WHERE chat_id = ?", (chat_id,))
        await db.commit()


async def set_reg_year(product_id: int, reg_year: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE products SET reg_year = ? WHERE id = ?", (reg_year, product_id))
        await db.commit()