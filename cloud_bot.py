import asyncio, difflib, os, sqlite3
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from aiohttp import web
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from geopy.geocoders import Nominatim
from timezonefinder import TimezoneFinder

BOT_TOKEN = "9146392195:AAG2w1mWve4pSbHtKdL8TUPt1YpsMrWs7aw"
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())
scheduler = AsyncIOScheduler(timezone="UTC")
geolocator = Nominatim(user_agent="global_timezones_school_bot")
tf = TimezoneFinder()

conn = sqlite3.connect("bot.db")
cursor = conn.cursor()
cursor.execute("CREATE TABLE IF NOT EXISTS favorites (user_id INTEGER, city_name TEXT, tz_name TEXT, UNIQUE(user_id, city_name))")
conn.commit()

POPULAR_CITIES = {
    "москва": ("Москва", "Europe/Moscow"),
    "нижний новгород": ("Нижний Новгород", "Europe/Moscow"),
    "санкт-петербург": ("Санкт-Петербург", "Europe/Moscow"),
    "питер": ("Санкт-Петербург", "Europe/Moscow"),
    "казань": ("Казань", "Europe/Moscow"),
    "екатеринбург": ("Екатеринбург", "Asia/Yekaterinburg"),
    "новосибирск": ("Новосибирск", "Asia/Novosibirsk"),
    "красноярск": ("Красноярск", "Asia/Krasnoyarsk"),
    "иркутск": ("Иркутск", "Asia/Irkutsk"),
    "владивосток": ("Владивосток", "Asia/Vladivostok"),
    "анадырь": ("Анадырь", "Asia/Anadyr"),
    "петропавловск-камчатский": ("Петропавловск-Камчатский", "Asia/Kamchatka"),
    "калининград": ("Калининград", "Europe/Kaliningrad"),
    "самара": ("Самара", "Europe/Samara"),
    "сочи": ("Сочи", "Europe/Moscow"),
    "минск": ("Минск", "Europe/Minsk"),
    "алматы": ("Алматы", "Asia/Almaty"),
    "астана": ("Астана", "Asia/Almaty"),
    "ташкент": ("Ташкент", "Asia/Tashkent"),
    "лондон": ("Лондон", "Europe/London"),
    "париж": ("Париж", "Europe/Paris"),
    "берлин": ("Берлин", "Europe/Berlin"),
    "рим": ("Рим", "Europe/Rome"),
    "мадрид": ("Мадрид", "Europe/Madrid"),
    "стамбул": ("Стамбул", "Europe/Istanbul"),
    "дубай": ("Дубай", "Asia/Dubai"),
    "токио": ("Токио", "Asia/Tokyo"),
    "сеул": ("Сеул", "Asia/Seoul"),
    "пекин": ("Пекин", "Asia/Shanghai"),
    "шанхай": ("Шанхай", "Asia/Shanghai"),
    "сингапур": ("Сингапур", "Asia/Singapore"),
    "бангкок": ("Бангкок", "Asia/Bangkok"),
    "дели": ("Дели", "Asia/Kolkata"),
    "сидней": ("Сидней", "Australia/Sydney"),
    "мельбурн": ("Мельбурн", "Australia/Melbourne"),
    "окленд": ("Окленд", "Pacific/Auckland"),
    "гонолулу": ("Гонолулу", "Pacific/Honolulu"),
    "анкоридж": ("Анкоридж", "America/Anchorage"),
    "нью-йорк": ("Нью-Йорк", "America/New_York"),
    "вашингтон": ("Вашингтон", "America/New_York"),
    "майами": ("Майами", "America/New_York"),
    "чикаго": ("Чикаго", "America/Chicago"),
    "лос-анджелес": ("Лос-Анджелес", "America/Los_Angeles"),
    "сан-франциско": ("Сан-Франциско", "America/Los_Angeles"),
    "сиэтл": ("Сиэтл", "America/Los_Angeles"),
    "ванкувер": ("Ванкувер", "America/Vancouver"),
    "торонто": ("Торонто", "America/Toronto"),
    "рио-де-жанейро": ("Рио-де-Жанейро", "America/Sao_Paulo"),
    "буэнос-айрес": ("Буэнос-Айрес", "America/Argentina/Buenos_Aires"),
    "каир": ("Каир", "Africa/Cairo"),
    "апиа": ("Апиа (Самоа)", "Pacific/Apia")
}

