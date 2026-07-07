import os
import secrets
from fastapi import FastAPI, Depends, HTTPException, Form
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from jose import jwt, JWTError

from .database import Base, engine, get_db, SessionLocal
from .models import User, Portfolio, InviteCode
from .security import hash_password, verify_password, create_token, SECRET_KEY, ALGORITHM

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Project APEX Private Alpha", version="0.1.0")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/login")

def bootstrap_admin():
    db = SessionLocal()
    try:
        admin_email = os.getenv("ADMIN_EMAIL", "admin@apex.local")
        admin_password = os.getenv("ADMIN_PASSWORD", "ChangeMe123!")
        admin = db.query(User).filter(User.email == admin_email).first()
        if not admin:
            user = User(
                email=admin_email,
                password_hash=hash_password(admin_password),
                role="admin",
                is_approved=True,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            db.add(Portfolio(user_id=user.id, name="Admin Portfolio"))
            db.commit()
    finally:
        db.close()

bootstrap_admin()

@app.get("/")
def home():
    return FileResponse("web/index.html")

@app.get("/admin")
def admin_page():
    return FileResponse("web/admin.html")

@app.get("/api/health")
def health():
    return {"status": "running", "service": "Project APEX Private Alpha"}

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except JWTError:
        raise HTTPException(status_code=401, detail="인증 실패")

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="사용자 없음")
    if not user.is_approved:
        raise HTTPException(status_code=403, detail="관리자 승인 대기 중입니다.")
    return user

def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="관리자 권한이 필요합니다.")
    return user

@app.post("/api/register")
def register(
    email: str = Form(...),
    password: str = Form(...),
    invite_code: str = Form(...),
    db: Session = Depends(get_db)
):
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(status_code=400, detail="이미 가입된 이메일입니다.")

    invite = db.query(InviteCode).filter(InviteCode.code == invite_code, InviteCode.is_used == False).first()
    if not invite:
        raise HTTPException(status_code=400, detail="초대코드가 유효하지 않습니다.")

    user = User(
        email=email,
        password_hash=hash_password(password),
        role="user",
        is_approved=False
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    invite.is_used = True
    invite.used_by = user.id
    db.add(invite)
    db.add(Portfolio(user_id=user.id))
    db.commit()

    return {"message": "회원가입 완료. 관리자 승인 후 사용할 수 있습니다.", "user_id": user.id}

@app.post("/api/login")
def login(email: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="로그인 실패")
    if not user.is_approved:
        raise HTTPException(status_code=403, detail="관리자 승인 대기 중입니다.")

    return {
        "access_token": create_token(user.id, user.role),
        "token_type": "bearer",
        "role": user.role
    }

@app.get("/api/me")
def me(user: User = Depends(get_current_user)):
    return {"id": user.id, "email": user.email, "role": user.role, "is_approved": user.is_approved}

@app.get("/api/portfolio")
def portfolio(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    p = db.query(Portfolio).filter(Portfolio.user_id == user.id).first()
    return {"portfolio_id": p.id, "name": p.name, "cash": p.cash, "equity": p.equity}

@app.post("/api/admin/invite")
def create_invite(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    code = secrets.token_urlsafe(8)
    invite = InviteCode(code=code, created_by=admin.id)
    db.add(invite)
    db.commit()
    return {"invite_code": code}

@app.get("/api/admin/users")
def list_users(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    users = db.query(User).order_by(User.id.asc()).all()
    return [
        {"id": u.id, "email": u.email, "role": u.role, "is_approved": u.is_approved, "created_at": str(u.created_at)}
        for u in users
    ]

@app.post("/api/admin/users/{user_id}/approve")
def approve_user(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")
    user.is_approved = True
    db.add(user)
    db.commit()
    return {"message": "승인 완료", "user_id": user_id}

@app.post("/api/admin/users/{user_id}/disable")
def disable_user(user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if admin.id == user_id:
        raise HTTPException(status_code=400, detail="관리자 본인은 비활성화할 수 없습니다.")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="사용자를 찾을 수 없습니다.")
    user.is_approved = False
    db.add(user)
    db.commit()
    return {"message": "비활성화 완료", "user_id": user_id}
