from aiogram import Router, F, Bot
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from services.subscription_service import SubscriptionService
from services.parser_service import ParserService
from utils.keyboard import admin_menu, confirm_action
from config import load_config
from datetime import datetime

router = Router()

class AdminStates(StatesGroup):
    ALLOW_USER_ID = State()
    REVOKE_USER_ID = State()
    SETLIMIT_USER_ID = State()
    SETLIMIT_VALUE = State()
    SUB_INFO_ID = State()
    DELETE_SUB_ID = State()
    DELETE_SUBS_USER_ID = State()
    SETMARKET_SUB_ID = State()
    SETMARKET_VALUE = State()
    SELECT_USER_ID = State()

def is_admin(message_or_query):
    config = load_config()
    chat_id = message_or_query.message.chat.id if hasattr(message_or_query, 'message') else message_or_query.chat.id
    return str(chat_id) in config.ADMIN_IDS

@router.message(Command("admin"))
async def admin_panel(message: Message):
    if not is_admin(message):
        return await message.answer("⛔ Нет доступа")

    await message.answer(
        "🔧 <b>Панель администратора</b>\n\n"
        "Выберите действие из меню ниже:",
        parse_mode="HTML",
        reply_markup=admin_menu()
    )

@router.callback_query(F.data.startswith("admin:"))
async def process_admin_callback(callback: CallbackQuery, subscription_service: SubscriptionService):
    if not is_admin(callback):
        return await callback.answer("⛔ Нет доступа", show_alert=True)

    action = callback.data.replace("admin:", "")

    if action == "stats":
        await show_stats(callback, subscription_service)
    elif action == "users":
        await show_users(callback, subscription_service)
    elif action == "db":
        await show_db_info(callback)
    elif action == "logs":
        await show_logs(callback)
    elif action == "restart":
        await callback.message.edit_text(
            "🔄 <b>Перезапуск бота</b>\n\n"
            "Эта функция требует ручного перезапуска сервера.",
            parse_mode="HTML"
        )
    elif action == "cleanup":
        await show_cleanup(callback, subscription_service)

async def show_stats(callback: CallbackQuery, subscription_service: SubscriptionService):
    try:
        users = await subscription_service.get_all_users_with_counts()
        subs = await subscription_service.get_all_subscriptions()

        total_users = len(users) if users else 0
        total_subs = len(subs) if subs else 0
        active_users = sum(1 for u in users if (u.get('allowed', False) if isinstance(u, dict) else (u[1] if len(u) > 1 else False)))
        blocked_users = total_users - active_users

        stats_text = (
            "📊 <b>Статистика бота</b>\n\n"
            f"👥 Всего пользователей: <b>{total_users}</b>\n"
            f"   ✅ Активных: {active_users}\n"
            f"   ⛔ Заблокированных: {blocked_users}\n\n"
            f"📋 Всего подписок: <b>{total_subs}</b>\n"
        )

        await callback.message.edit_text(
            stats_text,
            parse_mode="HTML",
            reply_markup=admin_menu()
        )
        await callback.answer()
    except Exception as e:
        await callback.message.edit_text(f"⚠️ Ошибка: {e}")
        await callback.answer()

async def show_users(callback: CallbackQuery, subscription_service: SubscriptionService):
    try:
        users = await subscription_service.get_all_users_with_counts()
        if not users:
            return await callback.message.edit_text(
                "📭 Нет пользователей",
                reply_markup=admin_menu()
            )

        lines = ["👥 <b>Выберите пользователя</b>\n"]
        for user in users[:15]:
            if isinstance(user, dict):
                uid = user.get('id', 'N/A')
                allowed = user.get('allowed', False)
                limit = user.get('subscription_limit', 3)
                current = user.get('current_subscriptions', 0)
            else:
                uid = user[0] if len(user) > 0 else 'N/A'
                allowed = user[1] if len(user) > 1 else False
                limit = user[2] if len(user) > 2 else 3
                current = user[3] if len(user) > 3 else 0

            status = "✅" if allowed else "⛔"
            lines.append(f"{status} <code>{uid}</code> | 📋{current}/{limit}")

        if len(users) > 15:
            lines.append(f"\n... и ещё {len(users) - 15} пользователей")

        text = "\n".join(lines)

        keyboard_buttons = []
        for user in users[:15]:
            if isinstance(user, dict):
                uid = str(user.get('id', ''))
                allowed = user.get('allowed', False)
            else:
                uid = str(user[0] if len(user) > 0 else '')
                allowed = user[1] if len(user) > 1 else False

            status_icon = "✅" if allowed else "⛔"
            keyboard_buttons.append([InlineKeyboardButton(
                text=f"{status_icon} {uid}",
                callback_data=f"user_detail:{uid}"
            )])

        keyboard_buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="admin:stats")])

        await callback.message.edit_text(
            text,
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
        )
        await callback.answer()
    except Exception as e:
        await callback.message.edit_text(f"⚠️ Ошибка: {e}")
        await callback.answer()