EN_TO_RU = str.maketrans(
    "qwertyuiop[]asdfghjkl;'zxcvbnm,.QWERTYUIOP{}ASDFGHJKL:\"ZXCVBNM<>",
    "йцукенгшщзхъфывапролджэячсмитьбюЙЦУКЕНГШЩЗХЪФЫВАПРОЛДЖЭЯЧСМИТЬБЮ"
)

def get_tz(q: str):
    if not q:
        return None, None, False
    raw = q.strip().lower()
    matches = difflib.get_close_matches(raw, POPULAR_CITIES.keys(), n=1, cutoff=0.72)
    if matches:
        name, tz = POPULAR_CITIES[matches[0]]
        return name, tz, (matches[0] != raw)
    ru_raw = raw.translate(EN_TO_RU)
    matches_ru = difflib.get_close_matches(ru_raw, POPULAR_CITIES.keys(), n=1, cutoff=0.72)
    if matches_ru:
        name, tz = POPULAR_CITIES[matches_ru[0]]
        return name, tz, True
    try:
        loc = geolocator.geocode(q, language="ru", timeout=8)
        if not loc and ru_raw != raw:
            loc = geolocator.geocode(ru_raw, language="ru", timeout=8)
        if loc:
            tz = tf.timezone_at(lng=loc.longitude, lat=loc.latitude)
            if tz:
                found_name = loc.address.split(",")[0].strip()
                return found_name, tz, (found_name.lower() != raw)
    except Exception:
        pass
    return None, None, False

class BotStates(StatesGroup):
    city_time = State()
    call_1 = State()
    call_2 = State()
    fav_add = State()
    rem_city = State()
    rem_time = State()
    rem_text = State()
    fl_from = State()
    fl_to = State()
    fl_dep = State()
    fl_dur = State()

def main_menu():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="🌍 Время в городе сейчас"), KeyboardButton(text="📞 Сравнить два города")],
        [KeyboardButton(text="⏰ Напоминание по поясу"), KeyboardButton(text="✈️ Калькулятор перелёта")],
        [KeyboardButton(text="⭐ Избранные города")],
    ], resize_keyboard=True)

