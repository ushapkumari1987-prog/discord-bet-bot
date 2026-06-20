import hmac
import hashlib
import struct

def _ed25519_master(seed_bytes: bytes):
    return hmac.new(b"ed25519 seed", seed_bytes, hashlib.sha512).digest()

def _ckd_hardened(key: bytes, chain: bytes, index: int):
    idx = index | 0x80000000
    data = b"\x00" + key + struct.pack(">I", idx)
    I = hmac.new(chain, data, hashlib.sha512).digest()
    return I[:32], I[32:]

def _derive(seed_hex: str, path: list) -> bytes:
    seed = bytes.fromhex(seed_hex)
    I = _ed25519_master(seed)
    key, chain = I[:32], I[32:]
    for idx in path:
        key, chain = _ckd_hardened(key, chain, idx)
    return key

def derive_sol_address(seed_hex: str, index: int) -> str:
    try:
        from solders.keypair import Keypair
        key = _derive(seed_hex, [44, 501, index, 0])
        kp = Keypair.from_seed(key)
        return str(kp.pubkey())
    except Exception as e:
        return f"SOL_ERR_{index}"

def derive_sol_private(seed_hex: str, index: int):
    try:
        from solders.keypair import Keypair
        import base58
        key = _derive(seed_hex, [44, 501, index, 0])
        kp = Keypair.from_seed(key)
        return str(kp.pubkey()), base58.b58encode(bytes(kp)).decode()
    except Exception as e:
        return f"SOL_ERR_{index}", str(e)
