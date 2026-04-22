import asyncio
import sqlite3
import random
import os
import re
from datetime import datetime
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, LabeledPrice, PreCheckoutQuery, FSInputFile

# --- НАСТРОЙКИ ---
BOT_TOKEN = "*****************************************"
ADMIN_IDS = [8486687883, 6292526038]
IMAGES_DIR = "images"
user_inventory_index = {}
# --- БД ---
class Database:
    def __init__(self, db_file="bot_data.db"):
        self.db_file = db_file
        self.init_db()

    def init_db(self):
        with sqlite3.connect(self.db_file) as conn:
            cursor = conn.cursor()
            cursor.execute('''CREATE TABLE IF NOT EXISTS users 
                              (user_id INTEGER PRIMARY KEY, count INTEGER, last_date TEXT, extra_count INTEGER)''')
            cursor.execute('''CREATE TABLE IF NOT EXISTS items
                              (user_id INTEGER, item_name TEXT, count INTEGER)''')
            cursor.execute('''CREATE TABLE IF NOT EXISTS market_listings
                              (id INTEGER PRIMARY KEY AUTOINCREMENT,
                               seller_id INTEGER,
                               item_name TEXT,
                               price INTEGER,
                               timestamp TEXT)''')
            conn.commit()

    def get_user_data(self, user_id):
        today = datetime.now().strftime("%Y-%m-%d")
        with sqlite3.connect(self.db_file) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT count, last_date, extra_count FROM users WHERE user_id = ?", (user_id,))
            row = cursor.fetchone()
            if not row:
                cursor.execute("INSERT INTO users VALUES (?, ?, ?, ?)", (user_id, 0, today, 0))
                conn.commit()
                return 0, today, 0
            count, last_date, extra = row
            if last_date != today:
                cursor.execute("UPDATE users SET count = 0, last_date = ? WHERE user_id = ?", (today, user_id))
                conn.commit()
                count = 0
            return count, last_date, extra

    def use_case(self, user_id):
        with sqlite3.connect(self.db_file) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT count, extra_count FROM users WHERE user_id = ?", (user_id,))
            data = cursor.fetchone()
            if data:
                count, extra = data
                if extra > 0:
                    cursor.execute("UPDATE users SET extra_count = extra_count - 1 WHERE user_id = ?", (user_id,))
                else:
                    cursor.execute("UPDATE users SET count = count + 1 WHERE user_id = ?", (user_id,))
                conn.commit()

    def add_extra_cases(self, user_id, amount):
        with sqlite3.connect(self.db_file) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
            if not cursor.fetchone():
                today = datetime.now().strftime("%Y-%m-%d")
                cursor.execute("INSERT INTO users VALUES (?, ?, ?, ?)", (user_id, 0, today, 0))
            cursor.execute("UPDATE users SET extra_count = extra_count + ? WHERE user_id = ?", (amount, user_id))
            conn.commit()

    def add_item(self, user_id, item_name):
        with sqlite3.connect(self.db_file) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT count FROM items WHERE user_id=? AND item_name=?", (user_id, item_name))
            row = cursor.fetchone()
            if row:
                cursor.execute("UPDATE items SET count = count + 1 WHERE user_id=? AND item_name=?", (user_id, item_name))
                conn.commit()
                return True
            else:
                cursor.execute("INSERT INTO items VALUES (?, ?, ?)", (user_id, item_name, 1))
                conn.commit()
                return False

    def get_items(self, user_id):
        with sqlite3.connect(self.db_file) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT item_name, count FROM items WHERE user_id=?", (user_id,))
            return cursor.fetchall()

    def remove_item(self, user_id, item_name, count=1):
        with sqlite3.connect(self.db_file) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT count FROM items WHERE user_id=? AND item_name=?", (user_id, item_name))
            row = cursor.fetchone()
            if row and row[0] > count:
                cursor.execute("UPDATE items SET count = count - ? WHERE user_id=? AND item_name=?", (count, user_id, item_name))
            else:
                cursor.execute("DELETE FROM items WHERE user_id=? AND item_name=?", (user_id, item_name))
            conn.commit()

db = Database()

# --- КОНФИГ ---
ITEM_PRICES = {
    "Демон Информатэк": 2,
    "Злой информатик": 1,
    "Король Информатик": 5,
    "Веном Информатик": 3
}

