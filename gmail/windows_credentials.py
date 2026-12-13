"""Generic credentials scoped to this Windows user and computer."""

import ctypes as c
from ctypes import wintypes as w
import json


class Credential(c.Structure):
    _fields_ = [
        ("Flags", w.DWORD), ("Type", w.DWORD), ("TargetName", w.LPWSTR),
        ("Comment", w.LPWSTR), ("LastWritten", w.FILETIME),
        ("CredentialBlobSize", w.DWORD), ("CredentialBlob", c.c_void_p),
        ("Persist", w.DWORD), ("AttributeCount", w.DWORD),
        ("Attributes", c.c_void_p), ("TargetAlias", w.LPWSTR), ("UserName", w.LPWSTR),
    ]


GENERIC = 1
LOCAL_MACHINE = 2
advapi = c.WinDLL("Advapi32.dll", use_last_error=True)
pointer = c.POINTER(Credential)
advapi.CredWriteW.argtypes = [pointer, w.DWORD]
advapi.CredReadW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, c.POINTER(pointer)]
advapi.CredFree.argtypes = [c.c_void_p]
advapi.CredFree.restype = None


def target(account):
    return "home-sweet-home/gmail/" + account.casefold()


def save(account, data):
    blob = c.create_string_buffer(json.dumps(data).encode())
    record = Credential(Type=GENERIC, TargetName=target(account), UserName=account,
                        Persist=LOCAL_MACHINE, CredentialBlob=c.addressof(blob),
                        CredentialBlobSize=c.sizeof(blob) - 1)
    if not advapi.CredWriteW(c.byref(record), 0):
        raise c.WinError(c.get_last_error())


def load(account):
    record = pointer()
    if not advapi.CredReadW(target(account), GENERIC, 0, c.byref(record)):
        if c.get_last_error() == 1168:
            raise ValueError("Use --client CAMINHO connect para autorizar esta conta.")
        raise c.WinError(c.get_last_error())
    try:
        item = record.contents
        return json.loads(c.string_at(item.CredentialBlob, item.CredentialBlobSize))
    finally:
        advapi.CredFree(record)
