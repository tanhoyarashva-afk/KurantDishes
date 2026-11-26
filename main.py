
import sqlite3
import os
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    KeyboardButton
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters
)

# =====================================
# 1. BOT SOZLAMALARI
# =====================================

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = 123456789  # Bu yerga o'z Telegram ID raqamingizni yozing

DB = "magazin.db"

CATEGORIES = {
    "idishlar": "🍽 Idishlar",
    "blenderlar": "🥤 Blenderlar",
    "fenlar": "💨 Fenlar",
    "dazmollar": "👔 Dazmollar"
}

PRICE_RANGES = {
    "idishlar": "80 000 – 2 200 000 so'm",
    "blenderlar": "160 000 – 450 000 so'm",
    "fenlar": "80 000 so'mdan, originali 130 000 so'm",
    "dazmollar": "130 000 – 1 500 000 so'm"
}

# =====================================
# 2. MA'LUMOTLAR BAZASI
# =====================================

def db():
    return sqlite3.connect(DB)


def init_db():
    con = db()
    cur = con.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT,
            name TEXT,
            price INTEGER,
            description TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            customer_name TEXT,
            phone TEXT,
            product_name TEXT,
            price INTEGER
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            name TEXT PRIMARY KEY,
            value TEXT
        )
    """)

    # Do'kon ma'lumotlari
    cur.execute(
        "INSERT OR IGNORE INTO settings VALUES (?, ?)",
        ("address", "Eski bozor, Kurant, 388-magazin")
    )

    cur.execute(
        "INSERT OR IGNORE INTO settings VALUES (?, ?)",
        ("contact", "+998949190601")
    )

    con.commit()
    con.close()


def get_setting(name):
    con = db()
    cur = con.cursor()
    cur.execute("SELECT value FROM settings WHERE name=?", (name,))
    result = cur.fetchone()
    con.close()
    return result[0] if result else ""


def set_setting(name, value):
    con = db()
    cur = con.cursor()
    cur.execute(
        "INSERT OR REPLACE INTO settings VALUES (?, ?)",
        (name, value)
    )
    con.commit()
    con.close()


def is_admin(user_id):
    return user_id == ADMIN_ID


# =====================================
# 3. BOSHLANG'ICH MENYU
# =====================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("🛍 Katalog", callback_data="catalog")],
        [InlineKeyboardButton("📍 Do'kon manzili", callback_data="address")],
        [InlineKeyboardButton("📞 Aloqa", callback_data="contact")]
    ]

    await update.message.reply_text(
        "Assalomu alaykum! 🛒\n\n"
        "Do'konimizga xush kelibsiz!\n"
        "Kerakli bo'limni tanlang.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


# =====================================
# 4. KATALOG
# =====================================

async def catalog(update, context):
    keyboard = []

    for key, name in CATEGORIES.items():
        keyboard.append([
            InlineKeyboardButton(
                name,
                callback_data=f"cat_{key}"
            )
        ])

    keyboard.append([
        InlineKeyboardButton("🏠 Bosh menyu", callback_data="home")
    ])

    await update.callback_query.edit_message_text(
        "🛍 MAHSULOTLAR KATALOGI\n\n"
        "Kerakli kategoriyani tanlang:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def show_category(update, context):
    query = update.callback_query
    category = query.data.replace("cat_", "")

    con = db()
    cur = con.cursor()

    cur.execute(
        "SELECT id, name, price FROM products WHERE category=?",
        (category,)
    )

    products = cur.fetchall()
    con.close()

    text = (
        f"{CATEGORIES[category]}\n\n"
        f"💰 Narxlar: {PRICE_RANGES[category]}\n\n"
    )

    if not products:
        text += "Hozircha mahsulotlar qo'shilmagan."
    else:
        text += "Mavjud mahsulotlar:"

    keyboard = []

    for product_id, name, price in products:
        keyboard.append([
            InlineKeyboardButton(
                f"{name} — {price:,} so'm",
                callback_data=f"product_{product_id}"
            )
        ])

    keyboard.append([
        InlineKeyboardButton("⬅️ Kategoriyalar", callback_data="catalog")
    ])

    await query.edit_message_text(
        text,
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


# =====================================
# 5. MAHSULOT MA'LUMOTI
# =====================================

async def show_product(update, context):
    query = update.callback_query
    product_id = int(query.data.replace("product_", ""))

    con = db()
    cur = con.cursor()

    cur.execute(
        "SELECT name, price, description FROM products WHERE id=?",
        (product_id,)
    )

    product = cur.fetchone()
    con.close()

    if not product:
        await query.edit_message_text("Mahsulot topilmadi.")
        return

    name, price, description = product

    keyboard = [
        [InlineKeyboardButton(
            "🛒 Buyurtma berish",
            callback_data=f"buy_{product_id}"
        )],
        [InlineKeyboardButton(
            "⬅️ Kategoriyaga qaytish",
            callback_data="catalog"
        )]
    ]

    await query.edit_message_text(
        f"📦 Mahsulot: {name}\n\n"
        f"💰 Narxi: {price:,} so'm\n"
        f"📝 Ma'lumot: {description}",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


# =====================================
# 6. BUYURTMA QABUL QILISH
# =====================================

async def buy_product(update, context):
    query = update.callback_query
    product_id = int(query.data.replace("buy_", ""))

    con = db()
    cur = con.cursor()

    cur.execute(
        "SELECT name, price FROM products WHERE id=?",
        (product_id,)
    )

    product = cur.fetchone()
    con.close()

    if not product:
        await query.message.reply_text("Mahsulot topilmadi.")
        return

    context.user_data["product_name"] = product[0]
    context.user_data["product_price"] = product[1]
    context.user_data["order_step"] = "name"

    await query.message.reply_text(
        "Ism va familiyangizni yozing:"
    )


async def customer_message(update, context):
    step = context.user_data.get("order_step")

    if not step:
        return

    if step == "name":
        name = update.message.text.strip()

        if not name:
            await update.message.reply_text("Ismingizni yozing.")
            return

        context.user_data["customer_name"] = name
        context.user_data["order_step"] = "phone"

        keyboard = [[
            KeyboardButton(
                "📱 Telefon raqamni yuborish",
                request_contact=True
            )
        ]]

        await update.message.reply_text(
            "Telefon raqamingizni yozing yoki tugmani bosing:",
            reply_markup=ReplyKeyboardMarkup(
                keyboard,
                resize_keyboard=True,
                one_time_keyboard=True
            )
        )

    elif step == "phone":

        if update.message.contact:
            phone = update.message.contact.phone_number
        else:
            phone = update.message.text.strip()

        name = context.user_data["customer_name"]
        product_name = context.user_data["product_name"]
        price = context.user_data["product_price"]

        con = db()
        cur = con.cursor()

        cur.execute("""
            INSERT INTO orders
            (user_id, customer_name, phone, product_name, price)
            VALUES (?, ?, ?, ?, ?)
        """, (
            update.effective_user.id,
            name,
            phone,
            product_name,
            price
        ))

        order_id = cur.lastrowid

        con.commit()
        con.close()

        await update.message.reply_text(
            f"✅ Buyurtmangiz qabul qilindi!\n\n"
            f"Buyurtma: #{order_id}\n"
            f"Mahsulot: {product_name}\n"
            f"Narxi: {price:,} so'm\n\n"
            f"Tez orada siz bilan bog'lanamiz.",
            reply_markup=ReplyKeyboardMarkup(
                [["🛍 Katalog"]],
                resize_keyboard=True
            )
        )

        # Buyurtmani adminga yuborish
        if ADMIN_ID != 123456789:
            await context.bot.send_message(
                chat_id=ADMIN_ID,
                text=(
                    f"📦 YANGI BUYURTMA!\n\n"
                    f"Raqam: #{order_id}\n"
                    f"Mijoz: {name}\n"
                    f"Telefon: {phone}\n"
                    f"Mahsulot: {product_name}\n"
                    f"Narxi: {price:,} so'm"
                )
            )

        context.user_data.clear()


# =====================================
# 7. MANZIL VA TELEFON
# =====================================

async def show_address(update, context):
    await update.callback_query.edit_message_text(
        "📍 DO'KON MANZILI\n\n"
        + get_setting("address")
    )


async def show_contact(update, context):
    await update.callback_query.edit_message_text(
        "📞 DO'KON TELEFONI\n\n"
        + get_setting("contact")
    )


# =====================================
# 8. ADMIN PANELI
# =====================================

async def admin(update, context):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("Siz admin emassiz.")
        return

    await update.message.reply_text(
        "👨‍💻 ADMIN PANELI\n\n"
        "/addproduct - Mahsulot qo'shish\n"
        "/products - Mahsulotlar ro'yxati\n"
        "/setprice - Narxni o'zgartirish\n"
        "/deleteproduct - Mahsulotni o'chirish\n"
        "/orders - Buyurtmalarni ko'rish\n"
        "/setaddress - Manzilni o'zgartirish\n"
        "/setcontact - Telefonni o'zgartirish\n"
        "/myid - Telegram ID raqamingiz"
    )


async def myid(update, context):
    await update.message.reply_text(
        f"Sizning Telegram ID raqamingiz: {update.effective_user.id}"
    )


# =====================================
# 9. MAHSULOT QO'SHISH
# =====================================

async def add_product(update, context):
    if not is_admin(update.effective_user.id):
        return

    try:
        data = " ".join(context.args).split("|")

        category = data[0].strip().lower()
        name = data[1].strip()
        price = int(data[2].strip())
        description = data[3].strip()

        if category not in CATEGORIES or price < 0:
            raise ValueError

        con = db()
        cur = con.cursor()

        cur.execute("""
            INSERT INTO products
            (category, name, price, description)
            VALUES (?, ?, ?, ?)
        """, (category, name, price, description))

        product_id = cur.lastrowid

        con.commit()
        con.close()

        await update.message.reply_text(
            f"✅ Mahsulot qo'shildi!\n"
            f"ID: {product_id}\n"
            f"Nomi: {name}\n"
            f"Narxi: {price:,} so'm"
        )

    except (ValueError, IndexError):
        await update.message.reply_text(
            "❌ Format noto'g'ri!\n\n"
            "Namuna:\n"
            "/addproduct idishlar|Chinni idish|250000|12 dona\n\n"
            "Kategoriyalar:\n"
            "idishlar\nblenderlar\nfenlar\ndazmollar"
        )


# =====================================
# 10. MAHSULOTLAR RO'YXATI
# =====================================

async def products(update, context):
    if not is_admin(update.effective_user.id):
        return

    con = db()
    cur = con.cursor()

    cur.execute(
        "SELECT id, name, price, category FROM products"
    )

    rows = cur.fetchall()
    con.close()

    if not rows:
        await update.message.reply_text("Mahsulotlar hali yo'q.")
        return

    text = "📦 MAHSULOTLAR RO'YXATI\n\n"

    for pid, name, price, category in rows:
        text += (
            f"ID: {pid}\n"
            f"Nomi: {name}\n"
            f"Narxi: {price:,} so'm\n"
            f"Kategoriya: {category}\n\n"
        )

    await update.message.reply_text(text)


# =====================================
# 11. NARXNI O'ZGARTIRISH
# =====================================

async def set_price(update, context):
    if not is_admin(update.effective_user.id):
        return

    try:
        product_id = int(context.args[0])
        price = int(context.args[1])

        if price < 0:
            raise ValueError

        con = db()
        cur = con.cursor()

        cur.execute(
            "UPDATE products SET price=? WHERE id=?",
            (price, product_id)
        )

        changed = cur.rowcount

        con.commit()
        con.close()

        if changed:
            await update.message.reply_text(
                f"✅ Narx o'zgartirildi: {price:,} so'm"
            )
        else:
            await update.message.reply_text(
                "Bunday mahsulot ID topilmadi."
            )

    except (ValueError, IndexError):
        await update.message.reply_text(
            "Namuna: /setprice 1 350000"
        )


# =====================================
# 12. MAHSULOTNI O'CHIRISH
# =====================================

async def delete_product(update, context):
    if not is_admin(update.effective_user.id):
        return

    try:
        product_id = int(context.args[0])

        con = db()
        cur = con.cursor()

        cur.execute(
            "DELETE FROM products WHERE id=?",
            (product_id,)
        )

        changed = cur.rowcount

        con.commit()
        con.close()

        await update.message.reply_text(
            "🗑 Mahsulot o'chirildi!"
            if changed else "Mahsulot topilmadi."
        )

    except (ValueError, IndexError):
        await update.message.reply_text(
            "Namuna: /deleteproduct 1"
        )


# =====================================
# 13. BUYURTMALAR
# =====================================

async def orders(update, context):
    if not is_admin(update.effective_user.id):
        return

    con = db()
    cur = con.cursor()

    cur.execute(
        "SELECT * FROM orders ORDER BY id DESC LIMIT 30"
    )

    rows = cur.fetchall()
    con.close()

    if not rows:
        await update.message.reply_text("Buyurtmalar hali yo'q.")
        return

    for order in rows:
        await update.message.reply_text(
            f"📦 Buyurtma #{order[0]}\n"
            f"Mijoz: {order[2]}\n"
            f"Telefon: {order[3]}\n"
            f"Mahsulot: {order[4]}\n"
            f"Narxi: {order[5]:,} so'm"
        )


# =====================================
# 14. MANZILNI O'ZGARTIRISH
# =====================================

async def set_address(update, context):
    if not is_admin(update.effective_user.id):
        return

    value = " ".join(context.args).strip()

    if not value:
        await update.message.reply_text(
            "Namuna: /setaddress Toshkent, Eski bozor"
        )
        return

    set_setting("address", value)

    await update.message.reply_text(
        "✅ Do'kon manzili o'zgartirildi!"
    )


# =====================================
# 15. TELEFONNI O'ZGARTIRISH
# =====================================

async def set_contact(update, context):
    if not is_admin(update.effective_user.id):
        return

    value = " ".join(context.args).strip()

    if not value:
        await update.message.reply_text(
            "Namuna: /setcontact +998901234567"
        )
        return

    set_setting("contact", value)

    await update.message.reply_text(
        "✅ Telefon raqami o'zgartirildi!"
    )


# =====================================
# 16. TUGMALAR
# =====================================

async def buttons(update, context):
    query = update.callback_query
    await query.answer()

    if query.data == "catalog":
        await catalog(update, context)

    elif query.data == "home":
        keyboard = [
            [InlineKeyboardButton("🛍 Katalog", callback_data="catalog")],
            [InlineKeyboardButton("📍 Manzil", callback_data="address")],
            [InlineKeyboardButton("📞 Aloqa", callback_data="contact")]
        ]

        await query.edit_message_text(
            "🏠 Bosh menyu",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )

    elif query.data.startswith("cat_"):
        await show_category(update, context)

    elif query.data.startswith("product_"):
        await show_product(update, context)

    elif query.data.startswith("buy_"):
        await buy_product(update, context)

    elif query.data == "address":
        await show_address(update, context)

    elif query.data == "contact":
        await show_contact(update, context)


# =====================================
# 17. BOTNI ISHGA TUSHIRISH
# =====================================

def main():
    init_db()

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin))
    app.add_handler(CommandHandler("myid", myid))

    app.add_handler(CommandHandler("addproduct", add_product))
    app.add_handler(CommandHandler("products", products))
    app.add_handler(CommandHandler("setprice", set_price))
    app.add_handler(CommandHandler("deleteproduct", delete_product))
    app.add_handler(CommandHandler("orders", orders))

    app.add_handler(CommandHandler("setaddress", set_address))
    app.add_handler(CommandHandler("setcontact", set_contact))

    app.add_handler(CallbackQueryHandler(buttons))

    app.add_handler(
        MessageHandler(
            (filters.TEXT | filters.CONTACT) & ~filters.COMMAND,
            customer_message
        )
    )

    print("🤖 MAGAZIN BOT ISHGA TUSHDI!")

    app.run_polling()


if __name__ == "__main__":
    main()