CASES_CONFIG = {
    "rare": {
        "name": "Редкий🐛",
        "chance": 30,
        "case_file": "RareCase.jpg",
        "items": [
            {"name": "Демон Информатэк", "file": "DemonI.jpg", "weight": 60},
            {"name": "Злой информатик", "file": "AngryI.jpg", "weight": 40},
            {"name": "Петушара Информатэк", "file": "ChickI.jpg", "weight": 60},
            {"name": "Ангел Информатик", "file": "AngelI.jpg", "weight": 40},
            {"name": "Радиоактивный Информатик", "file": "RadI.jpg", "weight": 40},
            {"name": "Амэриканский Блогер Информатик", "file": "SkibidiBallsI.jpg", "weight": 40},
            {"name": "Чеэтонахуй Информатик", "file": "YashikI.jpg", "weight": 40},
            {"name": "Кибер Информатик", "file": "wifiI.jpg", "weight": 40},
            {"name": "Бородатый информатик", "file": "BeardI.jpg", "weight": 40},
            {"name": "Вселленая Информатиков", "file": "GalaxyI.jpg", "weight": 40},
            {"name": "Любящий Информатик", "file": "LovelyI.jpg", "weight": 40}
        ]
    },
    "legendary": {
        "name": "Легендарный⭐",
        "chance": 15,
        "case_file": "LegCase.jpg",
        "items": [
            {"name": "Король Информатик", "file": "KingI.jpg", "weight": 80},
            {"name": "Папа Информатик", "file": "FatherI.jpg", "weight": 80},
            {"name": "Вадалаз Информатик(Тимофей)", "file": "VodI.jpg", "weight": 80},
            {"name": "Обычный Информатик", "file": "I.jpg", "weight": 20},
            {"name": "Веном Информатик", "file": "VenomI.jpg", "weight": 20},
            {"name": "Информатэк в руинах", "file": "RuinI.jpg", "weight": 20},
            {"name": "Информатэк Кактус", "file": "CactusI.jpg", "weight": 20},
            {"name": "Käärijä информатик", "file": "RamSym.jpg", "weight": 20},
            {"name": "Глитч Информатик", "file": "GlitchI.jpg", "weight": 20},
            {"name": "Травяной Информатик", "file": "GrassI.jpg", "weight": 20},
            {"name": "Амогус Информатик", "file": "AmogusI.jpg", "weight": 20},
            {"name": "Арбузный Информатик", "file": "MelonI.jpg", "weight": 20},
            {"name": "Лысый плаки плаки", "file": "BaldI.jpg", "weight": 20}
        ]
    },
    "super_legendary": {
        "name": "Сверхлегендарный🔥",
        "chance": 4,
        "case_file": "SLegCase.jpg",
        "items": [
            {"name": "Эврей Информатик✡️", "file": "JewI.jpg", "weight": 50},
            {"name": "Ahhhhh Информатик", "file": "AhI.jpg", "weight": 50},
            {"name": "Мега Король Информатик", "file": "MKingI.jpg", "weight": 50},
            {"name": "Попущеный Информатик", "file": "PoI.jpg", "weight": 50},
            {"name": "Богатый Информатик", "file": "RichI.jpg", "weight": 50},
            {"name": "Священник Информатик", "file": "CFI.jpg", "weight": 50}
        ]
    },
    "fantasy": {
        "name": "Фэнтази🦄",
        "chance": 1,
        "case_file": "FanCase.jpg",
        "items": [
            {"name": "Жирдяй Информатик", "file": "FatI.jpg", "weight": 50},
            {"name": "Секретный котость Информатик", "file": "KotI.jpg", "weight": 50},
            {"name": "Бля я хз как его вроде детроид", "file": "DetroidI.jpg", "weight": 50},
            {"name": "Перевернутый Информатик", "file": "UDI.jpg", "weight": 50},
            {"name": "ZZZ", "file": "ZZZI.jpg", "weight": 50},
            {"name": "Бабочка", "file": "ButtI.jpg", "weight": 50},
            {"name": "Китайская информатика 3000 ультра мега поко чоко сигма чери тихо", "file": "Chinesse3000.jpg", "weight": 100}
        ]
    },
    "Unknown": {
        "name": "??? НЕИ3В3СТН0СТb ???",
        "chance": 0.25,
        "case_file": "UNKCase.jpg",
        "items": [
            {"name": "Майнкрафтовый информатик", "file": "MinecraftI.jpg", "weight": 50},
            {"name": "THEFOGISCOMINGTHEFOGISCOMINGTHEFOGISCOMING", "file": "TFIC.jpg", "weight": 50},
            {"name": "Стероидовый информатик", "file": "SigmaI.jpg", "weight": 50},
            {"name": "Супер Сигма Скибиди Секретка(p.s я не хотел этого добавлять)", "file": "SuperSecretSigmaSkibidi.jpg", "weight": 50},
            {"name": "676767(Информатик тут даун)", "file": "SixSevenI.jpg", "weight": 50},
            {"name": "Пират информатик", "file": "PirateI.jpg", "weight": 50},
            {"name": "Попущеный за решеткой информатик", "file": "PrizonerI.jpg", "weight": 50},
            {"name": "Шут информатик", "file": "JokeI.jpg", "weight": 50},
            {"name": "Anime super naruto sigma информатик", "file": "AnimeI.jpg", "weight": 50},
            {"name": "Боксер информатик", "file": "BoxerI.jpg", "weight": 50},
            {"name": "Красноглазый Информатик", "file": "SkibidiI.jpg", "weight": 100}
        ]
    },
}

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# --- START ---
@dp.message(Command("start"))
async def start(message: types.Message):
    builder = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎲 Открыть кейс", callback_data="open_random")],
        [InlineKeyboardButton(text="💰 Купить 10 попыток (20⭐)", callback_data="buy_cases")]
    ])
    count, _, extra = db.get_user_data(message.from_user.id)

    await message.answer(
        f" Добро пожаловать!\n\n"
        f" Бесплатных сегодня: {max(0, 10 - count)}/10\n"
        f" Платных попыток: {extra}\n\n"
        f" Команды:\n"
        f"/items — инвентарь\n"
        f"/help — помощь\n"
        f"/support — Связь с нами \n"
        f"/shop — магазин предметов\n"
        f"/market — рынок игроков\n\n"
        f"Наш канал: @InformatikCase",
        reply_markup=builder
    )

