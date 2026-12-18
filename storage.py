"""Per-user DPAPI protected template storage."""
import ctypes as C
from ctypes import wintypes as W
import json
import os
from pathlib import Path
import sqlite3
from datetime import datetime

class Blob(C.Structure):
    _fields_ = [('size', W.DWORD), ('data', C.POINTER(C.c_byte))]

def protect(data, decrypt=False):
    if os.name != 'nt':
        raise RuntimeError('Windows DPAPI is required.')
    crypt = C.WinDLL('crypt32', use_last_error=True)
    kernel = C.WinDLL('kernel32', use_last_error=True)
    kernel.LocalFree.argtypes = [C.c_void_p]
    kernel.LocalFree.restype = C.c_void_p
    buf = C.create_string_buffer(data)
    src = Blob(len(data), C.cast(buf, C.POINTER(C.c_byte)))
    dst = Blob()
    fn = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    fn.argtypes = [C.POINTER(Blob), C.c_void_p, C.c_void_p, C.c_void_p, C.c_void_p, W.DWORD, C.POINTER(Blob)]
    fn.restype = W.BOOL
    if not fn(C.byref(src), None, None, None, None, 1, C.byref(dst)):
        raise C.WinError(C.get_last_error())
    try:
        return C.string_at(dst.data, dst.size)
    finally:
        kernel.LocalFree(C.cast(dst.data, C.c_void_p))

class Store:
    def __init__(self, path=None):
        if path is None:
            folder = Path(os.environ['LOCALAPPDATA']) / 'UniversalAutoTyper'
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / 'data.sqlite3'
        self.db = sqlite3.connect(path)
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS templates (id INTEGER PRIMARY KEY, payload BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY, time TEXT, status TEXT);
        ''')

    def list_templates(self):
        return [(i, json.loads(protect(blob, True))) for i, blob in self.db.execute('SELECT id,payload FROM templates ORDER BY id')]

    def save(self, item, ident=None):
        blob = protect(json.dumps(item, ensure_ascii=False).encode('utf-8'))
        with self.db:
            if ident is None:
                return self.db.execute('INSERT INTO templates(payload) VALUES (?)', (blob,)).lastrowid
            self.db.execute('UPDATE templates SET payload=? WHERE id=?', (blob, ident))
        return ident

    def delete(self, ident):
        with self.db:
            self.db.execute('DELETE FROM templates WHERE id=?', (ident,))

    def setting(self, key, default):
        row = self.db.execute('SELECT value FROM settings WHERE key=?', (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set_setting(self, key, value):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO settings VALUES (?,?)', (key, json.dumps(value)))

    def log(self, status):
        with self.db:
            self.db.execute('INSERT INTO history(time,status) VALUES (?,?)', (datetime.now().isoformat(timespec='seconds'), status))

    def history(self):
        return self.db.execute('SELECT time,status FROM history ORDER BY id DESC').fetchall()
