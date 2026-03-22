from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from utils.keyboard import main_menu, back_menu, build_subscriptions_keyboard, yes_nokeyboard
from services.subscription_service import SubscriptionService
from services.parser_service import ParserService

router = Router()

class SubscriptionStates(StatesGroup):
    ENTER_URL = State()
    ENTER_MARKET_PRICE = State()
    SELECT_PHOTOS = State()
    SELECT_PHONE = State()
    SELECT_DESCRIPTION = State()
    DELETE_SUBSCRIPTION = State()

KUFAR_URL = "https://www.kufar.by"

BLOCKED_MESSAGE = "⛔ Подписка закончилась, напишите @kilupob для продления подписки"

async def check_not_blocked(message: Message, subscription_service: SubscriptionService) -> bool:
    """Проверяет не заблокирован ли пользователь. Если да - отправляет сообщение и возвращает False"""
    if await subscription_service.is_user_blocked(message.from_user.id):
        await message.answer(BLOCKED_MESSAGE, reply_markup=None)
        return False
    return True

@router.message(Command("start"))
async def on_start(message: Message, subscription_service: SubscriptionService):
    if not await check_not_blocked(message, subscription_service):
        return
    await subscription_service.ensure_user(message.from_user.id)
    await message.answer(
        "👋 Привет! Я бот для отслеживания объявлений на Kufar.\n\n"
        "Выберите действие:",
        reply_markup=main_menu()
    )

@router.message(F.text == "⬅️ Назад")
async def back_to_menu(message: Message, state: FSMContext, subscription_service: SubscriptionService):
    if not await check_not_blocked(message, subscription_service):
        await state.clear()
        return
    await state.clear()
    await message.answer("Главное меню:", reply_markup=main_menu())

@router.message(F.text == "📋 Мои подписки")
async def my_subscriptions(message: Message, subscription_service: SubscriptionService):
    if not await check_not_blocked(message, subscription_service):
        return
    user_id = message.from_user.id
    subscriptions = await subscription_service.get_user_subscriptions(user_id)

    if not subscriptions:
        await message.answer("📭 У вас пока нет подписок.", reply_markup=main_menu())
        return

    response = "📋 <b>Ваши подписки:</b>\n\n"
    for sub in subscriptions:
        if sub.get("source_url"):
            response += (
                f"🔗 {sub['source_url']}\n"
                f"   ID: {sub['id']}\n"
                f"   📷 Фото: {'Да' if sub.get('send_photos', True) else 'Нет'}\n"
                f"   📞 Телефон: {'Да' if sub.get('send_phone', True) else 'Нет'}\n"
                f"   📝 Описание: {'Да' if sub.get('send_description', True) else 'Нет'}\n\n"
            )
        else:
            response += (
                f"📍 {sub['region']} - {sub['category']}\n"
                f"   ID: {sub['id']}\n\n"
            )
    await message.answer(response, parse_mode="HTML", reply_markup=main_menu())

@router.message(F.text == "➕ Добавить подписку")
async def add_subscription_start(message: Message, state: FSMContext, subscription_service: SubscriptionService):
    user_id = message.from_user.id

    if not await check_not_blocked(message, subscription_service):
        return

    if not await subscription_service.check_subscription_limit(user_id):
        current_limit = await subscription_service.get_user_limit(user_id)
        await message.answer(
            f"❌ Вы достигли лимита подписок ({current_limit}).\n"
            "Удалите одну из существующих подписок.",
            reply_markup=main_menu()
        )
        return

    await state.update_data(step="url_instruction")
    await message.answer(
        f"🔗 <b>Добавление подписки по ссылке</b>\n\n"
        f"1️⃣ Откройте <a href='{KUFAR_URL}'>Kufar</a> в браузере\n"
        "2️⃣ Выберите нужную категорию и фильтры\n"
        "3️⃣ Скопируйте ссылку и отправьте в бот\n\n"
        "⏳ Пришлите ссылку на поиск Kufar:",
        parse_mode="HTML",
        reply_markup=back_menu()
    )
    await state.set_state(SubscriptionStates.ENTER_URL)

@router.message(SubscriptionStates.ENTER_URL)
async def process_url(message: Message, state: FSMContext, subscription_service: SubscriptionService):
    if not await check_not_blocked(message, subscription_service):
        await state.clear()
        return

    url = message.text.strip()

    if not url.startswith("http"):
        await message.answer("❌ Нужна корректная ссылка, начинающаяся с http/https.")
        return

    if "kufar.by" not in url:
        await message.answer("❌ Ссылка должна быть с сайта Kufar (kufar.by).")
        return

    if not await subscription_service.check_subscription_limit(message.from_user.id):
        current_limit = await subscription_service.get_user_limit(message.from_user.id)
        await message.answer(
            f"❌ Вы достигли лимита подписок ({current_limit}).",
            reply_markup=main_menu()
        )
        await state.clear()
        return

    await state.update_data(source_url=url)
    await message.answer(
        "💰 <b>Рыночная цена</b>\n\n"
        "Введите рыночную цену в BYN для поиска объявлений ниже рынка.\n"
        "Если не нужно искать ниже рынка - введите 0:",
        parse_mode="HTML",
        reply_markup=back_menu()
    )
    await state.set_state(SubscriptionStates.ENTER_MARKET_PRICE)

