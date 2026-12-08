import hashlib
import hmac
import os
import re
import sqlite3
from pathlib import Path
from contextlib import contextmanager


class Accounts:
    def __init__(self,path):
        self.path=Path(path); self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT NOT NULL,email TEXT NOT NULL UNIQUE,password TEXT NOT NULL)')

    @contextmanager
    def connect(self):
        db=sqlite3.connect(self.path); db.row_factory=sqlite3.Row
        try:
            with db: yield db
        finally: db.close()

    @staticmethod
    def digest(password,salt=None):
        salt=salt or os.urandom(16)
        value=hashlib.scrypt(password.encode(),salt=salt,n=16384,r=8,p=1)
        return salt.hex()+':'+value.hex()

    @staticmethod
    def validate(name,email,password=None,confirm=None):
        if not name.strip() or len(name)>80: raise ValueError('Атыңызды енгізіңіз (80 таңбаға дейін).')
        if len(email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email.strip()): raise ValueError('Пошта мекенжайын дұрыс енгізіңіз.')
        if password is not None:
            if not 8<=len(password)<=128: raise ValueError('Құпиясөз 8–128 таңбадан тұруы керек.')
            if password!=confirm: raise ValueError('Құпиясөздер сәйкес келмейді.')

    def register(self,name,email,password,confirm):
        email=email.strip().casefold(); name=name.strip(); self.validate(name,email,password,confirm)
        try:
            with self.connect() as db:
                uid=db.execute('INSERT INTO users(name,email,password) VALUES(?,?,?)',(name,email,self.digest(password))).lastrowid
        except sqlite3.IntegrityError:
            raise ValueError('Бұл пошта тіркелген. Кіру бөліміне өтіңіз.') from None
        return dict(id=uid,name=name,email=email)

    def login(self,email,password):
        if len(password)>128: raise ValueError('Пошта немесе құпиясөз қате.')
        with self.connect() as db: row=db.execute('SELECT * FROM users WHERE email=?',(email.strip().casefold(),)).fetchone()
        salt=bytes.fromhex(row['password'].split(':')[0]) if row else bytes(16)
        candidate=self.digest(password,salt)
        if not row or not hmac.compare_digest(candidate,row['password']): raise ValueError('Пошта немесе құпиясөз қате.')
        return {k:row[k] for k in ('id','name','email')}

    def update(self,uid,name,email):
        self.validate(name,email); email=email.strip().casefold(); name=name.strip()
        try:
            with self.connect() as db: db.execute('UPDATE users SET name=?,email=? WHERE id=?',(name,email,uid))
        except sqlite3.IntegrityError: raise ValueError('Бұл пошта басқа аккаунтта тіркелген.') from None
        return dict(id=uid,name=name,email=email)

    def change_password(self,uid,old,password,confirm):
        with self.connect() as db: row=db.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone()
        self.login(row['email'],old); self.validate(row['name'],row['email'],password,confirm)
        with self.connect() as db: db.execute('UPDATE users SET password=? WHERE id=?',(self.digest(password),uid))
