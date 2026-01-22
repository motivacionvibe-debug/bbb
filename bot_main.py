"""
===== ИНСТРУКЦИЯ ДЛЯ СОЗДАНИЯ EXE ФАЙЛА =====

1. Установите библиотеки:
pip install aiogram pyinstaller

2. Заполните настройки ниже:
- BOT_TOKEN: токен от @BotFather
- ADMIN_IDS: ваш Telegram ID (узнайте у @userinfobot)

3. Создайте EXE файл:
pyinstaller --onefile --noconsole --name "TelegramBot" bot_main.py

4. EXE файл будет в папке 'dist'
"""

import sys
import os
import logging
import sqlite3
from datetime import datetime
from typing import List, Optional

# Настройка пути для PyInstaller
if getattr(sys, 'frozen', False):
    # Если запущено как exe
    application_path = sys._MEIPASS
else:
    # Если запущено как скрипт
    application_path = os.path.dirname(os.path.abspath(__file__))

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.join(application_path, 'bot.log')),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ===== ПРОВЕРКА И УСТАНОВКА БИБЛИОТЕК =====
try:
    from aiogram import Bot, Dispatcher, types, F
    from aiogram.filters import CommandStart, Command
    from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
    from aiogram.fsm.state import State, StatesGroup
    from aiogram.fsm.context import FSMContext
    from aiogram.fsm.storage.memory import MemoryStorage
    import asyncio
    AIOGRAM_AVAILABLE = True
except ImportError as e:
    print("=" * 60)
    print("БИБЛИОТЕКИ НЕ УСТАНОВЛЕНЫ!")
    print("=" * 60)
    print("Для установки необходимых библиотек выполните:")
    print("1. Откройте командную строку (CMD или Terminal)")
    print("2. Введите команду: pip install aiogram")
    print("3. Нажмите Enter и дождитесь установки")
    print("4. Запустите бота снова")
    print("=" * 60)
    
    # Запрос на установку
    if input("Установить библиотеки сейчас? (y/n): ").lower() == 'y':
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "aiogram"])
        print("Библиотеки установлены! Перезапустите программу.")
    exit(1)

# ===== КОНФИГУРАЦИЯ =====
# ЗАМЕНИТЕ ЭТИ ЗНАЧЕНИЯ НА СВОИ!
BOT_TOKEN = "8306921144:AAEcWQyNO-rGjF7C7MoCh58tHp3FrbTK1G0"  # Получите у @BotFather
ADMIN_IDS = [7294384957]  # Ваш Telegram ID (узнайте у @userinfobot)

# ===== МОДЕЛИ ДАННЫХ =====
class ButtonContent:
    """Содержимое кнопки"""
    def __init__(self, title: str, text: str, url: Optional[str] = None):
        self.title = title
        self.text = text
        self.url = url

class UserStats:
    """Статистика пользователя"""
    def __init__(self, user_id: int, username: str, first_name: str, last_name: str, start_date: str, last_activity: str, notified: int = 0):
        self.user_id = user_id
        self.username = username
        self.first_name = first_name
        self.last_name = last_name
        self.start_date = start_date
        self.last_activity = last_activity
        self.notified = notified

# ===== СОСТОЯНИЯ ДЛЯ FSM =====
class AdminStates(StatesGroup):
    waiting_for_title = State()
    waiting_for_text = State()
    waiting_for_url = State()