# --- ИНВЕНТАРЬ ---
@dp.message(Command("items"))
async def items_list(message: types.Message):
    items = db.get_items(message.from_user.id)

    if not items:
        await message.answer("📭 У тебя нет предметов")
        return

    text = "📦 Твой инвентарь:\n\n"

    for name, count in items:
        text += f"• {name} x{count}\n"

        if name in ITEM_PRICES:
            text += f"  └ Продать боту: {ITEM_PRICES[name]} попыток\n"

    text += "\n💡 Продать боту: /sell_to_shop <название>"
    text += "\n💱 Выставить на рынок: /sell_item \"название\" цена"

    await message.answer(text)

    # старт просмотра
    user_inventory_index[message.from_user.id] = 0
    await show_inventory_item(message, message.from_user.id)


# =======================
# ПОКАЗ ПРЕДМЕТА
# =======================
async def show_inventory_item(target, user_id):
    items = db.get_items(user_id)

    if not items:
        await target.answer("📭 Пусто")
        return

    index = user_inventory_index.get(user_id, 0)

    if index < 0:
        index = 0
    if index >= len(items):
        index = len(items) - 1

    user_inventory_index[user_id] = index

    name, count = items[index]

    text = (
        f"📦 {name}\n"
        f"📊 Кол-во: {count}\n"
        f"📍 {index + 1}/{len(items)}"
    )

    if name in ITEM_PRICES:
        text += f"\n💰 Цена: {ITEM_PRICES[name]} попыток"

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="⬅️", callback_data="inv_prev"),
            InlineKeyboardButton(text="➡️", callback_data="inv_next")
        ]
    ])

    # --- НАХОДИМ КАРТИНКУ ---
    found_item = None
    for case in CASES_CONFIG.values():
        for item in case["items"]:
            if item["name"] == name:
                found_item = item
                break

    item_file_path = ""
    if found_item:
        item_file_path = os.path.join(IMAGES_DIR, found_item.get("file", ""))

    # --- ОТПРАВКА ---
    try:
        if os.path.exists(item_file_path):
            photo = FSInputFile(item_file_path)

            if isinstance(target, types.Message):
                await target.answer_photo(
                    photo=photo,
                    caption=text,
                    reply_markup=keyboard
                )
            else:
                from aiogram.types import InputMediaPhoto
                await target.message.edit_media(
                    media=InputMediaPhoto(
                        media=photo,
                        caption=text
                    ),
                    reply_markup=keyboard
                )
        else:
            if isinstance(target, types.Message):
                await target.answer(text, reply_markup=keyboard)
            else:
                await target.message.edit_text(text, reply_markup=keyboard)

    except Exception as e:
        print("Inventory error:", e)


# =======================
# ВПЕРЁД
# =======================
@dp.callback_query(F.data == "inv_next")
async def inv_next(call: types.CallbackQuery):
    items = db.get_items(call.from_user.id)

    if not items:
        await call.answer()
        return

    idx = user_inventory_index.get(call.from_user.id, 0)

    if idx < len(items) - 1:
        user_inventory_index[call.from_user.id] = idx + 1

    await show_inventory_item(call.message, call.from_user.id)
    await call.answer()


# =======================
# НАЗАД
# =======================
@dp.callback_query(F.data == "inv_prev")
async def inv_prev(call: types.CallbackQuery):
    idx = user_inventory_index.get(call.from_user.id, 0)

    if idx > 0:
        user_inventory_index[call.from_user.id] = idx - 1

    await show_inventory_item(call.message, call.from_user.id)
    await call.answer()

