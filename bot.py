import asyncio
import logging

from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.enums import ParseMode

from database import Session, User, Ticket
from config import BOT_TOKEN, ADMIN_IDS
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

class RegistrationStates(StatesGroup):
    name = State()
    group = State()
    phone = State()
    confirm = State()

class TicketStates(StatesGroup):
    text = State()
    photo = State()

class AdminAnswerStates(StatesGroup):
    ticket_id = State()
    answer = State()

def get_main_menu():
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📄 Мой профиль")],
            [KeyboardButton(text="📝 Оставить заявку")],
            [KeyboardButton(text="📚 Мои заявки")],
            [KeyboardButton(text="ℹ Информация")]
        ],
        resize_keyboard=True
    )
    return keyboard

def get_admin_menu():
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="👥 Список пользователей")],
            [KeyboardButton(text="📝 Список заявок")],
            [KeyboardButton(text="✉ Ответить на заявку")],
            [KeyboardButton(text="📊 Статистика")],
            [KeyboardButton(text="◀ Главное меню")]
        ],
        resize_keyboard=True
    )
    return keyboard

def is_admin(user_id: int) -> bool:
    """Проверка, является ли пользователь админом"""
    return user_id in ADMIN_IDS

async def get_current_user(telegram_id: int):
    """Получить текущего пользователя"""
    session = Session()
    user = session.query(User).filter_by(telegram_id=telegram_id).first()
    session.close()
    return user

