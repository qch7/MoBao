"""个人中心 API — 用户资料 & 教师身份卡 CRUD"""
import logging
from typing import List
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.db import DBUser, DBTeacherProfile
from app.models.schemas import (
    TeacherProfileCreate,
    TeacherProfileUpdate,
    TeacherProfileResponse,
    UserProfileUpdate,
    UserProfile,
)
from app.services.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/profile", tags=["个人中心"])


# ─── 辅助：DB → Pydantic ───────────────────────────────────

def _profile_to_response(p: DBTeacherProfile) -> TeacherProfileResponse:
    return TeacherProfileResponse(
        id=str(p.id),
        name=p.name,
        grade=p.grade,
        subject=p.subject,
        gender=p.gender,
        age=p.age,
        teaching_years=p.teaching_years,
        region=p.region,
        teaching_styles=p.teaching_styles or [],
        is_default=p.is_default,
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


# ─── 用户资料 ──────────────────────────────────────────────

@router.get("/me", response_model=UserProfile)
async def get_profile(
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取完整个人资料（含所有身份卡）"""
    result = await db.execute(
        select(DBTeacherProfile)
        .where(DBTeacherProfile.user_id == user.id)
        .order_by(DBTeacherProfile.created_at)
    )
    profiles = result.scalars().all()

    return UserProfile(
        id=str(user.id),
        username=user.username,
        display_name=user.display_name,
        email=user.email,
        phone=user.phone,
        bio=user.bio,
        teacher_profiles=[_profile_to_response(p) for p in profiles],
    )


@router.put("/me", response_model=UserProfile)
async def update_profile(
    req: UserProfileUpdate,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新个人基本信息"""
    user.display_name = req.display_name or user.display_name
    user.email = req.email
    user.phone = req.phone
    user.bio = req.bio
    await db.flush()

    # 返回完整资料
    result = await db.execute(
        select(DBTeacherProfile)
        .where(DBTeacherProfile.user_id == user.id)
        .order_by(DBTeacherProfile.created_at)
    )
    profiles = result.scalars().all()

    logger.info(f"用户 {user.username} 更新个人资料")
    return UserProfile(
        id=str(user.id),
        username=user.username,
        display_name=user.display_name,
        email=user.email,
        phone=user.phone,
        bio=user.bio,
        teacher_profiles=[_profile_to_response(p) for p in profiles],
    )


# ─── 身份卡 CRUD ──────────────────────────────────────────

@router.get("/cards", response_model=List[TeacherProfileResponse])
async def list_cards(
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取身份卡列表"""
    result = await db.execute(
        select(DBTeacherProfile)
        .where(DBTeacherProfile.user_id == user.id)
        .order_by(DBTeacherProfile.created_at)
    )
    profiles = result.scalars().all()
    return [_profile_to_response(p) for p in profiles]


@router.get("/cards/{card_id}", response_model=TeacherProfileResponse)
async def get_card(
    card_id: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取单个身份卡详情"""
    result = await db.execute(
        select(DBTeacherProfile)
        .where(DBTeacherProfile.id == card_id, DBTeacherProfile.user_id == user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="身份卡不存在")
    return _profile_to_response(profile)


@router.post("/cards", response_model=TeacherProfileResponse, status_code=201)
async def create_card(
    req: TeacherProfileCreate,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """创建身份卡"""
    # 如果设为默认，先取消其他默认
    if req.is_default:
        await db.execute(
            update(DBTeacherProfile)
            .where(DBTeacherProfile.user_id == user.id)
            .values(is_default=False)
        )

    # 如果是第一张卡，自动设为默认
    count_result = await db.execute(
        select(DBTeacherProfile)
        .where(DBTeacherProfile.user_id == user.id)
    )
    is_first = len(count_result.scalars().all()) == 0

    profile = DBTeacherProfile(
        user_id=user.id,
        name=req.name,
        grade=req.grade,
        subject=req.subject,
        gender=req.gender,
        age=req.age,
        teaching_years=req.teaching_years,
        region=req.region,
        teaching_styles=req.teaching_styles,
        is_default=req.is_default or is_first,
    )
    db.add(profile)
    await db.flush()

    logger.info(f"用户 {user.username} 创建身份卡: {profile.name}")
    return _profile_to_response(profile)


@router.put("/cards/{card_id}", response_model=TeacherProfileResponse)
async def update_card(
    card_id: str,
    req: TeacherProfileUpdate,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新身份卡"""
    result = await db.execute(
        select(DBTeacherProfile)
        .where(DBTeacherProfile.id == card_id, DBTeacherProfile.user_id == user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="身份卡不存在")

    profile.name = req.name
    profile.grade = req.grade
    profile.subject = req.subject
    profile.gender = req.gender
    profile.age = req.age
    profile.teaching_years = req.teaching_years
    profile.region = req.region
    profile.teaching_styles = req.teaching_styles
    await db.flush()

    logger.info(f"用户 {user.username} 更新身份卡: {profile.name}")
    return _profile_to_response(profile)


@router.delete("/cards/{card_id}", status_code=204)
async def delete_card(
    card_id: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除身份卡"""
    result = await db.execute(
        select(DBTeacherProfile)
        .where(DBTeacherProfile.id == card_id, DBTeacherProfile.user_id == user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="身份卡不存在")

    was_default = profile.is_default
    await db.delete(profile)
    await db.flush()

    # 如果删除的是默认卡，将最早的一张设为默认
    if was_default:
        result = await db.execute(
            select(DBTeacherProfile)
            .where(DBTeacherProfile.user_id == user.id)
            .order_by(DBTeacherProfile.created_at)
            .limit(1)
        )
        first = result.scalar_one_or_none()
        if first:
            first.is_default = True
            await db.flush()

    logger.info(f"用户 {user.username} 删除身份卡: {card_id}")


@router.put("/cards/{card_id}/default", response_model=TeacherProfileResponse)
async def set_default_card(
    card_id: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """设为默认身份卡"""
    result = await db.execute(
        select(DBTeacherProfile)
        .where(DBTeacherProfile.id == card_id, DBTeacherProfile.user_id == user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="身份卡不存在")

    # 取消其他默认
    await db.execute(
        update(DBTeacherProfile)
        .where(DBTeacherProfile.user_id == user.id)
        .values(is_default=False)
    )
    profile.is_default = True
    await db.flush()

    logger.info(f"用户 {user.username} 设置默认身份卡: {profile.name}")
    return _profile_to_response(profile)