# --- ПРОДАЖА БОТУ ---
@dp.message(Command("sell_to_shop"))
async def sell_to_shop(message: types.Message):
    try:
        args = message.text.replace("/sell_to_shop", "").strip()
        
        if not args:
            items = db.get_items(message.from_user.id)
            if not items:
                await message.answer("❌ У вас нет предметов для продажи!\n\nОткройте кейсы: /start")
                return
            
            sellable = []
            for name, count in items:
                if name in ITEM_PRICES:
                    sellable.append(f"• {name} x{count} -> {ITEM_PRICES[name]} попыток")
            
            if sellable:
                text = "📦 Предметы для продажи боту:\n\n" + "\n".join(sellable)
                text += "\n\n💡 Продать: /sell_to_shop <название>\n"
                text += "Пример: /sell_to_shop Демон Информатэк"
                await message.answer(text)
            else:
                await message.answer("❌ У вас нет предметов, которые можно продать боту!")
            return
        
        items = db.get_items(message.from_user.id)
        user_items = {name: count for name, count in items}
        
        found_item = None
        for item_name in user_items.keys():
            if item_name.lower() == args.lower():
                found_item = item_name
                break
        
        if not found_item:
            for item_name in user_items.keys():
                if args.lower() in item_name.lower():
                    found_item = item_name
                    break
        
        if not found_item:
            await message.answer(f"❌ Предмет '{args}' не найден!\n\nПроверьте инвентарь: /items")
            return
        
        item_name = found_item
        price_per_item = ITEM_PRICES.get(item_name)
        
        if not price_per_item:
            await message.answer(f"❌ Предмет '{item_name}' нельзя продать боту")
            return
        
        db.remove_item(message.from_user.id, item_name)
        db.add_extra_cases(message.from_user.id, price_per_item)
        _, _, new_extra = db.get_user_data(message.from_user.id)
        
        await message.answer(
            f"✅ Продажа боту!\n\n"
            f"📦 Продано: {item_name}\n"
            f"💰 Получено: {price_per_item} попыток\n"
            f"💎 Теперь у вас: {new_extra} попыток\n\n"
            f"🎲 Открыть кейс: /start"
        )
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")

# --- ПРОДАЖА НА РЫНОК ---
@dp.message(Command("sell_item"))
async def sell_item_on_market(message: types.Message):
    try:
        text = message.text.replace("/sell_item", "").strip()
        
        if not text:
            await message.answer(
                "📋 Как продать предмет на рынок:\n\n"
                "/sell_item \"название предмета\" цена\n\n"
                "Примеры:\n"
                "/sell_item \"Демон Информатэк\" 5\n"
                "/sell_item Король 10\n\n"
                "Продажа боту (проще):\n"
                "/sell_to_shop Демон Информатэк"
            )
            return
        
        price_match = re.search(r'(\d+)$', text)
        if not price_match:
            await message.answer("❌ Не указана цена!\n\nПример: /sell_item \"Демон Информатэк\" 5")
            return
        
        price = int(price_match.group(1))
        item_name_raw = text[:price_match.start()].strip().strip('"').strip("'").strip()
        
        if not item_name_raw:
            await message.answer("❌ Не указано название предмета!")
            return
        
        if price < 1:
            await message.answer("❌ Цена должна быть больше 0")
            return
        
        correct_name = None
        for case in CASES_CONFIG.values():
            for item in case["items"]:
                if item["name"].lower() == item_name_raw.lower():
                    correct_name = item["name"]
                    break
            if correct_name:
                break
        
        if not correct_name:
            user_items = db.get_items(message.from_user.id)
            if user_items:
                items_list = "\n".join([f"• {name}" for name, _ in user_items[:10]])
                await message.answer(f"❌ Предмет '{item_name_raw}' не найден!\n\n📦 Ваш инвентарь:\n{items_list}")
            else:
                await message.answer("❌ У вас нет предметов для продажи!")
            return
        
        item_name = correct_name
        items = db.get_items(message.from_user.id)
        user_items = {name: count for name, count in items}
        
        if item_name not in user_items:
            await message.answer(f"❌ У вас нет предмета '{item_name}'")
            return
        
        db.remove_item(message.from_user.id, item_name)
        
        with sqlite3.connect(db.db_file) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO market_listings (seller_id, item_name, price, timestamp) VALUES (?, ?, ?, ?)",
                (message.from_user.id, item_name, price, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
            )
            conn.commit()
            listing_id = cursor.lastrowid
        
        await message.answer(
            f"✅ Предмет выставлен на продажу!\n\n"
            f"📦 {item_name}\n"
            f"💰 Цена: {price} попыток\n"
            f"🆔 ID: {listing_id}\n\n"
            f"• Купить: /buy_item {listing_id}\n"
            f"• Снять: /cancel_sale {listing_id}\n"
            f"• Все объявления: /market"
        )
    except ValueError:
        await message.answer("❌ Цена должна быть числом!\n\nПример: /sell_item \"Демон Информатэк\" 5")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")

