import asyncio
import logging
import warnings
from logging.handlers import RotatingFileHandler

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import Command
from aiogram.types import Message

# Локальные импорты
from config import load_config
from db.database import init_db
from handlers import user_handlers, admin_handlers
from services.subscription_service import SubscriptionService
from services.parser_service import ParserService

warnings.filterwarnings(
    "ignore",
    message='Field "model_custom_emoji_id" has conflict with protected namespace "model_".',
    category=UserWarning
)

async def setup_logging():
    """Настройка расширенного логирования"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(),
            RotatingFileHandler(
                'bot.log',
                maxBytes=1024*1024,
                backupCount=3,
                encoding='utf-8'
            )
        ]
    )
    logging.getLogger('aiogram').setLevel(logging.WARNING)

async def on_startup(bot: Bot):
    """Действия при запуске бота"""
    config = load_config()
    for admin_id in config.ADMIN_IDS:
        try:
            await bot.send_message(admin_id, "🟢 Бот успешно запущен")
        except Exception as e:
            logging.error(f"Не удалось уведомить админа {admin_id}: {e}")

async def on_shutdown(bot: Bot):
    """Действия при остановке бота"""
    config = load_config()
    for admin_id in config.ADMIN_IDS:
        try:
            await bot.send_message(admin_id, "🔴 Бот остановлен")
        except Exception as e:
            logging.error(f"Не удалось уведомить админа {admin_id}: {e}")

async def main():
    """Основная функция запуска бота"""
    await setup_logging()
    logger = logging.getLogger(__name__)
    
    try:
        logger.info("Загрузка конфигурации...")
        config = load_config()
        
        logger.info("Инициализация бота...")
        bot = Bot(token=config.BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
        dp = Dispatcher()
        
        # Регистрация обработчиков
        dp.startup.register(on_startup)
        dp.shutdown.register(on_shutdown)
        
        logger.info("Инициализация базы данных...")
        db = await init_db()
        subscription_service = SubscriptionService(db)
        
        logger.info("Инициализация парсера...")
        parser = ParserService(db, config, bot)
        
        # Подключение роутеров
        logger.info("Регистрация обработчиков команд...")
        dp.include_router(user_handlers.router)
        dp.include_router(admin_handlers.router)
        
        # Тестовая команда
        @dp.message(Command("ping"))
        async def ping(message: Message):
            await message.answer("🏓 Pong! Бот работает корректно")
            logger.info(f"Пользователь {message.from_user.id} выполнил ping")
        
        # Запуск фоновых задач
        logger.info("Запуск фоновых задач...")
        asyncio.create_task(parser.start())
        
        logger.info("Запуск бота...")
        await dp.start_polling(
            bot,
            subscription_service=subscription_service,
            parser=parser,
            allowed_updates=dp.resolve_used_update_types()
        )
        
    except Exception as e:
        logger.critical(f"Критическая ошибка: {e}", exc_info=True)
    finally:
        logger.info("Завершение работы...")
        if 'parser' in locals():
            await parser.stop()
        if 'db' in locals():
            await db.close()
        if 'bot' in locals():
            await bot.session.close()
        logger.info("Бот остановлен")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("Принудительная остановка")
    except Exception as e:
        logging.critical(f"Ошибка в точке входа: {e}", exc_info=True)
