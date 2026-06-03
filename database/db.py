import aiomysql
from config import DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME

_pool: aiomysql.Pool | None = None


async def get_pool() -> aiomysql.Pool:
    global _pool
    if _pool is None:
        _pool = await aiomysql.create_pool(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            db=DB_NAME,
            autocommit=True,
            charset="utf8mb4",
        )
    return _pool


async def init_db():
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id          INT AUTO_INCREMENT PRIMARY KEY,
                    telegram_id BIGINT UNIQUE NOT NULL,
                    username    VARCHAR(255),
                    notify_time VARCHAR(5) DEFAULT '09:00',
                    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)
            await cur.execute("""
                CREATE TABLE IF NOT EXISTS orchids (
                    id                   INT AUTO_INCREMENT PRIMARY KEY,
                    user_id              BIGINT NOT NULL,
                    name                 VARCHAR(255) NOT NULL,
                    species              VARCHAR(100) NOT NULL,
                    color                VARCHAR(100),
                    last_watered         DATE,
                    last_fertilized      DATE,
                    last_repotted        DATE,
                    watering_interval    INT DEFAULT 7,
                    fertilizing_interval INT DEFAULT 14,
                    repotting_interval   INT DEFAULT 365,
                    notes                TEXT,
                    created_at           TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(telegram_id)
                        ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
            """)


# ─── Users ────────────────────────────────────────────────────────────────────

async def add_user(telegram_id: int, username: str = None):
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "INSERT IGNORE INTO users (telegram_id, username) VALUES (%s, %s)",
                (telegram_id, username)
            )


async def get_user(telegram_id: int):
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT * FROM users WHERE telegram_id = %s", (telegram_id,)
            )
            return await cur.fetchone()


async def update_notify_time(telegram_id: int, time: str):
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "UPDATE users SET notify_time = %s WHERE telegram_id = %s",
                (time, telegram_id)
            )


async def get_all_users():
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute("SELECT * FROM users")
            return await cur.fetchall()


# ─── Orchids ──────────────────────────────────────────────────────────────────

async def add_orchid(user_id: int, name: str, species: str, color: str = None,
                     watering_interval: int = 7, fertilizing_interval: int = 14):
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """INSERT INTO orchids
                   (user_id, name, species, color, watering_interval, fertilizing_interval)
                   VALUES (%s, %s, %s, %s, %s, %s)""",
                (user_id, name, species, color, watering_interval, fertilizing_interval)
            )


async def get_user_orchids(user_id: int):
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT * FROM orchids WHERE user_id = %s ORDER BY name",
                (user_id,)
            )
            return await cur.fetchall()


async def get_orchid(orchid_id: int, user_id: int):
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT * FROM orchids WHERE id = %s AND user_id = %s",
                (orchid_id, user_id)
            )
            return await cur.fetchone()


async def update_orchid_care(orchid_id: int, care_type: str):
    from datetime import date
    field_map = {
        "water":      "last_watered",
        "fertilize":  "last_fertilized",
        "repot":      "last_repotted",
    }
    field = field_map.get(care_type)
    if not field:
        return
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                f"UPDATE orchids SET {field} = %s WHERE id = %s",
                (date.today().isoformat(), orchid_id)
            )


async def update_orchid_notes(orchid_id: int, user_id: int, notes: str):
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "UPDATE orchids SET notes = %s WHERE id = %s AND user_id = %s",
                (notes, orchid_id, user_id)
            )


async def delete_orchid(orchid_id: int, user_id: int):
    pool = await get_pool()
    async with pool.acquire() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                "DELETE FROM orchids WHERE id = %s AND user_id = %s",
                (orchid_id, user_id)
            )


async def get_orchids_needing_care(user_id: int):
    from datetime import date
    today = date.today()
    orchids = await get_user_orchids(user_id)
    # indices: 0=id,1=user_id,2=name,3=species,4=color,5=last_watered,
    #          6=last_fertilized,7=last_repotted,8=watering_interval,
    #          9=fertilizing_interval,10=repotting_interval,11=notes
    needing_care = []
    for o in orchids:
        needs = []
        if o[5]:
            if (today - o[5]).days >= o[8]:
                needs.append("💧 полив")
        else:
            needs.append("💧 полив (никогда не поливали)")

        if o[6]:
            if (today - o[6]).days >= o[9]:
                needs.append("🌿 подкормка")
        else:
            needs.append("🌿 подкормка (никогда не подкармливали)")

        if needs:
            needing_care.append((o, needs))
    return needing_care