# ===== БАЗА ДАННЫХ =====
class Database:
    def __init__(self):
        # Используем абсолютный путь для базы данных
        if getattr(sys, 'frozen', False):
            db_path = os.path.join(os.path.dirname(sys.executable), "bot_database.db")
        else:
            db_path = "bot_database.db"
        
        self.db_path = db_path
        self.init_db()
        logger.info(f"База данных создана по пути: {db_path}")
    
    def init_db(self):
        """Инициализация базы данных"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Таблица пользователей с проверкой существующих столбцов
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                last_name TEXT,
                start_date TEXT,
                last_activity TEXT,
                notified INTEGER DEFAULT 0
            )
        ''')
        
        # Проверяем существование столбца notified и добавляем если его нет
        try:
            cursor.execute("SELECT notified FROM users LIMIT 1")
        except sqlite3.OperationalError:
            # Столбца нет, добавляем его
            cursor.execute('ALTER TABLE users ADD COLUMN notified INTEGER DEFAULT 0')
            logger.info("Добавлен столбец 'notified' в таблицу users")
        
        # Таблица содержания кнопок
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS button_contents (
                button_id TEXT PRIMARY KEY,
                title TEXT,
                text TEXT,
                url TEXT
            )
        ''')
        
        conn.commit()
        conn.close()
        
        # Инициализируем содержимое кнопок по умолчанию
        self.init_default_content()
    
    def init_default_content(self):
        """Инициализация контента кнопок по умолчанию"""
        default_content = {
            "ofm_ai": ButtonContent(
                title="OFM AI",
                text="🤖 OFM AI - это искусственный интеллект для анализа рынка.\n\nЗдесь будет подробная информация о функционале OFM AI.",
                url=None
            ),
            "ton_usdt": ButtonContent(
                title="TON/USDT",
                text="💰 Актуальный курс TON/USDT: \n\n📊 График и аналитика будут доступны в ближайшее время.",
                url=None
            ),
            "verification": ButtonContent(
                title="Верификация",
                text="✅ Пройдите верификацию для доступа ко всем функциям бота.\n\nДля верификации обратитесь к администратору.",
                url=None
            ),
            "support": ButtonContent(
                title="Поддержка",
                text="👨‍💻 Техническая поддержка:\n\n• Email: support@example.com\n• Telegram: @support",
                url="https://t.me/support"
            ),
            "profile": ButtonContent(
                title="Профиль",
                text="👤 Ваш профиль:\n\nID: {user_id}\nИмя: {first_name}\nДата регистрации: {start_date}",
                url=None
            )
        }
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        for button_id, content in default_content.items():
            # Проверяем, существует ли уже запись
            cursor.execute('SELECT 1 FROM button_contents WHERE button_id = ?', (button_id,))
            exists = cursor.fetchone()
            
            if not exists:
                cursor.execute('''
                    INSERT INTO button_contents (button_id, title, text, url) 
                    VALUES (?, ?, ?, ?)
                ''', (button_id, content.title, content.text, content.url))
        
        conn.commit()
        conn.close()
    
    def add_user(self, user_id: int, username: str, first_name: str, last_name: str) -> bool:
        """Добавление нового пользователя, возвращает True если пользователь новый"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        try:
            # Проверяем, существует ли пользователь
            cursor.execute('SELECT notified FROM users WHERE user_id = ?', (user_id,))
            result = cursor.fetchone()
        except sqlite3.OperationalError:
            # Если столбец notified все еще не существует
            cursor.execute('SELECT user_id FROM users WHERE user_id = ?', (user_id,))
            result = cursor.fetchone()
            if result:
                # Пользователь существует, но без столбца notified
                cursor.execute('''
                    UPDATE users SET last_activity = ? WHERE user_id = ?
                ''', (current_time, user_id))
                conn.commit()
                conn.close()
                return False  # Не новый пользователь
        
        is_new_user = False
        
        if not result:
            # Новый пользователь
            is_new_user = True
            cursor.execute('''
                INSERT INTO users (user_id, username, first_name, last_name, start_date, last_activity, notified) 
                VALUES (?, ?, ?, ?, ?, ?, 0)
            ''', (user_id, username, first_name, last_name, current_time, current_time))
        else:
            # Существующий пользователь - обновляем активность
            cursor.execute('''
                UPDATE users SET last_activity = ? WHERE user_id = ?
            ''', (current_time, user_id))
        
        conn.commit()
        conn.close()
        return is_new_user
    
    def mark_user_notified(self, user_id: int):
        """Отметить, что администратор был уведомлен о пользователе"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                UPDATE users SET notified = 1 WHERE user_id = ?
            ''', (user_id,))
            conn.commit()
        except sqlite3.OperationalError:
            # Если столбец notified не существует, пропускаем
            pass
        finally:
            conn.close()
    
    def get_new_users_count(self) -> int:
        """Получить количество новых пользователей, о которых не было уведомлений"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('SELECT COUNT(*) FROM users WHERE notified = 0')
            count = cursor.fetchone()[0]
        except sqlite3.OperationalError:
            # Если столбец notified не существует, считаем всех пользователей новыми
            cursor.execute('SELECT COUNT(*) FROM users')
            count = cursor.fetchone()[0]
        finally:
            conn.close()
        
        return count
    
    def get_new_users(self) -> List[UserStats]:
        """Получить новых пользователей, о которых не было уведомлений"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('SELECT user_id, username, first_name, last_name, start_date, last_activity, notified FROM users WHERE notified = 0')
            users = cursor.fetchall()
        except sqlite3.OperationalError:
            # Если столбец notified не существует, берем всех пользователей
            cursor.execute('SELECT user_id, username, first_name, last_name, start_date, last_activity FROM users')
            users = cursor.fetchall()
            # Добавляем поле notified = 0 для всех
            users = [(u[0], u[1], u[2], u[3], u[4], u[5], 0) for u in users]
        finally:
            conn.close()
        
        return [
            UserStats(
                user_id=user[0],
                username=user[1] or "Нет username",
                first_name=user[2] or "Нет имени",
                last_name=user[3] or "Нет фамилии",
                start_date=user[4],
                last_activity=user[5],
                notified=user[6] if len(user) > 6 else 0
            )
            for user in users
        ]
    
    def get_button_content(self, button_id: str) -> Optional[ButtonContent]:
        """Получение содержимого кнопки"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT title, text, url FROM button_contents WHERE button_id = ?', (button_id,))
        result = cursor.fetchone()
        conn.close()
        
        if result:
            return ButtonContent(title=result[0], text=result[1], url=result[2])
        return None
    
    def update_button_content(self, button_id: str, content: ButtonContent):
        """Обновление содержимого кнопки"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE button_contents 
            SET title = ?, text = ?, url = ? 
            WHERE button_id = ?
        ''', (content.title, content.text, content.url, button_id))
        
        conn.commit()
        conn.close()
    
    def get_all_users(self) -> List[UserStats]:
        """Получение статистики всех пользователей"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('SELECT user_id, username, first_name, last_name, start_date, last_activity, notified FROM users')
            users = cursor.fetchall()
        except sqlite3.OperationalError:
            # Если столбец notified не существует
            cursor.execute('SELECT user_id, username, first_name, last_name, start_date, last_activity FROM users')
            users = cursor.fetchall()
            # Добавляем поле notified = 0 для всех
            users = [(u[0], u[1], u[2], u[3], u[4], u[5], 0) for u in users]
        finally:
            conn.close()
        
        return [
            UserStats(
                user_id=user[0],
                username=user[1] or "Нет username",
                first_name=user[2] or "Нет имени",
                last_name=user[3] or "Нет фамилии",
                start_date=user[4],
                last_activity=user[5],
                notified=user[6] if len(user) > 6 else 0
            )
            for user in users
        ]
    
    def get_user_count(self) -> int:
        """Получение количества пользователей"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT COUNT(*) FROM users')
        count = cursor.fetchone()[0]
        conn.close()
        
        return count

# ===== ИНИЦИАЛИЗАЦИЯ =====
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())
db = Database()

# ===== УВЕДОМЛЕНИЯ ДЛЯ АДМИНИСТРАТОРА =====
async def notify_admins_about_new_user(user_id: int, username: str, first_name: str, last_name: str):
    """Отправить уведомление администраторам о новом пользователе"""
    try:
        # Формируем сообщение для администратора
        notification_text = f"🚨 *НОВЫЙ ПОЛЬЗОВАТЕЛЬ!*\n\n"
        notification_text += f"👤 *Информация:*\n"
        notification_text += f"🆔 ID: `{user_id}`\n"
        notification_text += f"📛 Имя: {first_name}\n"
        notification_text += f"📛 Фамилия: {last_name}\n"
        
        if username:
            notification_text += f"🔗 Username: @{username}\n"
        else:
            notification_text += f"🔗 Username: не указан\n"
        
        notification_text += f"📅 Дата: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}\n"
        notification_text += f"⏰ Время: {datetime.now().strftime('%H:%M:%S')}\n\n"
        
        notification_text += f"📊 Всего пользователей: {db.get_user_count()}\n"
        notification_text += f"🆕 Новых (без уведомлений): {db.get_new_users_count()}"
        
        # Отправляем уведомление всем администраторам
        for admin_id in ADMIN_IDS:
            try:
                await bot.send_message(
                    chat_id=admin_id,
                    text=notification_text,
                    parse_mode="Markdown"
                )
                logger.info(f"Уведомление отправлено администратору {admin_id} о новом пользователе {user_id}")
            except Exception as e:
                logger.error(f"Не удалось отправить уведомление администратору {admin_id}: {e}")
        
        # Отмечаем пользователя как уведомленного
        db.mark_user_notified(user_id)
        
    except Exception as e:
        logger.error(f"Ошибка при отправке уведомления: {e}")

async def notify_admins_about_existing_users():
    """Уведомить администраторов о существующих пользователях при запуске бота"""
    try:
        new_users_count = db.get_new_users_count()
        if new_users_count > 0:
            notification_text = f"📋 *ПРИ ЗАПУСКЕ БОТА*\n\n"
            notification_text += f"Обнаружено *{new_users_count}* новых пользователей\n"
            notification_text += f"Всего пользователей: {db.get_user_count()}\n\n"
            notification_text += f"Используйте команду /newusers для просмотра"
            
            for admin_id in ADMIN_IDS:
                try:
                    await bot.send_message(
                        chat_id=admin_id,
                        text=notification_text,
                        parse_mode="Markdown"
                    )
                except Exception as e:
                    logger.error(f"Не удалось отправить уведомление администратору {admin_id}: {e}")
                    
    except Exception as e:
        logger.error(f"Ошибка при уведомлении о существующих пользователях: {e}")

# ===== КЛАВИАТУРЫ (МЕНЮ ПОД ПОЛЕМ ВВОДА) =====
def get_main_menu() -> ReplyKeyboardMarkup:
    """Основное меню (под полем ввода)"""
    keyboard = [
        [KeyboardButton(text="OFM AI")],
        [KeyboardButton(text="TON/USDT")],
        [KeyboardButton(text="Верификация")],
        [KeyboardButton(text="Поддержка")],
        [KeyboardButton(text="Профиль")]
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True, input_field_placeholder="Выберите раздел:")

def get_admin_menu() -> ReplyKeyboardMarkup:
    """Меню админа"""
    keyboard = [
        [KeyboardButton(text="📝 Редактировать кнопки")],
        [KeyboardButton(text="📊 Статистика")],
        [KeyboardButton(text="👥 Новые пользователи")],
        [KeyboardButton(text="⬅️ Главное меню")]
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)

def get_edit_buttons_menu() -> ReplyKeyboardMarkup:
    """Меню редактирования кнопок"""
    keyboard = [
        [KeyboardButton(text="📝 OFM AI")],
        [KeyboardButton(text="📝 TON/USDT")],
        [KeyboardButton(text="📝 Верификация")],
        [KeyboardButton(text="📝 Поддержка")],
        [KeyboardButton(text="📝 Профиль")],
        [KeyboardButton(text="⬅️ Назад в админ-панель")]
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)

def get_stats_menu() -> ReplyKeyboardMarkup:
    """Меню статистики"""
    keyboard = [
        [KeyboardButton(text="📈 Все пользователи")],
        [KeyboardButton(text="📊 Количество")],
        [KeyboardButton(text="🆕 Новые")],
        [KeyboardButton(text="💾 Экспорт")],
        [KeyboardButton(text="⬅️ Назад в админ-панель")]
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)

def get_new_users_menu() -> ReplyKeyboardMarkup:
    """Меню новых пользователей"""
    keyboard = [
        [KeyboardButton(text="👁️ Посмотреть новых")],
        [KeyboardButton(text="✅ Отметить всех как просмотренных")],
        [KeyboardButton(text="⬅️ Назад в админ-панель")]
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)

def get_edit_options_menu(button_id: str) -> ReplyKeyboardMarkup:
    """Меню опций редактирования"""
    title_map = {
        "ofm_ai": "OFM AI",
        "ton_usdt": "TON/USDT",
        "verification": "Верификация",
        "support": "Поддержка",
        "profile": "Профиль"
    }
    button_name = title_map.get(button_id, button_id)
    
    keyboard = [
        [KeyboardButton(text=f"✏️ {button_name} - заголовок")],
        [KeyboardButton(text=f"📝 {button_name} - текст")],
        [KeyboardButton(text=f"🔗 {button_name} - ссылка")],
        [KeyboardButton(text="👁️ Посмотреть текущее")],
        [KeyboardButton(text="⬅️ Назад к выбору кнопки")]
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)

def get_cancel_menu() -> ReplyKeyboardMarkup:
    """Меню отмены"""
    keyboard = [
        [KeyboardButton(text="❌ Отмена редактирования")]
    ]
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True, one_time_keyboard=True)

# ===== ОБРАБОТЧИКИ КОМАНД =====
@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    """Обработчик команды /start"""
    user = message.from_user
    
    # Сохраняем пользователя в БД и проверяем, новый ли он
    is_new_user = db.add_user(
        user_id=user.id,
        username=user.username,
        first_name=user.first_name,
        last_name=user.last_name
    )
    
    # Если пользователь новый - отправляем уведомление администраторам
    if is_new_user:
        await notify_admins_about_new_user(
            user_id=user.id,
            username=user.username,
            first_name=user.first_name,
            last_name=user.last_name
        )
    
    # Проверяем, админ ли пользователь
    is_admin = user.id in ADMIN_IDS
    
    welcome_text = f"👋 Привет, {user.first_name}!\n\n"
    welcome_text += "Добро пожаловать в бота! Выберите нужный раздел:"
    
    if is_admin:
        welcome_text += "\n\n⚙️ У вас есть доступ к админ-панели (/admin)"
    
    await message.answer(welcome_text, reply_markup=get_main_menu())

@dp.message(Command("admin"))
async def cmd_admin(message: types.Message):
    """Обработчик команды /admin"""
    user = message.from_user
    
    if user.id not in ADMIN_IDS:
        await message.answer("⛔ У вас нет доступа к админ-панели.")
        return
    
    await message.answer("⚙️ Админ-панель\n\nВыберите действие:", reply_markup=get_admin_menu())

@dp.message(Command("newusers"))
async def cmd_newusers(message: types.Message):
    """Обработчик команды /newusers - показать новых пользователей"""
    user = message.from_user
    
    if user.id not in ADMIN_IDS:
        await message.answer("⛔ У вас нет доступа к этой команде.")
        return
    
    new_users_count = db.get_new_users_count()
    
    if new_users_count == 0:
        await message.answer("🟢 Новых пользователей нет.", reply_markup=get_admin_menu())
        return
    
    new_users = db.get_new_users()
    
    text = f"🆕 *Новые пользователи ({new_users_count}):*\n\n"
    
    for i, user_info in enumerate(new_users[:10], 1):  # Ограничиваем 10 пользователями
        text += f"{i}. ID: `{user_info.user_id}`\n"
        text += f"   👤 @{user_info.username}\n" if user_info.username else f"   👤 Без username\n"
        text += f"   📛 {user_info.first_name} {user_info.last_name}\n"
        text += f"   📅 {user_info.start_date}\n\n"
    
    if new_users_count > 10:
        text += f"\n... и еще {new_users_count - 10} пользователей"
    
    text += f"\nИспользуйте кнопку '👥 Новые пользователи' в админ-панели для управления"
    
    await message.answer(text, parse_mode="Markdown", reply_markup=get_admin_menu())

@dp.message(Command("stats"))
async def cmd_stats(message: types.Message):
    """Обработчик команды /stats - статистика"""
    user = message.from_user
    
    if user.id not in ADMIN_IDS:
        await message.answer("⛔ У вас нет доступа к этой команде.")
        return
    
    user_count = db.get_user_count()
    new_users_count = db.get_new_users_count()
    
    text = f"📊 *Статистика бота*\n\n"
    text += f"👥 Всего пользователей: *{user_count}*\n"
    text += f"🆕 Новых (без уведомлений): *{new_users_count}*\n"
    text += f"✅ Уведомленных: *{user_count - new_users_count}*"
    
    await message.answer(text, parse_mode="Markdown", reply_markup=get_admin_menu())

@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    """Обработчик команды /help"""
    help_text = """