@router.callback_query(F.data.startswith("user_detail:"))
async def show_user_detail(callback: CallbackQuery, subscription_service: SubscriptionService):
    if not is_admin(callback):
        return await callback.answer("⛔ Нет доступа", show_alert=True)

    user_id = callback.data.replace("user_detail:", "")
    try:
        user_id_int = int(user_id)
        subs = await subscription_service.get_user_subscriptions(user_id_int)

        all_users = await subscription_service.get_all_users()
        user_data = None
        for u in all_users:
            if isinstance(u, dict):
                if u.get('id') == user_id_int:
                    user_data = u
                    break
            elif hasattr(u, '__iter__') and not isinstance(u, str):
                if len(u) > 0 and u[0] == user_id_int:
                    user_data = {'id': u[0], 'allowed': u[1] if len(u) > 1 else False, 'subscription_limit': u[2] if len(u) > 2 else 3}
                    break

        if not user_data:
            return await callback.message.edit_text(
                "❌ Пользователь не найден",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="🔙 Назад", callback_data="admin:users")]
                ])
            )

        allowed = user_data.get('allowed', False) if isinstance(user_data, dict) else (user_data[1] if len(user_data) > 1 else False)
        limit = user_data.get('subscription_limit', 3) if isinstance(user_data, dict) else (user_data[2] if len(user_data) > 2 else 3)

        lines = [f"👤 <b>Пользователь:</b> <code>{user_id}</code>\n"]
        lines.append(f"📋 Подписок: {len(subs)}/{limit}")
        lines.append(f"Статус: {'✅ Активен' if allowed else '⛔ Заблокирован'}")

        if subs:
            lines.append("\n📍 <b>Подписки:</b>")
            for sub in subs[:10]:
                sub_id = sub.get('id', 'N/A')
                source_url = sub.get('source_url', '')
                if source_url:
                    lines.append(f"  • ID:{sub_id} | 🔗 {source_url[:80]}")
                else:
                    region = sub.get('region', 'N/A')
                    category = sub.get('category', 'N/A')
                    keywords = sub.get('keywords', '')
                    lines.append(f"  • ID:{sub_id} | {region} | {category} | {keywords}")

        text = "\n".join(lines)

        keyboard_buttons = []
        keyboard_buttons.append([InlineKeyboardButton(
            text=f"📊 Лимит: {limit}",
            callback_data=f"user:limit:{user_id}"
        )])
        if allowed:
            keyboard_buttons.append([InlineKeyboardButton(
                text="⛔ Заблокировать",
                callback_data=f"user:block:{user_id}"
            )])
        else:
            keyboard_buttons.append([InlineKeyboardButton(
                text="✅ Разблокировать",
                callback_data=f"user:unblock:{user_id}"
            )])
        keyboard_buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="admin:users")])

        await callback.message.edit_text(
            text,
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
        )
        await callback.answer()
    except Exception as e:
        await callback.message.edit_text(f"⚠️ Ошибка: {e}")
        await callback.answer()