def utc_str(dt: datetime):
    m = int(dt.utcoffset().total_seconds() // 60)
    s = "+" if m >= 0 else "-"
    h, mn = divmod(abs(m), 60)
    return f"UTC{s}{h}" if mn == 0 else f"UTC{s}{h}:{mn:02d}"
def format_city_time(c: str, tz: str, fixed: bool):
    nc, nm = datetime.now(ZoneInfo(tz)), datetime.now(ZoneInfo("Europe/Moscow"))
    diff = f"{(nc.utcoffset().total_seconds() - nm.utcoffset().total_seconds()) / 3600:+.1f}".replace(".0", "")
    st = "🟢 Сейчас день (удобно звонить)" if 9 <= nc.hour < 22 else "🔴 Сейчас ночь (лучше написать)"
    hint = f"🔎 <i>Исправил опечатку → <b>{c}</b></i>\n" if fixed else ""
    return f"{hint}🌍 <b>{c}</b> ({utc_str(nc)})\n🕒 Время: <b>{nc.strftime('%H:%M:%S')}</b>\n📅 Дата: {nc.strftime('%d.%m.%Y')}\n↔️ С Москвой: <b>{diff} ч.</b>\n\n{st}"

@dp.message(Command("start"))
async def cmd_start(m: types.Message, state: FSMContext):
    await state.clear()
    await m.answer("👋 Привет! Я <b>Мировые часовые пояса</b>.\nВыбери действие или просто напиши название города 👇", reply_markup=main_menu(), parse_mode="HTML")

@dp.message(Command("time"))
@dp.message(F.text == "🌍 Время в городе сейчас")
async def ask_time(m: types.Message, state: FSMContext):
    await state.set_state(BotStates.city_time)
    await m.answer("🏙 Напиши любой город (я пойму даже с опечаткой):")

@dp.message(BotStates.city_time)
async def show_time(m: types.Message, state: FSMContext):
    c, tz, fixed = get_tz(m.text)
    if not tz:
        return await m.answer("❌ Не нашёл такой город. Проверь название и попробуй ещё раз (например: <i>Москва</i>, <i>Токио</i>, <i>Окленд</i>):", parse_mode="HTML")
    await state.clear()
    await m.answer(format_city_time(c, tz, fixed), reply_markup=main_menu(), parse_mode="HTML")

@dp.message(Command("call"))
@dp.message(F.text == "📞 Сравнить два города")
async def call_1(m: types.Message, state: FSMContext):
    await state.set_state(BotStates.call_1)
    await m.answer("1️⃣ В каком городе находишься <b>ты</b>?", parse_mode="HTML")

@dp.message(BotStates.call_1)
async def call_2(m: types.Message, state: FSMContext):
    c, tz, _ = get_tz(m.text)
    if not tz: return await m.answer("❌ Не нашёл город. Напиши ещё раз:")
    await state.update_data(c1=c, tz1=tz)
    await state.set_state(BotStates.call_2)
    await m.answer(f"✅ Твой город: <b>{c}</b>\n2️⃣ В каком городе <b>собеседник</b>?", parse_mode="HTML")

@dp.message(BotStates.call_2)
async def call_res(m: types.Message, state: FSMContext):
    c2, tz2, _ = get_tz(m.text)
    if not tz2: return await m.answer("❌ Не нашёл второй город. Напиши ещё раз:")
    d = await state.get_data()
    c1, tz1 = d["c1"], d["tz1"]
    n1, n2 = datetime.now(ZoneInfo(tz1)), datetime.now(ZoneInfo(tz2))
    diff = (n2.utcoffset().total_seconds() - n1.utcoffset().total_seconds()) / 3600
    ok = "🟢 <b>Можно звонить сейчас!</b>" if (9 <= n1.hour < 22 and 9 <= n2.hour < 22) else "🔴 <b>Сейчас звонить неудобно.</b>"
    good = [(h, int((h + diff) % 24)) for h in range(24) if 9 <= h <= 21 and 9 <= int((h + diff) % 24) <= 21]
    win = f"🕒 Окно (09:00–21:00 у обоих):\n• <b>{c1}</b>: {good[0][0]:02d}:00–{good[-1][0]:02d}:59\n• <b>{c2}</b>: {good[0][1]:02d}:00–{good[-1][1]:02d}:59" if good else "⚠️ Дневные часы не пересекаются."
    await state.clear()
    await m.answer(f"📞 <b>{c1} ↔️ {c2}</b>\n• {c1}: <b>{n1.strftime('%H:%M')}</b> | {c2}: <b>{n2.strftime('%H:%M')}</b>\n• Разница: <b>{diff:+.1f} ч.</b>\n\n{ok}\n\n{win}", reply_markup=main_menu(), parse_mode="HTML")

@dp.message(Command("favorites"))
@dp.message(F.text == "⭐ Избранные города")
async def fav_list(m: types.Message, state: FSMContext):
    await state.clear()
    rows = cursor.execute("SELECT city_name, tz_name FROM favorites WHERE user_id = ?", (m.from_user.id,)).fetchall()
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="➕ Добавить", callback_data="fa")], [InlineKeyboardButton(text="🗑 Очистить", callback_data="fc")]])
    if not rows: return await m.answer("⭐ Список пуст:", reply_markup=kb)
    txt = "⭐ <b>Избранное:</b>\n" + "\n".join([f"• <b>{c}</b>: {datetime.now(ZoneInfo(t)).strftime('%H:%M')} ({utc_str(datetime.now(ZoneInfo(t)))})" for c, t in rows])
    await m.answer(txt, reply_markup=kb, parse_mode="HTML")

@dp.callback_query(F.data == "fa")
async def fa1(cb: types.CallbackQuery, state: FSMContext):
    await state.set_state(BotStates.fav_add)
    await cb.message.answer("🏙 Напиши город:")
    await cb.answer()