🤖 **Помощь по боту:**

**Основные команды:**
/start - Запустить бота
/help - Показать это сообщение

**Основные разделы:**
• OFM AI - Информация об искусственном интеллекте
• TON/USDT - Курс криптовалюты
• Верификация - Проверка аккаунта
• Поддержка - Техническая помощь
• Профиль - Ваши данные

**Для администраторов:**
/admin - Открыть панель управления
/stats - Статистика бота
/newusers - Новые пользователи
"""
    await message.answer(help_text, reply_markup=get_main_menu())

# ===== ОБРАБОТЧИКИ ОСНОВНЫХ КНОПОК =====
@dp.message(F.text == "OFM AI")
async def handle_ofm_ai(message: types.Message):
    """Обработчик кнопки OFM AI"""
    await show_button_content(message, "ofm_ai")

@dp.message(F.text == "TON/USDT")
async def handle_ton_usdt(message: types.Message):
    """Обработчик кнопки TON/USDT"""
    await show_button_content(message, "ton_usdt")

@dp.message(F.text == "Верификация")
async def handle_verification(message: types.Message):
    """Обработчик кнопки Верификация"""
    await show_button_content(message, "verification")

@dp.message(F.text == "Поддержка")
async def handle_support(message: types.Message):
    """Обработчик кнопки Поддержка"""
    await show_button_content(message, "support")

@dp.message(F.text == "Профиль")
async def handle_profile(message: types.Message):
    """Обработчик кнопки Профиль"""
    await show_button_content(message, "profile")

async def show_button_content(message: types.Message, button_id: str):
    """Показать содержимое кнопки"""
    # Обновляем активность пользователя
    user = message.from_user
    db.add_user(user.id, user.username, user.first_name, user.last_name)
    
    # Получаем контент кнопки
    content = db.get_button_content(button_id)
    
    if not content:
        await message.answer("⚠️ Контент временно недоступен")
        return
    
    # Заменяем плейсхолдеры для кнопки "Профиль"
    if button_id == "profile":
        user_stats = db.get_all_users()
        current_user = next((u for u in user_stats if u.user_id == user.id), None)
        if current_user:
            text = content.text.format(
                user_id=current_user.user_id,
                first_name=current_user.first_name,
                start_date=current_user.start_date
            )
        else:
            text = content.text
    else:
        text = content.text
    
    # Добавляем ссылку, если есть
    if content.url:
        text += f"\n\n🔗 Ссылка: {content.url}"
    
    # Отправляем сообщение
    await message.answer(text, reply_markup=get_main_menu())

# ===== ОБРАБОТЧИКИ КНОПОК АДМИН-ПАНЕЛИ =====
@dp.message(F.text == "⬅️ Главное меню")
async def back_to_main_menu(message: types.Message):
    """Возврат в главное меню"""
    await message.answer("🏠 Главное меню", reply_markup=get_main_menu())

@dp.message(F.text == "📝 Редактировать кнопки")
async def admin_edit_buttons(message: types.Message):
    """Редактирование кнопок"""
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ У вас нет доступа.")
        return
    
    await message.answer("📝 Выберите кнопку для редактирования:", reply_markup=get_edit_buttons_menu())

@dp.message(F.text == "👥 Новые пользователи")
async def admin_new_users(message: types.Message):
    """Управление новыми пользователями"""
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ У вас нет доступа.")
        return
    
    new_users_count = db.get_new_users_count()
    
    text = f"👥 *Новые пользователи*\n\n"
    text += f"🆕 Количество новых пользователей: *{new_users_count}*\n\n"
    text += f"Выберите действие:"
    
    await message.answer(text, parse_mode="Markdown", reply_markup=get_new_users_menu())

@dp.message(F.text == "👁️ Посмотреть новых")
async def view_new_users(message: types.Message):
    """Просмотр новых пользователей"""
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ У вас нет доступа.")
        return
    
    new_users = db.get_new_users()
    
    if not new_users:
        await message.answer("🟢 Новых пользователей нет.", reply_markup=get_new_users_menu())
        return
    
    text = f"🆕 *Новые пользователи ({len(new_users)}):*\n\n"
    
    for i, user_info in enumerate(new_users[:15], 1):  # Ограничиваем 15 пользователями
        text += f"{i}. ID: `{user_info.user_id}`\n"
        text += f"   👤 @{user_info.username}\n" if user_info.username else f"   👤 Без username\n"
        text += f"   📛 {user_info.first_name} {user_info.last_name}\n"
        text += f"   📅 {user_info.start_date}\n"
        text += f"   ⏰ {user_info.last_activity}\n\n"
    
    if len(new_users) > 15:
        text += f"\n... и еще {len(new_users) - 15} пользователей"
    
    await message.answer(text, parse_mode="Markdown", reply_markup=get_new_users_menu())

@dp.message(F.text == "✅ Отметить всех как просмотренных")
async def mark_all_notified(message: types.Message):
    """Отметить всех новых пользователей как уведомленных"""
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ У вас нет доступа.")
        return
    
    new_users = db.get_new_users()
    
    if not new_users:
        await message.answer("🟢 Новых пользователей нет для отметки.", reply_markup=get_new_users_menu())
        return
    
    # Отмечаем всех пользователей как уведомленных
    marked_count = 0
    for user_info in new_users:
        db.mark_user_notified(user_info.user_id)
        marked_count += 1
    
    await message.answer(f"✅ {marked_count} новых пользователей отмечены как просмотренные.", 
                         reply_markup=get_new_users_menu())

@dp.message(F.text == "⬅️ Назад в админ-панель")
async def back_to_admin_panel(message: types.Message):
    """Возврат в админ-панель"""
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ У вас нет доступа.")
        return
    
    await message.answer("⚙️ Админ-панель", reply_markup=get_admin_menu())

@dp.message(F.text == "⬅️ Назад к выбору кнопки")
async def back_to_edit_buttons(message: types.Message, state: FSMContext):
    """Возврат к выбору кнопки для редактирования"""
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ У вас нет доступа.")
        return
    
    await state.clear()
    await message.answer("📝 Выберите кнопку для редактирования:", reply_markup=get_edit_buttons_menu())

# ===== ВЫБОР КНОПКИ ДЛЯ РЕДАКТИРОВАНИЯ =====
@dp.message(F.text == "📝 OFM AI")
async def select_ofm_ai_for_edit(message: types.Message, state: FSMContext):
    """Выбор кнопки OFM AI для редактирования"""
    await select_button_for_edit(message, state, "ofm_ai")

@dp.message(F.text == "📝 TON/USDT")
async def select_ton_usdt_for_edit(message: types.Message, state: FSMContext):
    """Выбор кнопки TON/USDT для редактирования"""
    await select_button_for_edit(message, state, "ton_usdt")

@dp.message(F.text == "📝 Верификация")
async def select_verification_for_edit(message: types.Message, state: FSMContext):
    """Выбор кнопки Верификация для редактирования"""
    await select_button_for_edit(message, state, "verification")

@dp.message(F.text == "📝 Поддержка")
async def select_support_for_edit(message: types.Message, state: FSMContext):
    """Выбор кнопки Поддержка для редактирования"""
    await select_button_for_edit(message, state, "support")

@dp.message(F.text == "📝 Профиль")
async def select_profile_for_edit(message: types.Message, state: FSMContext):
    """Выбор кнопки Профиль для редактирования"""
    await select_button_for_edit(message, state, "profile")

async def select_button_for_edit(message: types.Message, state: FSMContext, button_id: str):
    """Выбор кнопки для редактирования"""
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ У вас нет доступа.")
        return
    
    # Сохраняем выбранную кнопку в состоянии
    await state.update_data(button_id=button_id)
    
    # Получаем текущий контент
    content = db.get_button_content(button_id)
    
    if not content:
        await message.answer("⚠️ Контент не найден")
        return
    
    title_map = {
        "ofm_ai": "OFM AI",
        "ton_usdt": "TON/USDT",
        "verification": "Верификация",
        "support": "Поддержка",
        "profile": "Профиль"
    }
    
    button_title = title_map.get(button_id, button_id)
    
    text = f"✏️ Редактирование: {button_title}\n\n"
    text += f"📌 Заголовок: {content.title}\n"
    text += f"📝 Текст: {content.text[:50]}...\n" if len(content.text) > 50 else f"📝 Текст: {content.text}\n"
    text += f"🔗 Ссылка: {content.url if content.url else 'Не установлена'}"
    
    await message.answer(text, reply_markup=get_edit_options_menu(button_id))

# ===== ПРОСМОТР ТЕКУЩЕГО СОДЕРЖИМОГО =====
@dp.message(F.text == "👁️ Посмотреть текущее")
async def view_current_content(message: types.Message, state: FSMContext):
    """Просмотр текущего содержания кнопки"""
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ У вас нет доступа.")
        return
    
    # Получаем button_id из состояния
    data = await state.get_data()
    button_id = data.get('button_id')
    
    if not button_id:
        await message.answer("⚠️ Сначала выберите кнопку для редактирования")
        return
    
    content = db.get_button_content(button_id)
    
    if not content:
        await message.answer("⚠️ Контент не найден")
        return
    
    title_map = {
        "ofm_ai": "OFM AI",
        "ton_usdt": "TON/USDT",
        "verification": "Верификация",
        "support": "Поддержка",
        "profile": "Профиль"
    }
    
    button_title = title_map.get(button_id, button_id)
    
    text = f"👁️ Текущее содержание: {button_title}\n\n"
    text += f"📌 Заголовок: {content.title}\n\n"
    text += f"📝 Текст:\n{content.text}\n\n"
    text += f"🔗 Ссылка: {content.url if content.url else 'Не установлена'}"
    
    await message.answer(text, reply_markup=get_edit_options_menu(button_id))

# ===== ВЫБОР ОПЦИИ РЕДАКТИРОВАНИЯ =====
@dp.message(F.text.contains("заголовок"))
async def start_edit_title(message: types.Message, state: FSMContext):
    """Начало редактирования заголовка"""
    await start_edit_field(message, state, "title")

@dp.message(F.text.contains("текст"))
async def start_edit_text(message: types.Message, state: FSMContext):
    """Начало редактирования текста"""
    await start_edit_field(message, state, "text")

@dp.message(F.text.contains("ссылка"))
async def start_edit_url(message: types.Message, state: FSMContext):
    """Начало редактирования ссылки"""
    await start_edit_field(message, state, "url")

async def start_edit_field(message: types.Message, state: FSMContext, field: str):
    """Начало редактирования поля"""
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ У вас нет доступа.")
        return
    
    # Получаем button_id из состояния
    data = await state.get_data()
    button_id = data.get('button_id')
    
    if not button_id:
        await message.answer("⚠️ Сначала выберите кнопку для редактирования")
        return
    
    # Сохраняем в состоянии какую кнопку и какое поле редактируем
    await state.update_data(field=field)
    
    # Получаем текущий контент
    content = db.get_button_content(button_id)
    
    if not content:
        await message.answer("⚠️ Контент не найден")
        return
    
    # Устанавливаем состояние
    if field == "title":
        await state.set_state(AdminStates.waiting_for_title)
        current_value = content.title
        instruction = "Введите новый заголовок:"
    elif field == "text":
        await state.set_state(AdminStates.waiting_for_text)
        current_value = content.text[:100] + "..." if len(content.text) > 100 else content.text
        instruction = "Введите новый текст:"
    elif field == "url":
        await state.set_state(AdminStates.waiting_for_url)
        current_value = content.url if content.url else "Не установлена"
        instruction = "Введите новую ссылку (или 'удалить' для удаления ссылки):"
    
    text = f"✏️ Редактирование {field}:\n\n"
    text += f"Текущее значение: {current_value}\n\n"
    text += instruction
    
    await message.answer(text, reply_markup=get_cancel_menu())

# ===== СОХРАНЕНИЕ ИЗМЕНЕНИЙ =====
@dp.message(AdminStates.waiting_for_title)
@dp.message(AdminStates.waiting_for_text)
@dp.message(AdminStates.waiting_for_url)
async def save_edit(message: types.Message, state: FSMContext):
    """Сохранение изменений"""
    if message.text == "❌ Отмена редактирования":
        await state.clear()
        data = await state.get_data()
        button_id = data.get('button_id')
        if button_id:
            await message.answer("❌ Редактирование отменено", reply_markup=get_edit_options_menu(button_id))
        else:
            await message.answer("❌ Редактирование отменено", reply_markup=get_edit_buttons_menu())
        return
    
    data = await state.get_data()
    button_id = data.get('button_id')
    field = data.get('field')
    new_value = message.text.strip()
    
    if not button_id or not field:
        await message.answer("⚠️ Ошибка: данные не найдены")
        await state.clear()
        return
    
    # Обработка удаления ссылки
    if field == "url" and new_value.lower() in ["удалить", "нет", "none", "null", "убрать"]:
        new_value = None
    
    # Получаем текущий контент
    content = db.get_button_content(button_id)
    
    if not content:
        await message.answer("⚠️ Контент не найден")
        await state.clear()
        return
    
    # Обновляем нужное поле
    if field == "title":
        content.title = new_value
    elif field == "text":
        content.text = new_value
    elif field == "url":
        content.url = new_value
    
    # Сохраняем в БД
    db.update_button_content(button_id, content)
    
    # Сбрасываем состояние
    await state.clear()
    
    # Показываем успех
    title_map = {
        "ofm_ai": "OFM AI",
        "ton_usdt": "TON/USDT",
        "verification": "Верификация",
        "support": "Поддержка",
        "profile": "Профиль"
    }
    
    button_title = title_map.get(button_id, button_id)
    
    success_text = f"✅ {field} для кнопки '{button_title}' успешно обновлен!\n\n"
    success_text += f"Новое значение: {new_value if new_value else 'Не установлено'}"
    
    await message.answer(success_text, reply_markup=get_edit_options_menu(button_id))

# ===== СТАТИСТИКА =====
@dp.message(F.text == "📊 Статистика")
async def show_stats_menu(message: types.Message):
    """Показать меню статистики"""
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ У вас нет доступа.")
        return
    
    user_count = db.get_user_count()
    new_users_count = db.get_new_users_count()
    
    text = f"📊 *Статистика бота*\n\n"
    text += f"👥 Всего пользователей: *{user_count}*\n"
    text += f"🆕 Новых (без уведомлений): *{new_users_count}*\n"
    text += f"✅ Уведомленных: *{user_count - new_users_count}*\n\n"
    text += f"Выберите действие:"
    
    await message.answer(text, parse_mode="Markdown", reply_markup=get_stats_menu())

@dp.message(F.text == "📊 Количество")
async def stats_count(message: types.Message):
    """Показать количество пользователей"""
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ У вас нет доступа.")
        return
    
    user_count = db.get_user_count()
    new_users_count = db.get_new_users_count()
    
    text = f"👥 *Статистика пользователей*\n\n"
    text += f"📈 Всего зарегистрировано: *{user_count}* пользователей\n"
    text += f"🆕 Новых (без уведомлений): *{new_users_count}*\n"
    text += f"✅ Уведомленных: *{user_count - new_users_count}*"
    
    await message.answer(text, parse_mode="Markdown", reply_markup=get_stats_menu())

@dp.message(F.text == "🆕 Новые")
async def stats_new_users(message: types.Message):
    """Показать новых пользователей в статистике"""
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ У вас нет доступа.")
        return
    
    new_users = db.get_new_users()
    
    if not new_users:
        await message.answer("🟢 Новых пользователей нет.", reply_markup=get_stats_menu())
        return
    
    text = f"🆕 *Новые пользователи ({len(new_users)}):*\n\n"
    
    for i, user_info in enumerate(new_users[:10], 1):
        text += f"{i}. ID: `{user_info.user_id}`\n"
        text += f"   👤 @{user_info.username}\n" if user_info.username else f"   👤 Без username\n"
        text += f"   📛 {user_info.first_name} {user_info.last_name}\n"
        text += f"   📅 {user_info.start_date}\n\n"
    
    if len(new_users) > 10:
        text += f"\n... и еще {len(new_users) - 10} пользователей"
    
    await message.answer(text, parse_mode="Markdown", reply_markup=get_stats_menu())

@dp.message(F.text == "📈 Все пользователи")
async def stats_all(message: types.Message):
    """Показать всех пользователей"""
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ У вас нет доступа.")
        return
    
    users = db.get_all_users()
    
    if not users:
        await message.answer("📊 Пользователи не найдены", reply_markup=get_stats_menu())
        return
    
    text = "📊 *Все пользователи:*\n\n"
    
    for i, user in enumerate(users[:15], 1):  # Ограничиваем 15 пользователями
        text += f"{i}. ID: `{user.user_id}`\n"
        text += f"   👤 @{user.username}\n" if user.username else f"   👤 Без username\n"
        text += f"   📛 {user.first_name} {user.last_name}\n"
        text += f"   📅 {user.start_date}\n"
        text += f"   📢 Уведомлен: {'✅' if user.notified else '❌'}\n\n"
    
    if len(users) > 15:
        text += f"\n... и еще {len(users) - 15} пользователей"
    
    text += f"\nВсего: *{len(users)}* пользователей"
    
    await message.answer(text, parse_mode="Markdown", reply_markup=get_stats_menu())

@dp.message(F.text == "💾 Экспорт")
async def stats_export(message: types.Message):
    """Экспорт статистики"""
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ У вас нет доступа.")
        return
    
    users = db.get_all_users()
    new_users_count = db.get_new_users_count()
    
    if not users:
        await message.answer("📊 Нет данных для экспорта")
        return
    
    # Создаем текстовый файл
    export_text = "=== Экспорт статистики бота ===\n"
    export_text += f"Дата экспорта: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
    export_text += f"Всего пользователей: {len(users)}\n"
    export_text += f"Новых (без уведомлений): {new_users_count}\n"
    export_text += f"Уведомленных: {len(users) - new_users_count}\n\n"
    
    export_text += "=== ВСЕ ПОЛЬЗОВАТЕЛИ ===\n\n"
    
    for user in users:
        export_text += f"ID: {user.user_id}\n"
        export_text += f"Username: {user.username}\n"
        export_text += f"Имя: {user.first_name}\n"
        export_text += f"Фамилия: {user.last_name}\n"
        export_text += f"Регистрация: {user.start_date}\n"
        export_text += f"Активность: {user.last_activity}\n"
        export_text += f"Уведомлен: {'Да' if user.notified else 'Нет'}\n"
        export_text += "-" * 40 + "\n"
    
    # Отправляем файл
    await message.answer_document(
        types.BufferedInputFile(
            export_text.encode('utf-8'),
            filename=f"bot_stats_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        ),
        caption="📁 Экспорт статистики пользователей"
    )
    
    await message.answer("✅ Файл экспортирован", reply_markup=get_stats_menu())

# ===== ЗАПУСК БОТА =====
async def main():
    """Основная функция запуска бота"""
    print("=" * 60)
    print("🤖 ТЕЛЕГРАМ БОТ С УВЕДОМЛЕНИЯМИ")
    print("=" * 60)
    print(f"Версия: 3.1 (с исправлением ошибки базы данных)")
    print(f"Токен бота: {'✓ Установлен' if BOT_TOKEN != 'ВАШ_BOT_TOKEN_ЗДЕСЬ' else '✗ НЕ УСТАНОВЛЕН!'}")
    print(f"👑 Админы: {ADMIN_IDS}")
    print(f"📁 База данных: {db.db_path}")
    print("=" * 60)
    print("ФУНКЦИОНАЛ:")
    print("• Кнопки в меню под полем ввода")
    print("• Админ-панель для редактирования")
    print("• Уведомления администраторам о новых пользователях")
    print("• Статистика и экспорт данных")
    print("• Автоматическое обновление структуры базы данных")
    print("=" * 60)
    
    if BOT_TOKEN == "ВАШ_BOT_TOKEN_ЗДЕСЬ":
        print("\n⚠️ ВНИМАНИЕ: Вы не установили токен бота!")
        print("1. Получите токен у @BotFather")
        print("2. Откройте файл 'bot_main.py' в текстовом редакторе")
        print("3. Найдите строку: BOT_TOKEN = 'ВАШ_BOT_TOKEN_ЗДЕСЬ'")
        print("4. Замените 'ВАШ_BOT_TOKEN_ЗДЕСЬ' на ваш токен")
        print("5. Перезапустите бота")
        print("=" * 60)
    
    try:
        # Уведомляем администраторов о существующих новых пользователях при запуске
        await notify_admins_about_existing_users()
        
        # Удаляем вебхук (если был)
        await bot.delete_webhook(drop_pending_updates=True)
        
        print("Бот запущен и работает...")
        print("Нажмите Ctrl+C для остановки")
        print("=" * 60)
        
        # Запускаем поллинг
        await dp.start_polling(bot)
    except Exception as e:
        logger.error(f"Ошибка при запуске бота: {e}")
        print(f"❌ Ошибка: {e}")
        print("Проверьте правильность токена бота")
        input("Нажмите Enter для выхода...")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\n🛑 Бот остановлен пользователем")
    except Exception as e:
        print(f"\n\n❌ Непредвиденная ошибка: {e}")
        input("Нажмите Enter для выхода...")