@router.callback_query(F.data.startswith("user:block:"))
async def block_user(callback: CallbackQuery, subscription_service: SubscriptionService):
    if not is_admin(callback):
        return await callback.answer("⛔ Нет доступа", show_alert=True)

    user_id = callback.data.replace("user:block:", "")
    try:
        user_id_int = int(user_id)

        await subscription_service.delete_subscriptions_by_user(user_id_int)
        await subscription_service.revoke_subscription(user_id_int)

        cfg = load_config()
        bot = Bot(token=cfg.BOT_TOKEN)
        await bot.send_message(
            user_id_int,
            "⛔ Подписка закончилась, напишите @kilupob для продления подписки"
        )
        await bot.session.close()

        await callback.answer("⛔ Пользователь заблокирован", show_alert=True)
        await callback.message.edit_text(
            f"✅ Пользователь <code>{user_id}</code> заблокирован, подписки удалены",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 К списку", callback_data="admin:users")]
            ])
        )
    except Exception as e:
        await callback.message.edit_text(f"⚠️ Ошибка: {e}")

@router.callback_query(F.data.startswith("user:unblock:"))
async def unblock_user(callback: CallbackQuery, subscription_service: SubscriptionService):
    if not is_admin(callback):
        return await callback.answer("⛔ Нет доступа", show_alert=True)

    user_id = callback.data.replace("user:unblock:", "")
    try:
        user_id_int = int(user_id)
        await subscription_service.allow_subscription(user_id_int)
        await callback.answer("✅ Пользователь разблокирован", show_alert=True)
        await callback.message.edit_text(
            f"✅ Пользователь <code>{user_id}</code> разблокирован",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🔙 К списку", callback_data="admin:users")]
            ])
        )
    except Exception as e:
        await callback.message.edit_text(f"⚠️ Ошибка: {e}")

@router.callback_query(F.data.startswith("user:limit:"))
async def change_user_limit(callback: CallbackQuery, state: FSMContext, subscription_service: SubscriptionService):
    if not is_admin(callback):
        return await callback.answer("⛔ Нет доступа", show_alert=True)

    user_id = callback.data.replace("user:limit:", "")
    await state.update_data(limit_user_id=user_id)
    await state.set_state(AdminStates.SETLIMIT_VALUE)

    await callback.message.edit_text(
        f"📊 Введите новый лимит подписок для пользователя <code>{user_id}</code>:",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🔙 Отмена", callback_data=f"user_detail:{user_id}")]
        ])
    )
    await callback.answer()

async def show_db_info(callback: CallbackQuery):
    from services.database import Database
    try:
        db = Database()
        await db.connect()

        stats = await db.get_stats() if hasattr(db, 'get_stats') else {}

        text = (
            "🗄️ <b>Информация о базе данных</b>\n\n"
            f"📦 Таблица users: получена\n"
            f"📦 Таблица subscriptions: получена\n"
            f"📦 Таблица sent_ads: получена\n"
        )

        await callback.message.edit_text(
            text,
            parse_mode="HTML",
            reply_markup=admin_menu()
        )
        await db.close()
        await callback.answer()
    except Exception as e:
        await callback.message.edit_text(f"⚠️ Ошибка: {e}")
        await callback.answer()

async def show_logs(callback: CallbackQuery):
    text = (
        "📋 <b>Последние логи</b>\n\n"
        "Последние 10 событий:\n\n"
        "✅ Бот запущен\n"
        "📊 Проверка подписок выполнена\n"
    )
    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=admin_menu()
    )
    await callback.answer()

async def show_cleanup(callback: CallbackQuery, subscription_service: SubscriptionService):
    await callback.message.edit_text(
        "⚠️ <b>Очистка данных</b>\n\n"
        "Выберите что хотите очистить:",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="🗑️ Удалить старые объявления", callback_data="cleanup:old_ads"),
                InlineKeyboardButton(text="📄 Очистить логи", callback_data="cleanup:logs")
            ],
            [
                InlineKeyboardButton(text="🔙 Назад", callback_data="admin:stats")
            ]
        ])
    )
    await callback.answer()

@router.callback_query(F.data == "cancel")
async def cancel_callback(callback: CallbackQuery):
    await callback.message.edit_text(
        "✅ Действие отменено",
        reply_markup=admin_menu()
    )
    await callback.answer("Отменено")