# --- ПОСМОТРЕТЬ РЫНОК ---
@dp.message(Command("market"))
async def view_market(message: types.Message):
    with sqlite3.connect(db.db_file) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, seller_id, item_name, price FROM market_listings ORDER BY timestamp DESC")
        listings = cursor.fetchall()
    
    if not listings:
        await message.answer("📭 Рынок пуст!\n\nЧтобы продать: /sell_item \"название\" цена")
        return
    
    text = "🏪 РЫНОК\n\n"
    for listing_id, seller_id, item_name, price in listings:
        try:
            seller = await bot.get_chat(seller_id)
            seller_name = seller.full_name or str(seller_id)
            if len(seller_name) > 20:
                seller_name = seller_name[:17] + "..."
        except:
            seller_name = str(seller_id)
        
        is_mine = " (ваше)" if seller_id == message.from_user.id else ""
        text += f"🆔 {listing_id} | {item_name} | {price} 💰 | {seller_name}{is_mine}\n"
    
    text += "\n💡 Купить: /buy_item <id>"
    text += "\n📦 Продать: /sell_item \"название\" цена"
    text += "\n❌ Снять: /cancel_sale <id>"
    
    await message.answer(text)

# --- КУПИТЬ ПРЕДМЕТ ---
@dp.message(Command("buy_item"))
async def buy_item_from_market(message: types.Message):
    try:
        parts = message.text.split()
        if len(parts) < 2:
            await message.answer("❌ Использование: /buy_item <id_объявления>")
            return
        
        listing_id = int(parts[1])
        
        with sqlite3.connect(db.db_file) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT seller_id, item_name, price FROM market_listings WHERE id = ?", (listing_id,))
            listing = cursor.fetchone()
            
            if not listing:
                await message.answer(f"❌ Объявление с ID {listing_id} не найдено")
                return
            
            seller_id, item_name, price = listing
            
            if seller_id == message.from_user.id:
                await message.answer("❌ Нельзя купить свой предмет!")
                return
            
            _, _, buyer_extra = db.get_user_data(message.from_user.id)
            
            if buyer_extra < price:
                await message.answer(f"❌ Недостаточно попыток! Нужно: {price}, у вас: {buyer_extra}")
                return
            
            seller_items = db.get_items(seller_id)
            seller_items_dict = {name: count for name, count in seller_items}
            
            if item_name not in seller_items_dict:
                cursor.execute("DELETE FROM market_listings WHERE id = ?", (listing_id,))
                conn.commit()
                await message.answer("❌ Этот предмет уже продан!")
                return
            
            db.add_extra_cases(message.from_user.id, -price)
            db.add_extra_cases(seller_id, price)
            db.remove_item(seller_id, item_name)
            db.add_item(message.from_user.id, item_name)
            cursor.execute("DELETE FROM market_listings WHERE id = ?", (listing_id,))
            conn.commit()
            
            await message.answer(f"✅ Вы купили {item_name} за {price} попыток!")
            
            try:
                await bot.send_message(seller_id, f"💰 Ваш предмет {item_name} продан за {price} попыток!")
            except:
                pass
    except ValueError:
        await message.answer("❌ ID должен быть числом!")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")

# --- ОТМЕНИТЬ ПРОДАЖУ ---
@dp.message(Command("cancel_sale"))
async def cancel_sale(message: types.Message):
    try:
        parts = message.text.split()
        if len(parts) < 2:
            await message.answer("❌ Использование: /cancel_sale <id_объявления>")
            return
        
        listing_id = int(parts[1])
        
        with sqlite3.connect(db.db_file) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT seller_id, item_name FROM market_listings WHERE id = ?", (listing_id,))
            listing = cursor.fetchone()
            
            if not listing:
                await message.answer(f"❌ Объявление не найдено")
                return
            
            seller_id, item_name = listing
            
            if seller_id != message.from_user.id:
                await message.answer("❌ Это не ваше объявление!")
                return
            
            db.add_item(seller_id, item_name)
            cursor.execute("DELETE FROM market_listings WHERE id = ?", (listing_id,))
            conn.commit()
        
        await message.answer(f"✅ Объявление #{listing_id} отменено, предмет {item_name} возвращен")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")