@dp.message(BotStates.fav_add)
async def fa2(m: types.Message, state: FSMContext):
    c, tz, _ = get_tz(m.text)
    if not tz: return await m.answer("❌ Не нашёл город. Попробуй ещё раз:")
    cursor.execute("INSERT OR IGNORE INTO favorites VALUES (?, ?, ?)", (m.from_user.id, c, tz))
    conn.commit()
    await state.clear()
    await m.answer(f"✅ <b>{c}</b> добавлен!", reply_markup=main_menu(), parse_mode="HTML")

@dp.callback_query(F.data == "fc")
async def fc(cb: types.CallbackQuery):
    cursor.execute("DELETE FROM favorites WHERE user_id = ?", (cb.from_user.id,))
    conn.commit()
    await cb.message.answer("🗑 Очищено.", reply_markup=main_menu())
    await cb.answer()
async def send_rem(uid, city, t_str, txt, lbl):
    await bot.send_message(uid, f"🔔 <b>НАПОМИНАНИЕ ({lbl})!</b>\n📌 <b>{txt}</b>\n📍 {city}: <b>{t_str}</b>", parse_mode="HTML")

@dp.message(Command("remind"))
@dp.message(F.text == "⏰ Напоминание по поясу")
async def r1(m: types.Message, state: FSMContext):
    await state.set_state(BotStates.rem_city)
    await m.answer("1️⃣ Город события:")

@dp.message(BotStates.rem_city)
async def r2(m: types.Message, state: FSMContext):
    c, tz, _ = get_tz(m.text)
    if not tz: return await m.answer("❌ Не нашёл город. Напиши ещё раз:")
    await state.update_data(ec=c, etz=tz)
    await state.set_state(BotStates.rem_time)
    await m.answer(f"✅ Город: <b>{c}</b>\n2️⃣ Время начала (<b>ЧЧ:ММ</b>):", parse_mode="HTML")

@dp.message(BotStates.rem_time)
async def r3(m: types.Message, state: FSMContext):
    try:
        h, mn = map(int, m.text.strip().replace(".", ":").split(":"))
        assert 0 <= h <= 23 and 0 <= mn <= 59
    except Exception: return await m.answer("❌ Введи как <b>15:30</b>:", parse_mode="HTML")
    await state.update_data(h=h, mn=mn)
    await state.set_state(BotStates.rem_text)
    await m.answer("3️⃣ О чём напомнить?")

@dp.message(BotStates.rem_text)
async def r4(m: types.Message, state: FSMContext):
    await state.update_data(txt=m.text.strip())
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⏰ В начало", callback_data="rem_0")], [InlineKeyboardButton(text="⏳ За 15 мин", callback_data="rem_15")], [InlineKeyboardButton(text="🕐 За 1 час", callback_data="rem_60")]])
    await m.answer("4️⃣ Когда напомнить?", reply_markup=kb)

@dp.callback_query(F.data.startswith("rem_"))
async def r5(cb: types.CallbackQuery, state: FSMContext):
    mins = int(cb.data.split("_")[1])
    d = await state.get_data()
    if not d: return
    ne = datetime.now(ZoneInfo(d["etz"]))
    tgt = ne.replace(hour=d["h"], minute=d["mn"], second=0, microsecond=0)
    if tgt <= ne: tgt += timedelta(days=1)
    lbl = {0: "В начало", 15: "За 15 мин", 60: "За 1 час"}[mins]
    ts = tgt.strftime("%H:%M (%d.%m)")
    scheduler.add_job(send_rem, "date", run_date=(tgt - timedelta(minutes=mins)).astimezone(ZoneInfo("UTC")), args=[cb.from_user.id, d["ec"], ts, d["txt"], lbl])
    await state.clear()
    await cb.message.answer(f"✅ Готово! ({d['ec']}, {ts} — <b>{lbl}</b>)", reply_markup=main_menu(), parse_mode="HTML")
    await cb.answer()

