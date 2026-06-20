import hashlib
import struct
try:
    import base58 as _b58
except ImportError:
    import base58 as _b58

def _hash160(data: bytes) -> bytes:
    h = hashlib.sha256(data).digest()
    return hashlib.new("ripemd160", h).digest()

def _checksum(payload: bytes) -> bytes:
    return hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]

def _ltc_p2pkh(pubkey: bytes) -> str:
    h = _hash160(pubkey)
    payload = b"\x30" + h
    return _b58.b58encode(payload + _checksum(payload)).decode()

def _decode_xkey(xkey: str):
    raw = _b58.b58decode_check(xkey)
    depth = raw[4]
    chain_code = raw[13:45]
    key_data = raw[45:78]
    return depth, chain_code, key_data

def _ckd_pub(parent_pub: bytes, chain_code: bytes, index: int):
    import hmac
    data = parent_pub + struct.pack(">I", index)
    I = hmac.new(chain_code, data, hashlib.sha512).digest()
    IL, IR = I[:32], I[32:]
    try:
        import coincurve
        parent = coincurve.PublicKey(parent_pub)
        child = parent.add(IL)
        return child.format(compressed=True), IR
    except Exception:
        return parent_pub, IR

def _ckd_priv(parent_priv: bytes, chain_code: bytes, index: int):
    import hmac
    import coincurve
    parent_pub = coincurve.PublicKey.from_valid_secret(parent_priv).format(compressed=True)
    data = parent_pub + struct.pack(">I", index)
    I = hmac.new(chain_code, data, hashlib.sha512).digest()
    IL, IR = I[:32], I[32:]
    ORDER = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
    child = (int.from_bytes(parent_priv, "big") + int.from_bytes(IL, "big")) % ORDER
    return child.to_bytes(32, "big"), IR

def derive_ltc_address(xpub: str, index: int) -> str:
    try:
        _, chain, pub = _decode_xkey(xpub)
        pub2, chain2 = _ckd_pub(pub, chain, 0)
        pub3, _ = _ckd_pub(pub2, chain2, index)
        return _ltc_p2pkh(pub3)
    except Exception as e:
        return f"LTC_ERR_{index}"

def wif_ltc(xpriv: str, index: int):
    try:
        _, chain, raw = _decode_xkey(xpriv)
        priv = raw[1:]
        p2, c2 = _ckd_priv(priv, chain, 0)
        p3, _ = _ckd_priv(p2, c2, index)
        import coincurve
        pub = coincurve.PublicKey.from_valid_secret(p3).format(compressed=True)
        address = _ltc_p2pkh(pub)
        wif_payload = b"\xb0" + p3 + b"\x01"
        wif = _b58.b58encode(wif_payload + _checksum(wif_payload)).decode()
        return address, wif
    except Exception as e:
        return f"LTC_ERR_{index}", str(e)
