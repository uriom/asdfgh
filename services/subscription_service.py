class SubscriptionService:
    def __init__(self, db):
        self.db = db

    async def is_user_blocked(self, user_id: int) -> bool:
        """Проверяет заблокирован ли пользователь (allowed = FALSE или лимит = 0)"""
        cursor = await self.db.execute(
            "SELECT allowed, subscription_limit FROM users WHERE id = ?",
            (user_id,)
        )
        row = await cursor.fetchone()
        if not row:
            return False
        allowed = row[0] if len(row) > 0 else True
        limit = row[1] if len(row) > 1 else 3
        return allowed == 0 or limit == 0

    async def ensure_user(self, user_id: int, default_limit: int = 3):
        await self.db.execute(
            "INSERT OR IGNORE INTO users (id, allowed, subscription_limit) VALUES (?, TRUE, ?)",
            (user_id, default_limit)
        )
        await self.db.commit()
    
    async def allow_subscription(self, user_id: int):
        """Разрешает пользователю создавать подписки"""
        await self.db.execute(
            "INSERT OR IGNORE INTO users (id, allowed) VALUES (?, TRUE) "
            "ON CONFLICT(id) DO UPDATE SET allowed = TRUE",
            (user_id,)
        )
        await self.db.commit()

    async def revoke_subscription(self, user_id: int):
        """Запрещает пользователю создавать подписки"""
        await self.db.execute(
            "UPDATE users SET allowed = FALSE WHERE id = ?",
            (user_id,)
        )
        await self.db.commit()

    async def set_subscription_limit(self, user_id: int, limit: int):
        """Устанавливает лимит подписок"""
        await self.db.execute(
            "INSERT OR IGNORE INTO users (id, subscription_limit) VALUES (?, ?) "
            "ON CONFLICT(id) DO UPDATE SET subscription_limit = ?",
            (user_id, limit, limit)
        )
        await self.db.commit()

    async def get_all_users(self):
        """Возвращает список всех пользователей"""
        cursor = await self.db.execute("SELECT id, allowed, subscription_limit FROM users")
        return await cursor.fetchall()
    
    async def add_subscription(self, subscription_data):
        """Добавляет новую подписку"""
        await self.ensure_user(subscription_data['user_id'])
        await self.db.execute(
            """INSERT INTO subscriptions 
            (chat_id, region, category, keywords, pmin, pmax, market_price, condition, filter, source_url, last_seen) 
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))""",
            (
                subscription_data['user_id'],
                subscription_data['region'],
                subscription_data['category'],
                subscription_data['keywords'],
                subscription_data['pmin'],
                subscription_data['pmax'],
                subscription_data.get('market_price', 0),
                subscription_data['condition'],
                subscription_data.get('filter', '1'),
                subscription_data.get('source_url')
            )
        )
        await self.db.commit()

    async def add_subscription_by_url(
        self,
        user_id: int,
        source_url: str,
        market_price: int = 0,
        send_photos: bool = True,
        send_phone: bool = True,
        send_description: bool = True
    ):
        await self.ensure_user(user_id)
        await self.db.execute(
            """INSERT INTO subscriptions
            (chat_id, region, category, keywords, pmin, pmax, market_price, condition, filter, source_url, last_seen, send_photos, send_phone, send_description)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'), ?, ?, ?)""",
            (
                user_id,
                "",
                "",
                "",
                0,
                0,
                market_price,
                0,
                "1",
                source_url,
                1 if send_photos else 0,
                1 if send_phone else 0,
                1 if send_description else 0
            )
        )
        await self.db.commit()
    
    async def get_user_subscriptions(self, user_id):
        """Возвращает подписки пользователя"""
        await self.ensure_user(user_id)
        cursor = await self.db.execute(
            "SELECT * FROM subscriptions WHERE chat_id = ?", 
            (user_id,)
        )
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in await cursor.fetchall()]
    
    async def check_subscription_limit(self, user_id: int) -> bool:
        """Проверяет, не превышен ли лимит подписок.
        0 означает без лимита (unlimited).
        """
        await self.ensure_user(user_id)
        cursor = await self.db.execute(
            "SELECT subscription_limit FROM users WHERE id = ?",
            (user_id,)
        )
        limit = await cursor.fetchone()
        
        subscription_limit = limit[0] if limit and limit[0] is not None else 0

        cursor = await self.db.execute(
            "SELECT COUNT(*) FROM subscriptions WHERE chat_id = ?",
            (user_id,)
        )
        current_count = (await cursor.fetchone())[0]
        
        return current_count < subscription_limit

    async def get_user_limit(self, user_id: int) -> int:
        """Возвращает текущий лимит подписок пользователя"""
        cursor = await self.db.execute(
            "SELECT subscription_limit FROM users WHERE id = ?",
            (user_id,)
        )
        limit = await cursor.fetchone()
        return limit[0] if limit else 0
    
    async def get_all_users_with_counts(self):
        """Возвращает пользователей с количеством подписок в виде словарей"""
        cursor = await self.db.execute(
            """SELECT 
                u.id, 
                u.allowed, 
                u.subscription_limit, 
                COUNT(s.id) as current_subscriptions
            FROM users u
            LEFT JOIN subscriptions s ON u.id = s.chat_id
            GROUP BY u.id"""
        )
        
        # Получаем названия колонок
        columns = [column[0] for column in cursor.description]
        
        # Преобразуем в список словарей
        result = []
        async for row in cursor:
            result.append(dict(zip(columns, row)))
        
        return result
    
    async def get_all_subscriptions(self):
        cursor = await self.db.execute("SELECT * FROM subscriptions")
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) async for row in cursor]

    async def get_subscription_by_id(self, subscription_id: int):
        cursor = await self.db.execute(
            "SELECT * FROM subscriptions WHERE id = ?",
            (subscription_id,)
        )
        row = await cursor.fetchone()
        if not row:
            return None
        columns = [col[0] for col in cursor.description]
        return dict(zip(columns, row))

    async def delete_subscriptions_by_user(self, user_id: int):
        cursor = await self.db.execute(
            "SELECT COUNT(*) FROM subscriptions WHERE chat_id = ?",
            (user_id,)
        )
        count = (await cursor.fetchone())[0]
        await self.db.execute(
            "DELETE FROM subscriptions WHERE chat_id = ?",
            (user_id,)
        )
        await self.db.commit()
        return count

    async def update_subscription_market_price(self, subscription_id: int, market_price: int):
        await self.db.execute(
            "UPDATE subscriptions SET market_price = ? WHERE id = ?",
            (market_price, subscription_id)
        )
        await self.db.commit()
    
    async def delete_subscription(self, subscription_id):
        await self.db.execute(
            "DELETE FROM subscriptions WHERE id = ?",
            (subscription_id,)
        )
        await self.db.commit()
