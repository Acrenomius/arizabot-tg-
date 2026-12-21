import asyncio
import logging
import os
import sqlite3
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from google import genai
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler

class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running!")

def run_health_server():
    port = int(os.getenv("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    server.serve_forever()

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

if not BOT_TOKEN or not GEMINI_API_KEY:
    raise ValueError("BOT_TOKEN va GEMINI_API_KEY .env faylida bo'lishi shart!")

client = genai.Client(api_key=GEMINI_API_KEY)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Biznes haqida qisqa kontekst (mijozga qarab osongina o'zgartiriladi)
BUSINESS_CONTEXT = """
Siz zamonaviy o'quv markazi yoki xizmat ko'rsatish biznesining yordamchi botisiz.
Mijozlarga o'zbek tilida, qisqa, tushunarli va xushmuomala javob bering.
- Ish vaqti: Dushanba–Shanba, 09:00–19:00
- Asosiy xizmatlar: Ingliz tili (IELTS/General), IT/Python kurslari
- Aloqa: @username yoki /ariza buyrug'i orqali ariza qoldirish
Agar savol sizga noma'lum bo'lsa, mijozni "Ariza qoldirish" tugmasiga yo'naltiring.
"""

DB_PATH = "leads.db"


def init_db() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS leads (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                full_name TEXT,
                phone TEXT,
                note TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


def save_lead(user_id: int, full_name: str, phone: str, note: str) -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            "INSERT INTO leads (user_id, full_name, phone, note) VALUES (?, ?, ?, ?)",
            (user_id, full_name, phone, note),
        )


def get_recent_leads(limit: int = 10) -> list[tuple]:
    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute(
            "SELECT full_name, phone, note, created_at FROM leads ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()


class LeadForm(StatesGroup):
    name = State()
    phone = State()
    note = State()


main_kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="📝 Ariza qoldirish"), KeyboardButton(text="ℹ️ Ma'lumot")],
    ],
    resize_keyboard=True,
)

cancel_kb = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="❌ Bekor qilish")]],
    resize_keyboard=True,
)


@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "Assalomu alaykum! Men AI yordamchi botman.\n\n"
        "• Istalgan savolingizni yozing — AI javob beradi.\n"
        "• Buyurtma yoki kursga yozilish uchun <b>Ariza qoldirish</b> tugmasini bosing.",
        parse_mode="HTML",
        reply_markup=main_kb,
    )


@dp.message(Command("leads"))
async def cmd_leads(message: Message) -> None:
    if message.from_user.id != ADMIN_ID:
        return
    rows = get_recent_leads(10)
    if not rows:
        await message.answer("Hozircha arizalar yo'q.")
        return
    text = "<b>Oxirgi 10 ta ariza:</b>\n\n"
    for name, phone, note, created_at in rows:
        text += f"• <b>{name}</b> | {phone}\n  <i>{note}</i> ({created_at})\n\n"
    await message.answer(text, parse_mode="HTML")


@dp.message(F.text == "❌ Bekor qilish")
async def cancel_form(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Ariza bekor qilindi.", reply_markup=main_kb)


@dp.message(F.text == "ℹ️ Ma'lumot")
async def show_info(message: Message) -> None:
    await message.answer(
        "<b>Ish vaqti:</b> Dushanba–Shanba, 09:00–19:00\n"
        "<b>Xizmatlar:</b> Savollarga 24/7 AI javob va tezkor ariza qabul qilish.\n"
        "Savolingiz bo'lsa, to'g'ridan-to'g'ri yozishingiz mumkin.",
        parse_mode="HTML",
        reply_markup=main_kb,
    )


@dp.message(Command("ariza"))
@dp.message(F.text == "📝 Ariza qoldirish")
async def start_lead_form(message: Message, state: FSMContext) -> None:
    await state.set_state(LeadForm.name)
    await message.answer("Ismingizni kiriting:", reply_markup=cancel_kb)


@dp.message(LeadForm.name)
async def process_name(message: Message, state: FSMContext) -> None:
    await state.update_data(name=message.text.strip())
    await state.set_state(LeadForm.phone)
    await message.answer("Telefon raqamingizni kiriting (masalan: +998901234567):")


@dp.message(LeadForm.phone)
async def process_phone(message: Message, state: FSMContext) -> None:
    await state.update_data(phone=message.text.strip())
    await state.set_state(LeadForm.note)
    await message.answer("Qaysi xizmat yoki savol bo'yicha murojaat qilyapsiz?")


@dp.message(LeadForm.note)
async def process_note(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    name = data["name"]
    phone = data["phone"]
    note = message.text.strip()

    save_lead(message.from_user.id, name, phone, note)
    await state.clear()

    await message.answer(
        "Rahmat! Arizangiz qabul qilindi. Tez orada siz bilan bog'lanamiz.",
        reply_markup=main_kb,
    )

    if ADMIN_ID:
        admin_text = (
            "🆕 <b>Yangi ariza!</b>\n"
            f"👤 Ism: {name}\n"
            f"📞 Tel: {phone}\n"
            f"📝 Izoh: {note}\n"
            f"🆔 User ID: <code>{message.from_user.id}</code>"
        )
        await bot.send_message(ADMIN_ID, admin_text, parse_mode="HTML")


@dp.message(F.text)
async def ai_faq_reply(message: Message) -> None:
    try:
        prompt = f"{BUSINESS_CONTEXT}\n\nMijoz savoli: {message.text}"
        response = await asyncio.to_thread(
            client.models.generate_content,
            model="gemini-2.5-flash",
            contents=prompt,
        )
        reply_text = response.text or "Kechirasiz, javob tayyorlab bo'lmadi. Qayta urinib ko'ring."
        await message.answer(reply_text, reply_markup=main_kb)
    except Exception as e:
        logging.exception("Gemini API xatosi: %s", e)
        await message.answer(
            "Hozircha AI xizmatida vaqtinchalik uzilish bor. Iltimos, 'Ariza qoldirish' tugmasidan foydalaning.",
            reply_markup=main_kb,
        )


async def main() -> None:
    threading.Thread(target=run_health_server, daemon=True).start()
    init_db()
    logging.info("Bot ishga tushdi...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
