import base64
import ctypes
from ctypes import wintypes
import os

class DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

def _blob(data: bytes):
    buffer = ctypes.create_string_buffer(data)
    return DATA_BLOB(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char))), buffer

def protect(secret: str) -> bytes:
    raw = secret.encode("utf-8")
    if os.name != "nt":
        raise RuntimeError("토큰 암호화는 Windows에서만 지원됩니다.")
    source, keep = _blob(raw)
    output = DATA_BLOB()
    if not ctypes.windll.crypt32.CryptProtectData(ctypes.byref(source), "Character Studio", None, None, None, 0, ctypes.byref(output)):
        raise ctypes.WinError()
    try:
        return base64.b64encode(ctypes.string_at(output.pbData, output.cbData))
    finally:
        ctypes.windll.kernel32.LocalFree(output.pbData)

def unprotect(payload: bytes) -> str:
    encrypted = base64.b64decode(payload)
    source, keep = _blob(encrypted)
    output = DATA_BLOB()
    if not ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(source), None, None, None, None, 0, ctypes.byref(output)):
        raise ctypes.WinError()
    try:
        return ctypes.string_at(output.pbData, output.cbData).decode("utf-8")
    finally:
        ctypes.windll.kernel32.LocalFree(output.pbData)
