"""用户信息管理 API — 个人中心 / 身份卡管理 / 教师信息"""
import logging
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.db import DBUser
from app.models.schemas import TeacherProfile, TeacherProfileUpdate
from app.services.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/user", tags=["用户信息"])


def _db_user_to_profile(user: DBUser) -> TeacherProfile:
    """将数据库用户对象转换为教师资料模型"""
    return TeacherProfile(
        id=str(user.id),
        username=user.username,
        display_name=user.display_name,
        gender=user.gender,
        age=user.age,
        grade_levels=user.grade_levels or [],
        subjects=user.subjects or [],
        teaching_style=user.teaching_style,
        bio=user.bio,
        avatar_url=user.avatar_url,
        phone=user.phone,
        school=user.school,
        department=user.department,
        teaching_experience=user.teaching_experience,
        certifications=user.certifications or [],
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


@router.get("/profile", response_model=TeacherProfile)
async def get_my_profile(
    current_user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取当前用户的个人资料（身份卡）"""
    return _db_user_to_profile(current_user)


@router.put("/profile", response_model=TeacherProfile)
async def update_my_profile(
    update_data: TeacherProfileUpdate,
    current_user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新当前用户的个人资料"""
    # 更新非空字段
    if update_data.display_name is not None:
        current_user.display_name = update_data.display_name
    if update_data.gender is not None:
        current_user.gender = update_data.gender
    if update_data.age is not None:
        current_user.age = update_data.age
    if update_data.grade_levels is not None:
        current_user.grade_levels = update_data.grade_levels
    if update_data.subjects is not None:
        current_user.subjects = update_data.subjects
    if update_data.teaching_style is not None:
        current_user.teaching_style = update_data.teaching_style
    if update_data.bio is not None:
        current_user.bio = update_data.bio
    if update_data.avatar_url is not None:
        current_user.avatar_url = update_data.avatar_url
    if update_data.phone is not None:
        current_user.phone = update_data.phone
    if update_data.school is not None:
        current_user.school = update_data.school
    if update_data.department is not None:
        current_user.department = update_data.department
    if update_data.teaching_experience is not None:
        current_user.teaching_experience = update_data.teaching_experience
    if update_data.certifications is not None:
        current_user.certifications = update_data.certifications

    db.add(current_user)
    await db.commit()
    await db.refresh(current_user)

    logger.info(f"用户资料已更新: {current_user.username}")
    return _db_user_to_profile(current_user)


@router.get("/{user_id}/profile", response_model=TeacherProfile)
async def get_user_profile(
    user_id: str,
    db: AsyncSession = Depends(get_db),
):
    """获取指定用户的公开资料"""
    result = await db.execute(
        select(DBUser).where(DBUser.id == user_id)
    )
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    return _db_user_to_profile(user)


@router.get("/public/card", response_model=TeacherProfile)
async def get_public_profile_card(
    current_user: DBUser = Depends(get_current_user),
):
    """获取用户个人资料卡（用于左下角显示）"""
    return _db_user_to_profile(current_user)


@router.post("/profile/complete-setup")
async def complete_setup(
    update_data: TeacherProfileUpdate,
    current_user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """完成用户初始设置（首次登录特性）"""
    # 确保至少填写基本信息
    if not update_data.display_name and not update_data.subjects:
        raise HTTPException(
            status_code=400,
            detail="请至少填写显示名称和教授学科"
        )

    # 更新用户信息
    if update_data.display_name:
        current_user.display_name = update_data.display_name
    if update_data.gender:
        current_user.gender = update_data.gender
    if update_data.age:
        current_user.age = update_data.age
    if update_data.grade_levels:
        current_user.grade_levels = update_data.grade_levels
    if update_data.subjects:
        current_user.subjects = update_data.subjects
    if update_data.teaching_style:
        current_user.teaching_style = update_data.teaching_style
    if update_data.school:
        current_user.school = update_data.school

    db.add(current_user)
    await db.commit()
    await db.refresh(current_user)

    logger.info(f"用户完成初始设置: {current_user.username}")
    return {
        "success": True,
        "message": "初始设置完成",
        "profile": _db_user_to_profile(current_user)
    }