@router.message(Command("allow"))
async def allow_user(message: Message, state: FSMContext):
    if not is_admin(message):
        return await message.answer("⛔ Нет доступа")
    await message.answer("Введите ID пользователя для разрешения:")
    await state.set_state(AdminStates.ALLOW_USER_ID)

@router.message(AdminStates.ALLOW_USER_ID)
async def process_allow(message: Message, state: FSMContext, subscription_service: SubscriptionService):
    try:
        user_id = int(message.text)
        await subscription_service.allow_subscription(user_id)
        await message.answer(f"✅ Пользователю {user_id} разрешены подписки")
        await state.clear()
    except ValueError:
        await message.answer("❌ Неверный ID. Введите число.")

@router.message(Command("revoke"))
async def revoke_user(message: Message, state: FSMContext):
    if not is_admin(message):
        return await message.answer("⛔ Нет доступа")
    await message.answer("Введите ID пользователя для запрета:")
    await state.set_state(AdminStates.REVOKE_USER_ID)

@router.message(AdminStates.REVOKE_USER_ID)
async def process_revoke(message: Message, state: FSMContext, subscription_service: SubscriptionService):
    try:
        user_id = int(message.text)
        await subscription_service.revoke_subscription(user_id)
        await message.answer(f"⛔ Пользователю {user_id} запрещены подписки")
        await state.clear()
    except ValueError:
        await message.answer("❌ Неверный ID. Введите число.")

@router.message(Command("setlimit"))
async def set_limit(message: Message, state: FSMContext):
    if not is_admin(message):
        return await message.answer("⛔ Нет доступа")
    await message.answer("Введите ID пользователя:")
    await state.set_state(AdminStates.SETLIMIT_USER_ID)

@router.message(AdminStates.SETLIMIT_USER_ID)
async def ask_limit(message: Message, state: FSMContext):
    try:
        user_id = int(message.text)
        await state.update_data(user_id=user_id)
        await message.answer("Введите новый лимит подписок:")
        await state.set_state(AdminStates.SETLIMIT_VALUE)
    except ValueError:
        await message.answer("❌ Неверный ID. Введите число.")

@router.message(AdminStates.SETLIMIT_VALUE)
async def process_limit(message: Message, state: FSMContext, subscription_service: SubscriptionService):
    try:
        limit = int(message.text)
        data = await state.get_data()
        user_id = data.get('limit_user_id') or data.get('user_id')
        await subscription_service.set_subscription_limit(user_id, limit)
        await message.answer(
            f"✅ Для пользователя {user_id} установлен лимит {limit} подписок"
        )
        await state.clear()
    except ValueError:
        await message.answer("❌ Неверный лимит. Введите число.")

@router.message(Command("users"))
async def list_users(message: Message, subscription_service: SubscriptionService):
    if not is_admin(message):
        return await message.answer("⛔ Нет доступа")

    try:
        users = await subscription_service.get_all_users_with_counts()
        if not users:
            return await message.answer("📭 Нет пользователей")

        response = "📊 Список пользователей:\n\n"
        for user in users:
            if isinstance(user, dict):
                user_id = user.get('id', 'N/A')
                allowed = user.get('allowed', False)
                limit = user.get('subscription_limit', 3)
                current_subs = user.get('current_subscriptions', 0)
            else:
                user_id = user[0] if len(user) > 0 else 'N/A'
                allowed = user[1] if len(user) > 1 else False
                limit = user[2] if len(user) > 2 else 3
                current_subs = user[3] if len(user) > 3 else 0

            status = "✅ Активен" if allowed else "⛔ Заблокирован"
            response += (
                f"ID: {user_id}\n"
                f"Статус: {status}\n"
                f"Лимит: {limit}\n"
                f"Подписок: {current_subs}\n\n"
            )

        await message.answer(response)

    except Exception as e:
        await message.answer(f"⚠️ Ошибка при получении списка пользователей: {e}")

