"""Password-authenticated sessions; all private data is scoped to the signed-in user."""
import hashlib
import hmac
import os
import secrets
from datetime import datetime,timezone,timedelta
from uuid import uuid4
from fastapi import HTTPException,Request
from .database import connect

def password_hash(password):
    if len(password)<12:raise ValueError('Mật khẩu cần ít nhất 12 ký tự.')
    salt=secrets.token_hex(16)
    value=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),600_000).hex()
    return salt+':'+value

def password_matches(password,encoded):
    try:salt,expected=encoded.split(':')
    except ValueError:return False
    actual=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),600_000).hex()
    return hmac.compare_digest(actual,expected)

def create_user(username,password,role='user'):
    if not 3<=len(username)<=80:raise ValueError('Tên tài khoản cần 3–80 ký tự.')
    value=password_hash(password)
    with connect() as db:
        return db.execute('INSERT INTO vl_users(id,username,password_hash,role) VALUES (%s,%s,%s,%s) RETURNING id,username,role',
                          (uuid4(),username,value,role)).fetchone()

def login(username,password):
    with connect() as db:
        user=db.execute('SELECT * FROM vl_users WHERE username=%s',(username,)).fetchone()
        # Run equivalent work for an unknown username.
        encoded=user['password_hash'] if user else '00'*16+':'+'00'*32
        valid=password_matches(password,encoded)
        if not user or not valid:raise HTTPException(401,'Tên tài khoản hoặc mật khẩu không đúng.')
        token=secrets.token_urlsafe(40)
        db.execute('INSERT INTO vl_sessions(token_hash,user_id,expires_at) VALUES (%s,%s,%s)',
                   (hashlib.sha256(token.encode()).hexdigest(),user['id'],datetime.now(timezone.utc)+timedelta(days=7)))
    return token,{k:user[k] for k in ('id','username','role')}

def current_user(request:Request):
    token=request.cookies.get('vl_session')
    auth=request.headers.get('Authorization','')
    if auth.startswith('Bearer '):token=auth[7:]
    if not token:raise HTTPException(401,'Bạn cần đăng nhập để mở hội thoại và hồ sơ riêng.')
    with connect() as db:
        user=db.execute('SELECT u.id,u.username,u.role FROM vl_sessions s JOIN vl_users u ON u.id=s.user_id WHERE s.token_hash=%s AND s.expires_at>now()',
                        (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
    if not user:raise HTTPException(401,'Phiên đăng nhập đã hết hạn.')
    return user
