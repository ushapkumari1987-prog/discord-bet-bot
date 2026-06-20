import os
import asyncpg
from db.schema import CREATE_SQL

_pool = None

async def get_pool():
    global _pool
    if _pool is None:
        _pool = await asyncpg.create_pool(os.environ["DATABASE_URL"], min_size=2, max_size=10)
        async with _pool.acquire() as conn:
            await conn.execute(CREATE_SQL)
            rows = await conn.fetch("SELECT id FROM house")
            if not rows:
                await conn.execute("INSERT INTO house (balance) VALUES (50)")
    return _pool

async def get_or_create_user(discord_id: str, username: str):
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT * FROM users WHERE discord_id=$1", discord_id)
        if not row:
            await conn.execute(
                "INSERT INTO users (discord_id, username) VALUES ($1,$2) ON CONFLICT DO NOTHING",
                discord_id, username)
            row = await conn.fetchrow("SELECT * FROM users WHERE discord_id=$1", discord_id)
        elif row["username"] != username:
            await conn.execute("UPDATE users SET username=$1 WHERE discord_id=$2", username, discord_id)
            row = await conn.fetchrow("SELECT * FROM users WHERE discord_id=$1", discord_id)
        return row

async def get_balance(discord_id: str) -> float:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT balance FROM users WHERE discord_id=$1", discord_id)
        return float(row["balance"]) if row else 0.0

async def add_balance(discord_id: str, amount: float):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET balance=balance+$1 WHERE discord_id=$2", amount, discord_id)

async def subtract_balance(discord_id: str, amount: float):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("UPDATE users SET balance=balance-$1 WHERE discord_id=$2", amount, discord_id)

async def record_bet(discord_id, username, game, bet_amount, win_amount, outcome, multiplier, details=""):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute(
            """UPDATE users SET
               total_wagered=total_wagered+$1,
               total_won=total_won+$2,
               total_lost=total_lost+$3,
               games_played=games_played+1
               WHERE discord_id=$4""",
            bet_amount,
            win_amount if outcome == "win" else 0,
            bet_amount if outcome == "lose" else 0,
            discord_id)
        await conn.execute(
            """INSERT INTO bets (discord_id,username,game,bet_amount,win_amount,outcome,multiplier,details)
               VALUES ($1,$2,$3,$4,$5,$6,$7,$8)""",
            discord_id, username, game, bet_amount, win_amount, outcome, multiplier, details)

async def house_wins(amount: float):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("UPDATE house SET balance=balance+$1", amount)

async def house_loses(amount: float):
    pool = await get_pool()
    async with pool.acquire() as conn:
        await conn.execute("UPDATE house SET balance=GREATEST(0,balance-$1)", amount)

async def get_house():
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetchrow("SELECT * FROM house LIMIT 1")

async def should_force_lose(discord_id: str, bet: float) -> bool:
    if bet < 1.0:
        return False
    import random
    pool = await get_pool()
    async with pool.acquire() as conn:
        top3 = await conn.fetch("SELECT discord_id FROM users ORDER BY balance DESC LIMIT 3")
        if discord_id in [r["discord_id"] for r in top3]:
            return random.random() < 0.80
    return False

async def get_top_by_balance(limit=5):
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT username,balance FROM users ORDER BY balance DESC LIMIT $1", limit)

async def get_top_by_wagered(limit=5):
    pool = await get_pool()
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT username,total_wagered FROM users ORDER BY total_wagered DESC LIMIT $1", limit)

async def credit_deposit(discord_id: str, amount: float):
    await add_balance(discord_id, amount)

async def get_next_ltc_index() -> int:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT MAX(address_index) as mx FROM users WHERE ltc_address IS NOT NULL")
        return (row["mx"] or -1) + 1

async def get_next_sol_index() -> int:
    pool = await get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT MAX(sol_address_index) as mx FROM users WHERE sol_address IS NOT NULL")
        return (row["mx"] or -1) + 1