# --- МОИ ОБЪЯВЛЕНИЯ ---
@dp.message(Command("my_listings"))
async def my_listings(message: types.Message):
    with sqlite3.connect(db.db_file) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, item_name, price FROM market_listings WHERE seller_id = ?", (message.from_user.id,))
        listings = cursor.fetchall()
    
    if not listings:
        await message.answer("📭 У вас нет активных объявлений")
        return
    
    text = "📦 Ваши объявления:\n\n"
    for listing_id, item_name, price in listings:
        text += f"🆔 {listing_id} | {item_name} | {price} 💰\n"
    text += "\n❌ Снять: /cancel_sale <id>"
    await message.answer(text)

# --- ОТКРЫТИЕ КЕЙСА ---
@dp.callback_query(F.data == "open_random")
async def open_case(call: types.CallbackQuery):
    user_id = call.from_user.id
    count, _, extra = db.get_user_data(user_id)

    if count >= 10 and extra <= 0:
        await call.answer(
            "❌ Лимит бесплатных открытий на сегодня исчерпан! Купите попытки.",
            show_alert=True
        )
        return

    # --- ВЫБОР КЕЙСА ---
    case_keys = list(CASES_CONFIG.keys())
    weights = [CASES_CONFIG[k].get("chance", 1) for k in case_keys]
    selected_case_key = random.choices(case_keys, weights=weights)[0]
    case = CASES_CONFIG[selected_case_key]

    case_file_path = os.path.join(IMAGES_DIR, case.get("case_file", ""))
    opening_msg = None

    # --- СООБЩЕНИЕ "ОТКРЫВАЮ..." ---
    if os.path.exists(case_file_path):
        try:
            photo = FSInputFile(case_file_path)
            opening_msg = await call.message.answer_photo(
                photo=photo,
                caption=f"📦 Открываю {case['name']}..."
            )
        except Exception as e:
            print(e)
            opening_msg = await call.message.answer(
                f"📦 Открываю {case['name']}..."
            )
    else:
        opening_msg = await call.message.answer(
            f"📦 Открываю {case['name']}..."
        )

    await asyncio.sleep(1.5)

    # --- ВЫБОР ПРЕДМЕТА ---
    items = case["items"]
    selected_item = random.choices(
        items,
        weights=[item.get("weight", 1) for item in items]
    )[0]

    # --- ОБНОВЛЕНИЕ ---
    is_dup = db.add_item(user_id, selected_item["name"])
    db.use_case(user_id)
    new_count, _, new_extra = db.get_user_data(user_id)

    item_file_path = os.path.join(IMAGES_DIR, selected_item.get("file", ""))

    # --- ТЕКСТ ---
    text = f"📦 Кейс: {case['name']}\n"
    text += f"✨ Вам выпало: {selected_item['name']}"

    if is_dup:
        text += "\n♻️ Повторка!"

    if selected_item['name'] in ITEM_PRICES:
        text += f"\n💰 Можно продать за {ITEM_PRICES[selected_item['name']]} попыток"

    text += f"\n\n📊 Бесплатных осталось: {max(0, 10 - new_count)}"
    text += f"\n💰 Платных попыток: {new_extra}"

    # --- КНОПКА ---
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔁 Открыть ещё", callback_data="open_random")]
    ])

    # --- ВЫВОД ---
    if os.path.exists(item_file_path):
        try:
            photo = FSInputFile(item_file_path)

            if opening_msg:
                try:
                    await opening_msg.delete()
                except:
                    pass

            await call.message.answer_photo(
                photo=photo,
                caption=text,
                reply_markup=keyboard
            )

        except Exception as e:
            print(e)
            await call.message.answer(text, reply_markup=keyboard)
    else:
        if opening_msg:
            try:
                await opening_msg.edit_caption(
                    caption=text,
                    reply_markup=keyboard
                )
            except:
                try:
                    await opening_msg.edit_text(
                        text,
                        reply_markup=keyboard
                    )
                except:
                    await call.message.answer(text, reply_markup=keyboard)

    await call.answer()

# --- ОПЛАТА ЗВЕЗДАМИ ---
@dp.callback_query(F.data == "buy_cases")
async def buy_cases(call: types.CallbackQuery):
    try:
        await call.message.answer_invoice(
            title="🎁 Пакет 10 открытий",
            description="Дает 10 дополнительных попыток открыть кейсы!",
            payload="buy_cases_10",
            currency="XTR",
            prices=[LabeledPrice(label="10 открытий кейсов", amount=20)],
            provider_token=""
        )
    except Exception as e:
        await call.answer(f"Ошибка: {str(e)}", show_alert=True)

@dp.pre_checkout_query()
async def on_pre_checkout(pre_checkout_query: PreCheckoutQuery):
    await pre_checkout_query.answer(ok=True)

