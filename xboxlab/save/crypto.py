"""AES-256-CTR with zero third-party runtime dependencies.

Order of preference:
1. Windows CNG (bcrypt.dll) through ctypes: built into every Windows 10/11 install, very fast.
2. The `cryptography` package, when it happens to be installed (developer machines, CI on Linux).
"""
from __future__ import annotations

import os
import sys

_BLOCK = 16


def _counter_blocks(counter: bytes, blocks: int) -> bytes:
    start = int.from_bytes(counter, "big")
    mask = (1 << 128) - 1
    return b"".join(((start + i) & mask).to_bytes(16, "big") for i in range(blocks))


def _xor(data: bytes, stream: bytes) -> bytes:
    n = len(data)
    return (int.from_bytes(data, "little") ^ int.from_bytes(stream[:n], "little")).to_bytes(n, "little")


def _cng_ecb_encrypt(key: bytes, plaintext: bytes) -> bytes:
    import ctypes
    from ctypes import wintypes

    bcrypt = ctypes.WinDLL("bcrypt")
    alg = wintypes.HANDLE()
    handle = wintypes.HANDLE()
    status = bcrypt.BCryptOpenAlgorithmProvider(ctypes.byref(alg), ctypes.c_wchar_p("AES"), None, 0)
    if status:
        raise OSError(f"BCryptOpenAlgorithmProvider failed: 0x{status & 0xFFFFFFFF:08x}")
    try:
        mode = ctypes.create_unicode_buffer("ChainingModeECB")
        status = bcrypt.BCryptSetProperty(alg, ctypes.c_wchar_p("ChainingMode"), mode, ctypes.sizeof(mode), 0)
        if status:
            raise OSError(f"BCryptSetProperty failed: 0x{status & 0xFFFFFFFF:08x}")
        key_buf = ctypes.create_string_buffer(key, len(key))
        status = bcrypt.BCryptGenerateSymmetricKey(alg, ctypes.byref(handle), None, 0, key_buf, len(key), 0)
        if status:
            raise OSError(f"BCryptGenerateSymmetricKey failed: 0x{status & 0xFFFFFFFF:08x}")
        try:
            source = ctypes.create_string_buffer(plaintext, len(plaintext))
            output = ctypes.create_string_buffer(len(plaintext))
            written = wintypes.ULONG()
            status = bcrypt.BCryptEncrypt(handle, source, len(plaintext), None, None, 0, output, len(plaintext),
                                          ctypes.byref(written), 0)
            if status:
                raise OSError(f"BCryptEncrypt failed: 0x{status & 0xFFFFFFFF:08x}")
            return output.raw[:written.value]
        finally:
            bcrypt.BCryptDestroyKey(handle)
    finally:
        bcrypt.BCryptCloseAlgorithmProvider(alg, 0)


def backend_name() -> str:
    if sys.platform == "win32":
        return "Windows CNG"
    try:
        import cryptography  # noqa: F401
        return "cryptography"
    except ImportError:
        return "unavailable"


def aes_ctr(key: bytes, counter: bytes, data: bytes) -> bytes:
    """AES-256-CTR with a 128-bit big-endian counter. Encryption and decryption are the same operation."""
    if len(key) != 32 or len(counter) != 16:
        raise ValueError("AES-256-CTR needs a 32-byte key and a 16-byte counter.")
    data = bytes(data)
    if not data:
        return b""
    if sys.platform == "win32" and not os.environ.get("STUMF_FORCE_PY_CRYPTO"):
        blocks = (len(data) + _BLOCK - 1) // _BLOCK
        return _xor(data, _cng_ecb_encrypt(key, _counter_blocks(counter, blocks)))
    try:
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    except ImportError as exc:  # pragma: no cover - depends on the machine
        raise RuntimeError("No AES backend: run on Windows or install the 'cryptography' package.") from exc
    encryptor = Cipher(algorithms.AES(key), modes.CTR(counter)).encryptor()
    return encryptor.update(data) + encryptor.finalize()
