import os
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

# =========================
# CONFIG
# =========================
TOKEN = os.getenv("BOT_TOKEN")

PRODUCT_NAME = "روح های جنگلی شب تاب"
PRODUCT_CODE = "890"
PRICE = 89000

ADMIN_IDS = ["Mohamab1223459", "Aminfinisher"]

# =========================
# WEB SERVER (FOR RENDER)
# =========================
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running")

def run_web():
    port = int(os.environ.get("PORT", 10000))
    HTTPServer(("0.0.0.0", port), Handler).serve_forever()

threading.Thread(target=run_web).start()

# =========================
# DATABASE
# =========================
conn = sqlite3.connect("orders.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT,
    product TEXT,
    model TEXT,
    status TEXT,
    address TEXT
)
""")
conn.commit()

# =========================
# MENUS
# =========================
main_menu = ReplyKeyboardMarkup(
    [
        ["🛒 خرید محصول جدید"],
        ["📦 لیست سفارش های من"],
        ["💬 پشتیبانی"],
        ["📢 کانال های ما"]
    ],
    resize_keyboard=True
)

model_menu = ReplyKeyboardMarkup(
    [
        ["مدل 1","مدل 2","مدل 3"],
        ["مدل 4","مدل 5","مدل 6"],
        ["مدل 7"],
        ["🔙 برگشت"]
    ],
    resize_keyboard=True
)

payment_menu = ReplyKeyboardMarkup(
    [["💳 کارت به کارت"], ["🔙 برگشت"]],
    resize_keyboard=True
)

# =========================
# START
# =========================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🌿 به فروشگاه روح‌های جنگلی شب‌تاب خوش آمدید",
        reply_markup=main_menu
    )

# =========================
# HANDLER
# =========================
async def handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user_id = str(update.effective_user.id)

    # BUY
    if text == "🛒 خرید محصول جدید":
        await update.message.reply_text(
            f"🛒 محصول موجود:\n{PRODUCT_NAME}\n\n💰 قیمت: {PRICE} تومان\n\nکد: {PRODUCT_CODE}",
        )
        await update.message.reply_text("🎯 لطفا مدل را انتخاب کنید:", reply_markup=model_menu)
        return

    # MODEL SELECT
    if text.startswith("مدل"):
        cursor.execute(
            "INSERT INTO orders (user_id, product, model, status) VALUES (?, ?, ?, ?)",
            (user_id, PRODUCT_NAME, text, "waiting_payment")
        )
        conn.commit()

        await update.message.reply_text(
            f"🛒 سفارش شما:\n{PRODUCT_NAME}\n{text}\n\n💰 مبلغ: {PRICE} تومان",
            reply_markup=payment_menu
        )
        return

    # PAYMENT
    if text == "💳 کارت به کارت":
        cursor.execute("SELECT id FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 1", (user_id,))
        order = cursor.fetchone()

        if order:
            order_id = order[0]

            cursor.execute("UPDATE orders SET status=? WHERE id=?", ("waiting_receipt", order_id))
            conn.commit()

            for admin in ADMIN_IDS:
                await context.bot.send_message(
                    chat_id=admin,
                    text=f"🔔 سفارش جدید\nUser: {user_id}\nOrder: {order_id}\nStatus: Payment"
                )

            await update.message.reply_text(
                f"""💳 شماره سفارش: #{order_id}

شماره کارت:
6277601423137387

به نام: زهرا شمشیری

💰 مبلغ: {PRICE} تومان

📩 لطفاً فیش پرداخت را ارسال کنید"""
            )
        return

    # RECEIPT
    if update.message.photo:
        cursor.execute("SELECT id FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 1", (user_id,))
        order = cursor.fetchone()

        if order:
            order_id = order[0]

            cursor.execute("UPDATE orders SET status=? WHERE id=?", ("waiting_address", order_id))
            conn.commit()

            for admin in ADMIN_IDS:
                await context.bot.send_photo(
                    chat_id=admin,
                    photo=update.message.photo[-1].file_id,
                    caption=f"📥 فیش پرداخت\nOrder #{order_id}\nUser: {user_id}"
                )

            await update.message.reply_text(
                "📍 لطفاً آدرس کامل + کد پستی + شماره تماس را ارسال کنید"
            )
        return

    # ADDRESS
    cursor.execute("SELECT id FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 1", (user_id,))
    order = cursor.fetchone()

    if order and not text.startswith("/"):
        order_id = order[0]
        cursor.execute("UPDATE orders SET status=?, address=? WHERE id=?", ("done", text, order_id))
        conn.commit()

        for admin in ADMIN_IDS:
            await context.bot.send_message(
                chat_id=admin,
                text=f"📦 سفارش کامل شد\nOrder #{order_id}\nAddress: {text}"
            )

        await update.message.reply_text("✅ سفارش شما ثبت شد. ممنون 🙏")
        return

# =========================
# RUN BOT
# =========================
app = ApplicationBuilder().token(TOKEN).build()

app.add_handler(CommandHandler("start", start))
app.add_handler(MessageHandler(filters.ALL, handler))

print("Bot is running...")
app.run_polling()