@dp.message(Command("flight"))
@dp.message(F.text == "✈️ Калькулятор перелёта")
async def f1(m: types.Message, state: FSMContext):
    await state.set_state(BotStates.fl_from)
    await m.answer("1️⃣ Город вылета:")

@dp.message(BotStates.fl_from)
async def f2(m: types.Message, state: FSMContext):
    c, tz, _ = get_tz(m.text)
    if not tz: return await m.answer("❌ Не нашёл город вылета. Попробуй ещё раз:")
    await state.update_data(fc=c, ftz=tz)
    await state.set_state(BotStates.fl_to)
    await m.answer(f"✅ Вылет из: <b>{c}</b>\n2️⃣ Город прилёта:", parse_mode="HTML")

@dp.message(BotStates.fl_to)
async def f3(m: types.Message, state: FSMContext):
    c, tz, _ = get_tz(m.text)
    if not tz: return await m.answer("❌ Не нашёл город прилёта. Попробуй ещё раз:")
    await state.update_data(tc=c, ttz=tz)
    await state.set_state(BotStates.fl_dep)
    await m.answer(f"✅ Прилёт в: <b>{c}</b>\n3️⃣ Время вылета (<b>ЧЧ:ММ</b>):", parse_mode="HTML")

@dp.message(BotStates.fl_dep)
async def f4(m: types.Message, state: FSMContext):
    try:
        h, mn = map(int, m.text.strip().replace(".", ":").split(":"))
        assert 0 <= h <= 23 and 0 <= mn <= 59
    except Exception: return await m.answer("❌ Введи как <b>10:30</b>:", parse_mode="HTML")
    await state.update_data(dh=h, dm=mn)
    await state.set_state(BotStates.fl_dur)
    await m.answer("4️⃣ Сколько лететь (<code>8:30</code> или <code>4</code>):", parse_mode="HTML")

@dp.message(BotStates.fl_dur)
async def f5(m: types.Message, state: FSMContext):
    raw = m.text.strip().replace(".", ":")
    try:
        dh, dm = map(int, raw.split(":")) if ":" in raw else (int(raw), 0)
    except Exception:
        return await m.answer("❌ Введи как <b>8:30</b> или <b>4</b>:", parse_mode="HTML")
    d = await state.get_data()
    tz_from = ZoneInfo(d["ftz"])
    tz_to = ZoneInfo(d["ttz"])

    now_from = datetime.now(tz_from)
    dep_local = datetime(now_from.year, now_from.month, now_from.day, d["dh"], d["dm"], tzinfo=tz_from)

    dep_utc = dep_local.astimezone(ZoneInfo("UTC"))
    arr_utc = dep_utc + timedelta(hours=dh, minutes=dm)
    arr_local = arr_utc.astimezone(tz_to)

    day_diff = (arr_local.date() - dep_local.date()).days
    if day_diff > 0:
        note = " (след. день 📅)"
    elif day_diff < 0:
        note = " (пред. день 📅 — во «вчера»!)"
    else:
        note = ""

    await state.clear()
    await m.answer(
        f"✈️ <b>{d['fc']} → {d['tc']}</b>\n"
        f"🛫 Вылет: <b>{dep_local.strftime('%H:%M')}</b> | ⏱ В пути: <b>{dh} ч. {dm} мин.</b>\n"
        f"🛬 Прилёт ({d['tc']}): <b>{arr_local.strftime('%H:%M')}</b>{note}",
        reply_markup=main_menu(),
        parse_mode="HTML",
    )

@dp.message(F.text)
async def fallback_city(m: types.Message):
    c, tz, fixed = get_tz(m.text)
    if tz:
        return await m.answer(format_city_time(c, tz, fixed), reply_markup=main_menu(), parse_mode="HTML")
    await m.answer("🤔 Не понял команду или не нашёл такой город. Выбери действие в меню ниже или напиши название города правильно 👇", reply_markup=main_menu())

async def handle_ping(request):
    return web.Response(text="Bot is alive 24/7!")

async def main():
    app = web.Application()
    app.router.add_get("/", handle_ping)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 8080))
    await web.TCPSite(runner, "0.0.0.0", port).start()
    scheduler.start()
    print("✅ Облачный бот запущен 24/7!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