def get_cancel_keyboard():
    """Клавиатура отмены"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="❌ Отмена")]
        ],
        resize_keyboard=True
    )

@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    """Обработчик команды /start"""
    await state.clear()
    
    session = Session()
    user = session.query(User).filter_by(telegram_id=message.from_user.id).first()
    
    if not user:
        await message.answer(
            "👋 Добро пожаловать! Давайте зарегистрируемся.\n"
            "Введите ваше имя:",
            reply_markup=get_cancel_keyboard()
        )
        await state.set_state(RegistrationStates.name)
    else:
        if is_admin(message.from_user.id):
            await message.answer(f"👑 Привет, админ {user.name}!", reply_markup=get_admin_menu())
        else:
            await message.answer(f"Привет, {user.name}!", reply_markup=get_main_menu())
    
    session.close()

@dp.message(Command("admin"))
async def cmd_admin(message: types.Message, state: FSMContext):
    """Обработчик команды /admin"""
    await state.clear()
    
    if is_admin(message.from_user.id):
        await message.answer("👨‍💼 Админ-панель:", reply_markup=get_admin_menu())
    else:
        await message.answer("⛔ Доступ запрещен")

@dp.message(Command("cancel"))
async def cmd_cancel(message: types.Message, state: FSMContext):
    """Обработчик команды /cancel"""
    current_state = await state.get_state()
    if current_state is None:
        return
    
    await state.clear()
    
    user = await get_current_user(message.from_user.id)
    if user:
        if is_admin(message.from_user.id):
            await message.answer("❌ Действие отменено", reply_markup=get_admin_menu())
        else:
            await message.answer("❌ Действие отменено", reply_markup=get_main_menu())
    else:
        await message.answer("❌ Действие отменено")

@dp.message(lambda message: message.text == "❌ Отмена")
async def handle_cancel_button(message: types.Message, state: FSMContext):
    """Обработчик кнопки отмены"""
    current_state = await state.get_state()
    if current_state is None:
        return
    
    await state.clear()
    
    user = await get_current_user(message.from_user.id)
    if user:
        if is_admin(message.from_user.id):
            await message.answer("❌ Действие отменено", reply_markup=get_admin_menu())
        else:
            await message.answer("❌ Действие отменено", reply_markup=get_main_menu())
    else:
        await message.answer("❌ Действие отменено")

@dp.message(RegistrationStates.name)
async def process_name(message: types.Message, state: FSMContext):
    """Обработка имени при регистрации"""
    if len(message.text) < 2:
        await message.answer("Имя должно содержать минимум 2 символа")
        return
    
    await state.update_data(name=message.text)
    await message.answer("Введите вашу группу:")
    await state.set_state(RegistrationStates.group)

@dp.message(RegistrationStates.group)
async def process_group(message: types.Message, state: FSMContext):
    """Обработка группы при регистрации"""
    await state.update_data(group=message.text)
    await message.answer("Введите ваш телефон (необязательно, отправьте /skip):")
    await state.set_state(RegistrationStates.phone)

@dp.message(RegistrationStates.phone)
async def process_phone(message: types.Message, state: FSMContext):
    """Обработка телефона при регистрации"""
    if message.text == "/skip":
        phone = None
    else:
        phone = message.text
    
    data = await state.get_data()
    
    text = f"✅ Проверьте данные:\n\n"
    text += f"Имя: {data['name']}\n"
    text += f"Группа: {data['group']}\n"
    text += f"Телефон: {phone if phone else 'Не указан'}\n\n"
    text += "Всё верно?"
    
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Да", callback_data="confirm_yes")],
        [InlineKeyboardButton(text="❌ Нет", callback_data="confirm_no")]
    ])
    
    await state.update_data(phone=phone)
    await message.answer(text, reply_markup=keyboard)
    await state.set_state(RegistrationStates.confirm)

@dp.callback_query(RegistrationStates.confirm, lambda c: c.data in ["confirm_yes", "confirm_no"])
async def process_confirm(callback: types.CallbackQuery, state: FSMContext):
    """Подтверждение регистрации"""
    if callback.data == "confirm_no":
        await callback.message.answer("❌ Регистрация отменена. Начните заново: /start")
        await state.clear()
    else:
        data = await state.get_data()
        
        session = Session()
        user = User(
            telegram_id=callback.from_user.id,
            name=data['name'],
            group=data['group'],
            phone=data.get('phone')
        )
        session.add(user)
        session.commit()
        session.close()
        
        if is_admin(callback.from_user.id):
            await callback.message.answer(f"🎉 Регистрация завершена, {data['name']}!", reply_markup=get_admin_menu())
        else:
            await callback.message.answer(f"🎉 Регистрация завершена, {data['name']}!", reply_markup=get_main_menu())
        await state.clear()
    
    await callback.answer()

@dp.message(lambda message: message.text == "📄 Мой профиль")
async def show_profile(message: types.Message):
    """Показ профиля (только для обычных пользователей)"""
    if is_admin(message.from_user.id):
        await message.answer("❌ Администраторы не могут использовать эту функцию", reply_markup=get_admin_menu())
        return
    
    session = Session()
    user = session.query(User).filter_by(telegram_id=message.from_user.id).first()
    tickets_count = session.query(Ticket).filter_by(user_id=user.id).count() if user else 0
    
    if user:
        text = f"👤 Ваш профиль:\n\n"
        text += f"Имя: {user.name}\n"
        text += f"Группа: {user.group}\n"
        text += f"Телефон: {user.phone if user.phone else 'Не указан'}\n"
        text += f"Заявок: {tickets_count}\n"
        text += f"Дата регистрации: {user.created_at.strftime('%d.%m.%Y')}"
    else:
        text = "❌ Вы не зарегистрированы. Нажмите /start"
    
    await message.answer(text)
    session.close()

@dp.message(lambda message: message.text == "📝 Оставить заявку")
async def create_ticket_start(message: types.Message, state: FSMContext):
    """Начало создания заявки (только для обычных пользователей)"""
    if is_admin(message.from_user.id):
        await message.answer("❌ Администраторы не могут создавать заявки", reply_markup=get_admin_menu())
        return
    
    session = Session()
    user = session.query(User).filter_by(telegram_id=message.from_user.id).first()
    session.close()
    
    if not user:
        await message.answer("❌ Вы не зарегистрированы. Нажмите /start")
        return
    
    await message.answer("Опишите вашу проблему или вопрос (минимум 10 символов):", reply_markup=get_cancel_keyboard())
    await state.set_state(TicketStates.text)

@dp.message(TicketStates.text)
async def process_ticket_text(message: types.Message, state: FSMContext):
    """Обработка текста заявки"""
    if len(message.text) < 10:
        await message.answer("❌ Описание должно быть не менее 10 символов\nПопробуйте еще раз:")
        return
    
    await state.update_data(text=message.text)
    
    skip_keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📤 Пропустить фото")],
            [KeyboardButton(text="❌ Отмена")]
        ],
        resize_keyboard=True
    )
    
    await message.answer("Прикрепите фото (если нужно) или нажмите 'Пропустить фото':", reply_markup=skip_keyboard)
    await state.set_state(TicketStates.photo)

@dp.message(TicketStates.photo)
async def process_ticket_photo(message: types.Message, state: FSMContext):
    """Обработка фото заявки"""
    if message.text == "📤 Пропустить фото":
        photo = None
    elif message.photo:
        photo = message.photo[-1].file_id
    else:
        await message.answer("Пожалуйста, отправьте фото или нажмите 'Пропустить фото'")
        return
    
    data = await state.get_data()
    
    session = Session()
    user = session.query(User).filter_by(telegram_id=message.from_user.id).first()
    
    ticket = Ticket(
        user_id=user.id,
        text=data['text'],
        photo=photo,
        status="новая"
    )
    session.add(ticket)
    session.commit()
    ticket_id = ticket.id
    
    user_name = user.name
    user_group = user.group
    user_telegram_id = user.telegram_id
    
    session.close()
    
    admin_text = f"📝 Новая заявка #{ticket_id}\n"
    admin_text += f"От: {user_name} ({user_group})\n"
    admin_text += f"Текст: {data['text'][:200]}...\n"
    admin_text += f"ID пользователя: {user_telegram_id}"
    
    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(admin_id, admin_text)
            if photo:
                await bot.send_photo(admin_id, photo, caption=f"Фото к заявке #{ticket_id}")
        except Exception as e:
            logger.error(f"Ошибка отправки уведомления админу {admin_id}: {e}")
    
    await message.answer(
        f"✅ Заявка #{ticket_id} создана! Мы свяжемся с вами.",
        reply_markup=get_main_menu()
    )
    await state.clear()

@dp.message(lambda message: message.text == "📚 Мои заявки")
async def show_my_tickets(message: types.Message):
    """Показ заявок пользователя (только для обычных пользователей)"""
    if is_admin(message.from_user.id):
        await message.answer("❌ Администраторы не могут использовать эту функцию", reply_markup=get_admin_menu())
        return
    
    session = Session()
    user = session.query(User).filter_by(telegram_id=message.from_user.id).first()
    
    if not user:
        await message.answer("❌ Вы не зарегистрированы")
        session.close()
        return
    
    tickets = session.query(Ticket).filter_by(user_id=user.id).order_by(Ticket.created_at.desc()).limit(10).all()
    
    if not tickets:
        await message.answer("📭 У вас нет заявок")
        session.close()
        return
    
    text = "📋 Ваши заявки:\n\n"
    for ticket in tickets:
        text += f"#{ticket.id} - {ticket.status}\n"
        text += f"📅 {ticket.created_at.strftime('%d.%m.%Y %H:%M')}\n"
        text += f"📝 {ticket.text[:50]}...\n"
        if ticket.admin_answer:
            text += f"💬 Ответ: {ticket.admin_answer[:50]}...\n"
        text += "\n"
    
    await message.answer(text)
    session.close()

@dp.message(lambda message: message.text == "ℹ Информация")
async def show_info(message: types.Message):
    """Информация о боте (для всех)"""
    text = "ℹ Информация о боте:\n\n"
    text += "Это учебный Telegram-бот\n\n"
    text += "Функции:\n"
    text += "• Регистрация пользователей\n"
    text += "• Создание заявок с фото\n"
    text += "• Просмотр профиля и заявок\n"
    text += "• Админ-панель для управления\n\n"
    text += "Используйте кнопки для навигации"
    
    await message.answer(text)

@dp.message(lambda message: message.text == "◀ Главное меню")
async def back_to_main(message: types.Message):
    """Возврат в главное меню для админов"""
    if is_admin(message.from_user.id):
        await message.answer("👑 Админ-панель:", reply_markup=get_admin_menu())
    else:
        await message.answer("Главное меню:", reply_markup=get_main_menu())

@dp.message(lambda message: message.text == "👥 Список пользователей")
async def admin_users(message: types.Message):
    """Просмотр списка пользователей (только для админов)"""
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ запрещен")
        return
    
    session = Session()
    users = session.query(User).all()
    
    text = f"👥 Всего пользователей: {len(users)}\n\n"
    for user in users[:15]:
        ticket_count = session.query(Ticket).filter_by(user_id=user.id).count()
        text += f"👤 {user.name} - {user.group}\n"
        text += f"   📞 {user.phone if user.phone else 'Нет телефона'}\n"
        text += f"   📝 Заявок: {ticket_count}\n"
        text += f"   📅 {user.created_at.strftime('%d.%m.%Y')}\n"
        text += f"   🆔 ID: {user.telegram_id}\n\n"
    
    session.close()
    await message.answer(text[:4000])

@dp.message(lambda message: message.text == "📝 Список заявок")
async def admin_tickets(message: types.Message):
    """Просмотр списка заявок (только для админов)"""
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ запрещен")
        return
    
    session = Session()
    tickets = session.query(Ticket).order_by(Ticket.created_at.desc()).limit(15).all()
    
    text = "📋 Последние заявки:\n\n"
    for ticket in tickets:
        user = session.query(User).filter_by(id=ticket.user_id).first()
        status_icon = {
            "новая": "🆕",
            "в обработке": "🔄",
            "отвечено": "✅",
            "отклонено": "❌"
        }.get(ticket.status, "📝")
        
        text += f"{status_icon} #{ticket.id} - {ticket.status}\n"
        text += f"От: {user.name if user else 'Неизвестно'} ({user.group if user else '??'})\n"
        text += f"Текст: {ticket.text[:80]}...\n"
        text += f"Дата: {ticket.created_at.strftime('%d.%m.%Y %H:%M')}\n\n"
    
    session.close()
    await message.answer(text[:4000])

@dp.message(lambda message: message.text == "✉ Ответить на заявку")
async def admin_answer_start(message: types.Message, state: FSMContext):
    """Начало ответа на заявку (только для админов)"""
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ запрещен")
        return
    
    await message.answer("Введите номер заявки для ответа:", reply_markup=get_cancel_keyboard())
    await state.set_state(AdminAnswerStates.ticket_id)

@dp.message(AdminAnswerStates.ticket_id)
async def admin_answer_ticket_id(message: types.Message, state: FSMContext):
    """Обработка номера заявки для ответа"""
    if not message.text.isdigit():
        await message.answer("❌ Введите корректный номер заявки (только цифры):")
        return
    
    ticket_id = int(message.text)
    
    session = Session()
    ticket = session.query(Ticket).filter_by(id=ticket_id).first()
    
    if not ticket:
        await message.answer("❌ Заявка с таким номером не найдена")
        session.close()
        return
    
    user = session.query(User).filter_by(id=ticket.user_id).first()
    
    text = f"📋 Заявка #{ticket.id}\n"
    text += f"От: {user.name} ({user.group})\n"
    text += f"Статус: {ticket.status}\n"
    text += f"Дата: {ticket.created_at.strftime('%d.%m.%Y %H:%M')}\n"
    text += f"Текст: {ticket.text}\n"
    
    if ticket.photo:
        try:
            await message.answer_photo(ticket.photo, caption=text[:1024])
        except:
            await message.answer(text)
    else:
        await message.answer(text)
    
    session.close()
    
    await message.answer("Теперь введите ответ для пользователя:", reply_markup=get_cancel_keyboard())
    await state.update_data(ticket_id=ticket_id)
    await state.set_state(AdminAnswerStates.answer)

@dp.message(AdminAnswerStates.answer)
async def admin_answer_text(message: types.Message, state: FSMContext):
    """Обработка текста ответа на заявку"""
    data = await state.get_data()
    ticket_id = data['ticket_id']
    answer_text = message.text
    
    session = Session()
    ticket = session.query(Ticket).filter_by(id=ticket_id).first()
    
    if not ticket:
        await message.answer("❌ Заявка не найдена")
        session.close()
        await state.clear()
        return
    
    user = session.query(User).filter_by(id=ticket.user_id).first()
    
    ticket.status = "отвечено"
    ticket.admin_answer = answer_text
    session.commit()
    
    try:
        await bot.send_message(
            user.telegram_id,
            f"💬 Ответ на вашу заявку #{ticket_id}:\n\n"
            f"{answer_text}\n\n"
            f"Статус заявки обновлен: ✅ отвечено"
        )
    except Exception as e:
        logger.error(f"Ошибка отправки ответа пользователю: {e}")
        await message.answer(f"✅ Ответ сохранен, но не удалось отправить пользователю: {e}")
    else:
        await message.answer(f"✅ Ответ отправлен пользователю {user.name}")
    
    session.close()
    await state.clear()
    await message.answer("Админ-панель:", reply_markup=get_admin_menu())

@dp.message(lambda message: message.text == "📊 Статистика")
async def admin_stats(message: types.Message):
    """Статистика бота (только для админов)"""
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ запрещен")
        return
    
    session = Session()
    users_count = session.query(User).count()
    tickets_count = session.query(Ticket).count()
    tickets_new = session.query(Ticket).filter_by(status="новая").count()
    tickets_answered = session.query(Ticket).filter_by(status="отвечено").count()
    tickets_in_progress = session.query(Ticket).filter_by(status="в обработке").count()
    
    text = "📊 Статистика бота:\n\n"
    text += f"👥 Пользователей: {users_count}\n"
    text += f"📝 Всего заявок: {tickets_count}\n"
    text += f"🆕 Новых заявок: {tickets_new}\n"
    text += f"🔄 В обработке: {tickets_in_progress}\n"
    text += f"✅ Отвечено: {tickets_answered}\n"
    text += f"👑 Админов: {len(ADMIN_IDS)}"
    
    session.close()
    await message.answer(text)

@dp.message()
async def handle_other_messages(message: types.Message):
    """Обработчик для необработанных сообщений"""
    if is_admin(message.from_user.id):
        await message.answer("Используйте админ-меню для навигации", reply_markup=get_admin_menu())
    else:
        session = Session()
        user = session.query(User).filter_by(telegram_id=message.from_user.id).first()
        session.close()
        
        if not user:
            await message.answer("Вы не зарегистрированы. Нажмите /start чтобы начать")
        else:
            await message.answer("Используйте меню для навигации", reply_markup=get_main_menu())

async def main():
    logger.info(f"Бот запущен. Админы: {ADMIN_IDS}")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())