@dp.message(F.successful_payment)
async def on_payment(message: types.Message):
    db.add_extra_cases(message.from_user.id, 10)
    _, _, extra = db.get_user_data(message.from_user.id)
    await message.answer(f"✅ Оплата прошла успешно!\n✨ Добавлено +10 попыток\n💰 Всего попыток: {extra}")

# --- СТАТИСТИКА ---
@dp.message(Command("stats"))
async def show_stats(message: types.Message):
    count, _, extra = db.get_user_data(message.from_user.id)
    items = db.get_items(message.from_user.id)
    total_items = sum(item[1] for item in items)
    total_value = sum(ITEM_PRICES.get(name, 0) * cnt for name, cnt in items)
    
    await message.answer(
        f"📊 Ваша статистика:\n\n"
        f"🎲 Бесплатных сегодня: {count}/10\n"
        f"💰 Платных попыток: {extra}\n"
        f"📦 Всего предметов: {total_items}\n"
        f"🃏 Уникальных: {len(items)}\n"
        f"💎 Ценность: {total_value} попыток"
    )

# --- МАГАЗИН ---
@dp.message(Command("shop"))
async def shop(message: types.Message):
    _, _, extra = db.get_user_data(message.from_user.id)
    text = "🏪 МАГАЗИН\n\n"
    text += f"💰 У вас попыток: {extra}\n\n"
    text += "Продажа боту:\n"
    for item, price in ITEM_PRICES.items():
        text += f"• {item} -> {price} попыток\n"
    text += "\n💡 /sell_to_shop <название>"
    await message.answer(text)

# --- ПОМОЩЬ ---
@dp.message(Command("help"))
async def show_help(message: types.Message):
    await message.answer(
        "📚 Команды:\n\n"
        "Основные:\n"
        "/start - Главное меню\n"
        "/items - Инвентарь\n"
        "/stats - Статистика\n"
        "/shop - Магазин\n\n"
        "Продажа:\n"
        "/sell_to_shop <название> - Продать боту\n"
        "/sell_item \"название\" цена - На рынок\n\n"
        "Рынок:\n"
        "/market - Все объявления\n"
        "/buy_item <id> - Купить\n"
        "/cancel_sale <id> - Снять\n"
        "/my_listings - Мои объявления\n\n"
        "💰 20⭐ = 10 попыток"
    )

# --- АДМИН-КОМАНДЫ ---
def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

@dp.message(Command("admin_help"))
async def admin_help(message: types.Message):
    if not is_admin(message.from_user.id):
        return
    await message.answer("🔧 Админ-команды:\n/give_item - выдать предмет\n/give_cases - выдать попытки\n/stats_all - общая статистика\n/myid - показать ID")

@dp.message(Command("myid"))
async def my_id(message: types.Message):
    await message.answer(f"🆔 Ваш ID: {message.from_user.id}")

@dp.message(Command("give_item"))
async def give_item(message: types.Message):
    if not is_admin(message.from_user.id):
        return
    try:
        parts = message.text.split(maxsplit=3)
        if len(parts) < 3:
            await message.answer("❌ /give_item <user_id> <предмет> [кол-во]")
            return
        target = parts[1]
        item_name = parts[2]
        count = int(parts[3]) if len(parts) > 3 else 1
        user_id = int(target) if not target.startswith("@") else (await bot.get_chat(target)).id
        for _ in range(count):
            db.add_item(user_id, item_name)
        await message.answer(f"✅ Выдано: {item_name} x{count}")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")

@dp.message(Command("give_cases"))
async def give_cases(message: types.Message):
    if not is_admin(message.from_user.id):
        return
    try:
        parts = message.text.split()
        if len(parts) < 3:
            await message.answer("❌ /give_cases <user_id> <количество>")
            return
        target = parts[1]
        amount = int(parts[2])
        user_id = int(target) if not target.startswith("@") else (await bot.get_chat(target)).id
        db.add_extra_cases(user_id, amount)
        await message.answer(f"✅ Выдано {amount} попыток")
    except Exception as e:
        await message.answer(f"❌ Ошибка: {str(e)}")

@dp.message(Command("stats_all"))
async def stats_all(message: types.Message):
    if not is_admin(message.from_user.id):
        return
    with sqlite3.connect(db.db_file) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM users")
        total_users = cursor.fetchone()[0]
        cursor.execute("SELECT SUM(count) FROM items")
        total_items = cursor.fetchone()[0] or 0
        cursor.execute("SELECT SUM(extra_count) FROM users")
        total_cases = cursor.fetchone()[0] or 0
    await message.answer(f"📊 Пользователей: {total_users}\n📦 Предметов: {total_items}\n💰 Попыток: {total_cases}")