@router.message(SubscriptionStates.ENTER_MARKET_PRICE)
async def process_market_price(message: Message, state: FSMContext, subscription_service: SubscriptionService):
    if not await check_not_blocked(message, subscription_service):
        await state.clear()
        return
    try:
        market_price = int(message.text)
        if market_price < 0:
            raise ValueError
        await state.update_data(market_price=market_price)
        await message.answer(
            "📷 <b>Присылать фото?</b>\n\n"
            "Отправка фото увеличивает задержку между публикацией объявления и получением уведомления.",
            parse_mode="HTML",
            reply_markup=yes_nokeyboard()
        )
        await state.set_state(SubscriptionStates.SELECT_PHOTOS)
    except ValueError:
        await message.answer("❌ Введите целое число 0 или больше:")

@router.callback_query(F.data.startswith("yes_no:"), SubscriptionStates.SELECT_PHOTOS)
async def process_photos(callback: CallbackQuery, state: FSMContext):
    answer = callback.data.split(":")[1]
    send_photos = (answer == "yes")
    await state.update_data(send_photos=send_photos)
    await callback.answer()

    await callback.message.edit_text(
        "📞 <b>Присылать номер телефона?</b>\n\n"
        "Это увеличивает задержку между публикацией объявления и получением уведомления.",
        parse_mode="HTML",
        reply_markup=yes_nokeyboard()
    )
    await state.set_state(SubscriptionStates.SELECT_PHONE)

@router.callback_query(F.data.startswith("yes_no:"), SubscriptionStates.SELECT_PHONE)
async def process_phone(callback: CallbackQuery, state: FSMContext):
    answer = callback.data.split(":")[1]
    send_phone = (answer == "yes")
    await state.update_data(send_phone=send_phone)
    await callback.answer()

    await callback.message.edit_text(
        "📝 <b>Присылать описание?</b>\n\n"
        "Это увеличивает задержку между публикацией объявления и получением уведомления.",
        parse_mode="HTML",
        reply_markup=yes_nokeyboard()
    )
    await state.set_state(SubscriptionStates.SELECT_DESCRIPTION)

@router.callback_query(F.data.startswith("yes_no:"), SubscriptionStates.SELECT_DESCRIPTION)
async def process_description(callback: CallbackQuery, state: FSMContext, parser: ParserService, subscription_service: SubscriptionService):
    answer = callback.data.split(":")[1]
    send_description = (answer == "yes")
    await callback.answer()

    data = await state.get_data()
    source_url = data.get("source_url")
    market_price = data.get("market_price", 0)
    user_id = callback.from_user.id

    subscription_data = {
        "user_id": user_id,
        "source_url": source_url,
        "market_price": market_price,
        "send_photos": data.get("send_photos", True),
        "send_phone": data.get("send_phone", True),
        "send_description": send_description
    }

    await subscription_service.add_subscription_by_url(
        user_id=user_id,
        source_url=source_url,
        market_price=market_price,
        send_photos=subscription_data["send_photos"],
        send_phone=subscription_data["send_phone"],
        send_description=send_description
    )

    items = await parser.fetch_kufar_items_by_url(source_url)
    if items:
        await parser.send_items(
            callback.message.chat.id,
            items[:5],
            market_price=market_price,
            send_photos=subscription_data["send_photos"],
            send_phone=subscription_data["send_phone"],
            send_description=subscription_data["send_description"]
        )
    else:
        await callback.message.answer(
            "⚠️ Объявления не найдены по этой ссылке.",
            reply_markup=main_menu()
        )

    await callback.message.answer(
        "✅ <b>Подписка добавлена!</b>\n\n"
        f"🔗 {source_url}\n"
        f"💰 Рыночная цена: {market_price} BYN\n"
        f"📷 Фото: {'Да' if subscription_data['send_photos'] else 'Нет'}\n"
        f"📞 Телефон: {'Да' if subscription_data['send_phone'] else 'Нет'}\n"
        f"📝 Описание: {'Да' if subscription_data['send_description'] else 'Нет'}",
        parse_mode="HTML",
        reply_markup=main_menu()
    )
    await state.clear()

@router.message(F.text == "🗑️ Удалить подписку")
async def delete_subscription_start(message: Message, state: FSMContext, subscription_service: SubscriptionService):
    if not await check_not_blocked(message, subscription_service):
        await state.clear()
        return
    user_id = message.from_user.id
    subscriptions = await subscription_service.get_user_subscriptions(user_id)

    if not subscriptions:
        await message.answer("📭 У вас нет подписок для удаления.", reply_markup=main_menu())
        return

    await message.answer(
        "🗑️ <b>Удаление подписки</b>\n\n"
        "Выберите подписку для удаления:",
        parse_mode="HTML",
        reply_markup=build_subscriptions_keyboard(subscriptions, "delete_sub")
    )
    await state.set_state(SubscriptionStates.DELETE_SUBSCRIPTION)

@router.callback_query(F.data.startswith("delete_sub:"), SubscriptionStates.DELETE_SUBSCRIPTION)
async def delete_subscription_confirm(callback: CallbackQuery, state: FSMContext, subscription_service: SubscriptionService):
    sub_id = int(callback.data.split(":")[1])
    await subscription_service.delete_subscription(sub_id)
    await callback.message.edit_text("✅ Подписка успешно удалена!")
    await callback.message.answer("Выберите действие:", reply_markup=main_menu())
    await state.clear()
    await callback.answer()

@router.callback_query(F.data == "back:menu")
async def back_to_menu_callback(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("Главное меню:", reply_markup=main_menu())
    await callback.answer()