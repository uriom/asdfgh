from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def main_menu():
    markup = ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="📋 Мои подписки"),
                KeyboardButton(text="🗑️ Удалить подписку")
            ],
            [
                KeyboardButton(text="➕ Добавить подписку")
            ]
        ],
        resize_keyboard=True,
        input_field_placeholder="Выберите действие..."
    )
    return markup

def yes_nokeyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Да", callback_data="yes_no:yes"),
            InlineKeyboardButton(text="❌ Нет", callback_data="yes_no:no")
        ]
    ])

def admin_menu():
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📊 Статистика", callback_data="admin:stats"),
            InlineKeyboardButton(text="👥 Пользователи", callback_data="admin:users")
        ],
        [
            InlineKeyboardButton(text="🔙 Назад в меню", callback_data="back:menu")
        ]
    ])
    return markup

def confirm_action(action: str):
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Да, подтверждаю", callback_data=f"confirm:{action}"),
            InlineKeyboardButton(text="❌ Отмена", callback_data="cancel")
        ]
    ])

def back_menu():
    markup = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="⬅️ Назад")]
        ],
        resize_keyboard=True
    )
    return markup

def build_subscriptions_keyboard(subscriptions, prefix):
    buttons = []
    for sub in subscriptions:
        if sub.get("source_url"):
            text = f"🔗 Ссылка (ID: {sub['id']})"
        else:
            text = f"📍 {sub['region']} - {sub['category']} (ID: {sub['id']})"
        buttons.append([InlineKeyboardButton(
            text=text,
            callback_data=f"{prefix}:{sub['id']}"
        )])
    buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back:menu")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)