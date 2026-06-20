CREATE_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    discord_id TEXT UNIQUE NOT NULL,
    username TEXT NOT NULL,
    balance NUMERIC(18,8) DEFAULT 0,
    total_wagered NUMERIC(18,8) DEFAULT 0,
    total_won NUMERIC(18,8) DEFAULT 0,
    total_lost NUMERIC(18,8) DEFAULT 0,
    games_played INTEGER DEFAULT 0,
    ltc_address TEXT,
    sol_address TEXT,
    address_index INTEGER DEFAULT 0,
    sol_address_index INTEGER DEFAULT 0,
    affiliate_code TEXT UNIQUE,
    referred_by TEXT,
    cashback_earned NUMERIC(18,8) DEFAULT 0,
    withdraw_allowed BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS bets (
    id SERIAL PRIMARY KEY,
    discord_id TEXT NOT NULL,
    username TEXT NOT NULL,
    game TEXT NOT NULL,
    bet_amount NUMERIC(18,8) NOT NULL,
    win_amount NUMERIC(18,8) DEFAULT 0,
    outcome TEXT NOT NULL,
    multiplier NUMERIC(18,8) DEFAULT 0,
    details TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS deposits (
    id SERIAL PRIMARY KEY,
    discord_id TEXT NOT NULL,
    tx_hash TEXT UNIQUE NOT NULL,
    coin TEXT NOT NULL,
    amount NUMERIC(18,8) NOT NULL,
    ltc_amount NUMERIC(18,8),
    sol_amount NUMERIC(18,8),
    status TEXT DEFAULT 'pending',
    confirmed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS withdrawals (
    id SERIAL PRIMARY KEY,
    discord_id TEXT NOT NULL,
    username TEXT NOT NULL,
    coin TEXT NOT NULL,
    address TEXT NOT NULL,
    usd_amount NUMERIC(18,8) NOT NULL,
    coin_amount NUMERIC(18,8),
    status TEXT DEFAULT 'pending',
    tx_hash TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS house (
    id SERIAL PRIMARY KEY,
    balance NUMERIC(18,8) DEFAULT 50
);
CREATE TABLE IF NOT EXISTS redeem_codes (
    id SERIAL PRIMARY KEY,
    code TEXT UNIQUE NOT NULL,
    amount NUMERIC(18,8) NOT NULL,
    uses_left INTEGER DEFAULT 1,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE TABLE IF NOT EXISTS redeem_uses (
    id SERIAL PRIMARY KEY,
    code TEXT NOT NULL,
    discord_id TEXT NOT NULL,
    UNIQUE(code, discord_id)
);
"""