@router.message(Command("subs"))
async def list_subscriptions(message: Message, subscription_service: SubscriptionService):
    if not is_admin(message):
        return await message.answer("⛔ Нет доступа")
    parts = message.text.strip().split()
    user_id = None
    if len(parts) > 1:
        try:
            user_id = int(parts[1])
        except ValueError:
            return await message.answer("❌ Неверный ID пользователя.")
    if user_id:
        subs = await subscription_service.get_user_subscriptions(user_id)
        header = f"📄 Подписки пользователя {user_id}:"
    else:
        subs = await subscription_service.get_all_subscriptions()
        header = "📄 Все подписки:"
    if not subs:
        return await message.answer("📭 Подписок нет")
    lines = []
    for sub in subs:
        if sub.get("source_url"):
            lines.append(
                f"ID {sub['id']} | user {sub['chat_id']} | market {sub.get('market_price', 0)} | {sub['source_url']}"
            )
        else:
            lines.append(
                f"ID {sub['id']} | user {sub['chat_id']} | {sub['region']}/{sub['category']} | {sub.get('keywords','')} | {sub.get('pmin',0)}-{sub.get('pmax',0)} | market {sub.get('market_price', 0)}"
            )
    await send_chunks(message, header, lines)

@router.message(Command("sub"))
async def subscription_info_start(message: Message, state: FSMContext, subscription_service: SubscriptionService):
    if not is_admin(message):
        return await message.answer("⛔ Нет доступа")
    parts = message.text.strip().split()
    if len(parts) > 1:
        try:
            sub_id = int(parts[1])
        except ValueError:
            return await message.answer("❌ Неверный ID подписки.")
        await send_subscription_info(message, subscription_service, sub_id)
        return
    await message.answer("Введите ID подписки:")
    await state.set_state(AdminStates.SUB_INFO_ID)

@router.message(AdminStates.SUB_INFO_ID)
async def subscription_info(message: Message, state: FSMContext, subscription_service: SubscriptionService):
    try:
        sub_id = int(message.text)
        await send_subscription_info(message, subscription_service, sub_id)
        await state.clear()
    except ValueError:
        await message.answer("❌ Неверный ID подписки.")

@router.message(Command("delsub"))
async def delete_subscription_start(message: Message, state: FSMContext, subscription_service: SubscriptionService):
    if not is_admin(message):
        return await message.answer("⛔ Нет доступа")
    parts = message.text.strip().split()
    if len(parts) > 1:
        try:
            sub_id = int(parts[1])
        except ValueError:
            return await message.answer("❌ Неверный ID подписки.")
        await delete_subscription_by_id(message, subscription_service, sub_id)
        return
    await message.answer("Введите ID подписки для удаления:")
    await state.set_state(AdminStates.DELETE_SUB_ID)

@router.message(AdminStates.DELETE_SUB_ID)
async def delete_subscription(message: Message, state: FSMContext, subscription_service: SubscriptionService):
    try:
        sub_id = int(message.text)
        await delete_subscription_by_id(message, subscription_service, sub_id)
        await state.clear()
    except ValueError:
        await message.answer("❌ Неверный ID подписки.")

@router.message(Command("delsubs"))
async def delete_user_subscriptions_start(message: Message, state: FSMContext, subscription_service: SubscriptionService):
    if not is_admin(message):
        return await message.answer("⛔ Нет доступа")
    parts = message.text.strip().split()
    if len(parts) > 1:
        try:
            user_id = int(parts[1])
        except ValueError:
            return await message.answer("❌ Неверный ID пользователя.")
        await delete_subscriptions_by_user(message, subscription_service, user_id)
        return
    await message.answer("Введите ID пользователя для удаления всех подписок:")
    await state.set_state(AdminStates.DELETE_SUBS_USER_ID)

@router.message(AdminStates.DELETE_SUBS_USER_ID)
async def delete_user_subscriptions(message: Message, state: FSMContext, subscription_service: SubscriptionService):
    try:
        user_id = int(message.text)
        await delete_subscriptions_by_user(message, subscription_service, user_id)
        await state.clear()
    except ValueError:
        await message.answer("❌ Неверный ID пользователя.")

