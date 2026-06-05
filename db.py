import aiosqlite

from utils import create_resource_in_executable_dir, get_abspath


class Database:
    def __init__(self, db_file_path: str) -> None:
        self.db_file_path = db_file_path
        self.conn: aiosqlite.Connection | None = None

    async def connect(self) -> aiosqlite.Connection:
        self.conn = await aiosqlite.connect(self.db_file_path)
        await self._create_tables()
        return self.conn

    async def _create_tables(self) -> None:
        await self.conn.execute('''
            CREATE TABLE IF NOT EXISTS blacklist (
                user_id TEXT NOT NULL UNIQUE
            )
        ''')
        await self.conn.commit()

    async def add_to_blacklist(self, user_id: str) -> None:
        try:
            async with self.conn.execute('INSERT INTO blacklist (user_id) VALUES (?)', (user_id,)):
                await self.conn.commit()
        except aiosqlite.IntegrityError:
            pass

    async def get_all_users(self) -> list[str]:
        cursor = await self.conn.execute('SELECT user_id FROM blacklist')
        users = await cursor.fetchall()
        return [user[0] for user in users]

    async def close(self) -> None:
        if self.conn:
            await self.conn.close()


def create_database() -> Database:
    create_resource_in_executable_dir('blacklist/blacklist.db')
    return Database(get_abspath('blacklist/blacklist.db'))
