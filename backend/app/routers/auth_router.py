"""认证 API — 注册 / 登录 / 获取当前用户"""
#开发i
import logging
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.entity.db import DBUser
from app.entity.schemas import RegisterRequest, LoginRequest, TokenResponse, UserInfo
from app.services.auth_service import hash_password, verify_password, create_access_token, get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["认证"])


@router.post("/register", response_model=TokenResponse)
async def register(req: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """注册新用户"""
    username = (req.username or "").strip()
    if not 3 <= len(username) <= 32:
        raise HTTPException(status_code=400, detail="用户名长度需为 3-32 个字符")
    if username.lower() == settings.ADMIN_USERNAME.lower():
        raise HTTPException(status_code=400, detail="该用户名为保留用户名")
    if len(req.password) < 8:
        raise HTTPException(status_code=400, detail="密码长度至少 8 位")
    if len(req.password.encode("utf-8")) > 72:
        raise HTTPException(status_code=400, detail="密码过长（最多 72 字节）")
    req.username = username

    # 检查用户名是否已存在
    existing = await db.execute(
        select(DBUser).where(DBUser.username == req.username)
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="用户名已存在")

    user = DBUser(
        username=req.username,
        display_name=req.display_name or req.username,
        hashed_password=hash_password(req.password),
    )
    db.add(user)
    await db.flush()

    token = create_access_token(str(user.id), user.username)
    logger.info(f"新用户注册: {user.username}")
    return TokenResponse(
        access_token=token,
        user=UserInfo(
            id=str(user.id),
            username=user.username,
            display_name=user.display_name,
            is_admin=user.is_admin,
        ),
    )


@router.post("/login", response_model=TokenResponse)
async def login(req: LoginRequest, db: AsyncSession = Depends(get_db)):
    """用户登录"""
    result = await db.execute(
        select(DBUser).where(DBUser.username == req.username)
    )
    user = result.scalar_one_or_none()

    if not user or not verify_password(req.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="用户名或密码错误")

    token = create_access_token(str(user.id), user.username)
    logger.info(f"用户登录: {user.username}")
    return TokenResponse(
        access_token=token,
        user=UserInfo(
            id=str(user.id),
            username=user.username,
            display_name=user.display_name,
            is_admin=user.is_admin,
        ),
    )


@router.get("/me", response_model=UserInfo)
async def get_me(user: DBUser = Depends(get_current_user)):
    """获取当前登录用户信息"""
    return UserInfo(
        id=str(user.id),
        username=user.username,
        display_name=user.display_name,
        is_admin=user.is_admin,
    )