@router.message(Command("setmarket"))
async def set_market_price_start(message: Message, state: FSMContext, subscription_service: SubscriptionService):
    if not is_admin(message):
        return await message.answer("⛔ Нет доступа")
    parts = message.text.strip().split()
    if len(parts) > 2:
        try:
            sub_id = int(parts[1])
            market_price = int(parts[2])
        except ValueError:
            return await message.answer("❌ Неверные данные. Пример: /setmarket 12 500")
        await update_market_price(message, subscription_service, sub_id, market_price)
        return
    await message.answer("Введите ID подписки:")
    await state.set_state(AdminStates.SETMARKET_SUB_ID)

@router.message(AdminStates.SETMARKET_SUB_ID)
async def set_market_sub_id(message: Message, state: FSMContext):
    try:
        sub_id = int(message.text)
        await state.update_data(sub_id=sub_id)
        await message.answer("Введите рыночную цену (BYN):")
        await state.set_state(AdminStates.SETMARKET_VALUE)
    except ValueError:
        await message.answer("❌ Неверный ID подписки.")

@router.message(AdminStates.SETMARKET_VALUE)
async def set_market_value(message: Message, state: FSMContext, subscription_service: SubscriptionService):
    try:
        market_price = int(message.text)
        data = await state.get_data()
        await update_market_price(message, subscription_service, data['sub_id'], market_price)
        await state.clear()
    except ValueError:
        await message.answer("❌ Неверная цена.")

async def send_subscription_info(message: Message, subscription_service: SubscriptionService, sub_id: int):
    sub = await subscription_service.get_subscription_by_id(sub_id)
    if not sub:
        return await message.answer("❌ Подписка не найдена")
    if sub.get("source_url"):
        text = (
            f"ID: {sub['id']}\n"
            f"Пользователь: {sub['chat_id']}\n"
            f"Рыночная цена: {sub.get('market_price', 0)}\n"
            f"Ссылка: {sub['source_url']}"
        )
    else:
        text = (
            f"ID: {sub['id']}\n"
            f"Пользователь: {sub['chat_id']}\n"
            f"Регион: {sub['region']}\n"
            f"Категория: {sub['category']}\n"
            f"Ключевые слова: {sub.get('keywords','')}\n"
            f"Цена: {sub.get('pmin',0)}-{sub.get('pmax',0)}\n"
            f"Состояние: {sub.get('condition', 0)}\n"
            f"Фильтр: {sub.get('filter', '1')}\n"
            f"Рыночная цена: {sub.get('market_price', 0)}"
        )
    await message.answer(text)

async def delete_subscription_by_id(message: Message, subscription_service: SubscriptionService, sub_id: int):
    sub = await subscription_service.get_subscription_by_id(sub_id)
    if not sub:
        return await message.answer("❌ Подписка не найдена")
    await subscription_service.delete_subscription(sub_id)
    await message.answer(f"✅ Подписка {sub_id} удалена")

async def delete_subscriptions_by_user(message: Message, subscription_service: SubscriptionService, user_id: int):
    count = await subscription_service.delete_subscriptions_by_user(user_id)
    await message.answer(f"✅ Удалено подписок: {count}")

async def update_market_price(message: Message, subscription_service: SubscriptionService, sub_id: int, market_price: int):
    if market_price < 0:
        return await message.answer("❌ Цена должна быть 0 или больше")
    sub = await subscription_service.get_subscription_by_id(sub_id)
    if not sub:
        return await message.answer("❌ Подписка не найдена")
    await subscription_service.update_subscription_market_price(sub_id, market_price)
    await message.answer(f"✅ Рыночная цена для {sub_id} установлена: {market_price}")

async def send_chunks(message: Message, header: str, lines: list[str], limit: int = 3500):
    current = header + "\n\n"
    for line in lines:
        if len(current) + len(line) + 1 > limit:
            await message.answer(current.rstrip())
            current = ""
        current += line + "\n"
    if current.strip():
        await message.answer(current.rstrip())

@router.message(Command("test_parser"))
async def test_parser(message: Message, parser: ParserService):
    if not is_admin(message):
        return await message.answer("⛔ Нет доступа")

    result = await parser.test_parse(message.chat.id)
    await message.answer(result)