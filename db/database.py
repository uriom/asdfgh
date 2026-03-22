import aiosqlite

DB = "subscriptions.db"

async def init_db():
    db = await aiosqlite.connect(DB)
    
    # Включаем поддержку внешних ключей
    await db.execute("PRAGMA foreign_keys = ON")
    
    # Создаем таблицу users
    await db.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        allowed BOOLEAN DEFAULT FALSE,
        subscription_limit INTEGER DEFAULT 3
    )""")
    
    # Создаем таблицу subscriptions с явным указанием ограничений
    await db.execute("""
    CREATE TABLE IF NOT EXISTS subscriptions (
        id INTEGER PRIMARY KEY,
        chat_id INTEGER,
        region TEXT,
        category TEXT,
        keywords TEXT,
        pmin INTEGER,
        pmax INTEGER,
        market_price INTEGER DEFAULT 0,
        condition INTEGER,
        filter TEXT,
        source_url TEXT,
        last_seen TEXT,
        send_photos INTEGER DEFAULT 1,
        send_phone INTEGER DEFAULT 1,
        send_description INTEGER DEFAULT 1,
        FOREIGN KEY (chat_id) REFERENCES users(id) ON DELETE CASCADE
    )""")

    try:
        await db.execute("ALTER TABLE subscriptions ADD COLUMN send_photos INTEGER DEFAULT 1")
    except Exception:
        pass

    try:
        await db.execute("ALTER TABLE subscriptions ADD COLUMN send_phone INTEGER DEFAULT 1")
    except Exception:
        pass

    try:
        await db.execute("ALTER TABLE subscriptions ADD COLUMN send_description INTEGER DEFAULT 1")
    except Exception:
        pass
    
    # Создаем индекс для ускорения поиска
    await db.execute("""
    CREATE INDEX IF NOT EXISTS idx_subscriptions_chat_id 
    ON subscriptions(chat_id)
    """)

    await db.execute("""
    CREATE INDEX IF NOT EXISTS idx_subscriptions_region_category 
    ON subscriptions(region, category)""")

    # Создаем таблицу sent_ads с каскадным удалением
    await db.execute("""
    CREATE TABLE IF NOT EXISTS sent_ads (
        subscription_id INTEGER NOT NULL,
        ad_id TEXT NOT NULL,
        sent_time TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (subscription_id) REFERENCES subscriptions(id) ON DELETE CASCADE,
        PRIMARY KEY (subscription_id, ad_id)
    )""")

    await db.execute("""
    CREATE TABLE IF NOT EXISTS sent_ads_users (
        chat_id INTEGER NOT NULL,
        ad_id TEXT NOT NULL,
        sent_time TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (chat_id) REFERENCES users(id) ON DELETE CASCADE,
        PRIMARY KEY (chat_id, ad_id)
    )""")
    
    await db.commit()

    # Добавляем миграцию для существующих подписок
    try:
        # Проверяем наличие столбца filter
        cursor = await db.execute("PRAGMA table_info(subscriptions)")
        columns = [row[1] for row in await cursor.fetchall()]
        
        if 'filter' not in columns:
            print("Добавляем столбец filter в таблицу subscriptions")
            await db.execute("ALTER TABLE subscriptions ADD COLUMN filter TEXT DEFAULT '1'")
            await db.commit()
        if 'source_url' not in columns:
            print("Добавляем столбец source_url в таблицу subscriptions")
            await db.execute("ALTER TABLE subscriptions ADD COLUMN source_url TEXT")
            await db.commit()
        if 'market_price' not in columns:
            print("Добавляем столбец market_price в таблицу subscriptions")
            await db.execute("ALTER TABLE subscriptions ADD COLUMN market_price INTEGER DEFAULT 0")
            await db.commit()
        cursor = await db.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = {row[0] for row in await cursor.fetchall()}
        if 'sent_ads_users' not in tables:
            print("Добавляем таблицу sent_ads_users")
            await db.execute("""
            CREATE TABLE IF NOT EXISTS sent_ads_users (
                chat_id INTEGER NOT NULL,
                ad_id TEXT NOT NULL,
                sent_time TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (chat_id) REFERENCES users(id) ON DELETE CASCADE,
                PRIMARY KEY (chat_id, ad_id)
            )""")
            await db.commit()
    except Exception as e:
        print(f"Ошибка миграции: {e}")
        raise

    return db