@dp.message(Command("clear_market"))
async def clear_market(message: types.Message):
    if not is_admin(message.from_user.id):
        return
    with sqlite3.connect(db.db_file) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT seller_id, item_name FROM market_listings")
        listings = cursor.fetchall()
        for seller_id, item_name in listings:
            db.add_item(seller_id, item_name)
        cursor.execute("DELETE FROM market_listings")
        conn.commit()
    await message.answer(f"✅ Рынок очищен, предметы возвращены владельцам")
# --- РАССЫЛКА (BROADCAST) ДЛЯ АДМИНА ---
@dp.message(Command("broadcast"))
async def broadcast_command(message: types.Message):
    """Отправить сообщение всем пользователям (только для админа)"""
    # Проверка на админа
    if not is_admin(message.from_user.id):
        await message.answer("❌ У вас нет прав администратора!")
        return
    
    # Получаем текст после команды
    text_to_send = message.text.replace("/broadcast", "", 1).strip()
    
    if not text_to_send:
        await message.answer(
            "📢 **Как сделать рассылку:**\n\n"
            "`/broadcast текст сообщения`\n\n"
            "Пример:\n"
            "`/broadcast Привет всем! У нас новый кейс!`",
            parse_mode="Markdown"
        )
        return
    
    # Кнопки подтверждения
    confirm_keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ ДА, отправить", callback_data=f"confirm_broadcast"),
            InlineKeyboardButton(text="❌ НЕТ, отмена", callback_data="cancel_broadcast")
        ]
    ])
    
    await message.answer(
        f"⚠️ **ПОДТВЕРЖДЕНИЕ РАССЫЛКИ**\n\n"
        f"📝 Текст сообщения:\n"
        f"`{text_to_send}`\n\n"
        f"👥 Сообщение получат ВСЕ пользователи бота!\n\n"
        f"Подтвердите отправку:",
        reply_markup=confirm_keyboard,
        parse_mode="Markdown"
    )
    
    # Сохраняем текст для подтверждения
    dp["broadcast_text"] = text_to_send

# --- ПОДТВЕРЖДЕНИЕ РАССЫЛКИ ---
@dp.callback_query(F.data == "confirm_broadcast")
async def confirm_broadcast(call: types.CallbackQuery):
    # Проверка на админа
    if not is_admin(call.from_user.id):
        await call.answer("❌ Нет прав!", show_alert=True)
        return
    
    text_to_send = dp.get("broadcast_text", "")
    
    if not text_to_send:
        await call.message.edit_text("❌ Ошибка: текст не найден")
        return
    
    await call.message.edit_text("📢 **Начинаю рассылку...**\n\n⏳ Пожалуйста, подождите...")
    
    # Получаем всех пользователей из БД
    with sqlite3.connect(db.db_file) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT user_id FROM users")
        users = cursor.fetchall()
    
    if not users:
        await call.message.edit_text("❌ Нет пользователей для рассылки!")
        return
    
    success = 0
    fail = 0
    
    # Отправляем сообщение каждому пользователю
    for user in users:
        user_id = user[0]
        try:
            await bot.send_message(user_id, f"📢 **НОВОСТЬ!**\n\n{text_to_send}", parse_mode="Markdown")
            success += 1
            await asyncio.sleep(0.05)  # Задержка, чтобы не спамить
        except Exception as e:
            fail += 1
    
    # Итоговый отчет
    await call.message.edit_text(
        f"✅ **РАССЫЛКА ЗАВЕРШЕНА!**\n\n"
        f"📨 Отправлено: {success}\n"
        f"❌ Не доставлено: {fail}\n"
        f"👥 Всего пользователей: {len(users)}"
    )

# --- ОТМЕНА РАССЫЛКИ ---
# БЫЛО:
# СТАЛО:
@dp.callback_query(F.data == "cancel_broadcast")
async def cancel_broadcast(call: types.CallbackQuery):
    if not is_admin(call.from_user.id):
        await call.answer("❌ Нет прав!", show_alert=True)
        return
# --- ЗАПУСК ---
async def main():
    print("🚀 Запуск бота...")
    if not os.path.exists(IMAGES_DIR):
        os.makedirs(IMAGES_DIR)
        print("📁 Создана папка images")
    await dp.start_polling(bot)
# --- ПОДДЕРЖКА (SUPPORT) ---
@dp.message(Command("support"))
async def support(message: types.Message):
    await message.answer(
        "📞 Служба поддержки\n\n"
        "По всем вопросам обращайтесь:\n"
        "👤 @PasswordSteal\n\n"
        "⏰ Время ответа: обычно в течение 24 часов\n\n"
        "💬 Пример сообщения:\n"
        "Здравствуйте, я бы хотел обратиться по вопросу (причина/ситуация)\n\n"
        "⚠️ Внимание: если сообщение не по шаблону — вас могут проигнорировать или заблокировать"
    )

if __name__ == "__main__":
    asyncio.run(main())
