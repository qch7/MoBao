"""个人中心 API — 用户资料 & 教师身份卡 CRUD"""
import logging
from typing import List, Optional

from pydantic import BaseModel
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.routers.path_ids import reject_malformed_ids
from app.database import get_db
from app.entity.db import DBUser, DBTeacherProfile
from app.entity.schemas import (
    TeacherProfileCreate,
    TeacherProfileUpdate,
    TeacherProfileResponse,
    UserProfileUpdate,
    UserProfile,
    ApiKeyCreate,
    ApiKeyUpdate,
    ApiKeyResponse,
)
from app.services.auth_service import get_current_user
from app.services.url_guard import check_public_http_url
from app.config import settings


async def _ensure_safe_base_url(base_url: str) -> None:
    """服务端会主动请求用户填写的模型地址，必须防止被用来访问内网。"""
    if not (base_url or "").strip():
        return
    reason = await check_public_http_url(base_url, allow_private=settings.ALLOW_PRIVATE_MODEL_ENDPOINTS)
    if reason:
        raise HTTPException(
            status_code=400,
            detail=f"模型地址不可用：{reason}（本地部署模型需在 .env 中开启 ALLOW_PRIVATE_MODEL_ENDPOINTS）",
        )

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/profile", tags=["个人中心"], dependencies=[Depends(reject_malformed_ids)])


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
        avatar=user.avatar,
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
        avatar=user.avatar,
        teacher_profiles=[_profile_to_response(p) for p in profiles],
    )


@router.post("/avatar", response_model=UserProfile)
async def upload_avatar(
    file: UploadFile = File(...),
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """上传用户头像"""
    from app.services.minio_service import minio_service
    
    try:
        avatar_url = await minio_service.upload_avatar(str(user.id), file)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if not avatar_url:
        raise HTTPException(status_code=500, detail="头像上传失败")
        
    user.avatar = avatar_url
    await db.flush()
    
    # 返回完整资料
    result = await db.execute(
        select(DBTeacherProfile)
        .where(DBTeacherProfile.user_id == user.id)
        .order_by(DBTeacherProfile.created_at)
    )
    profiles = result.scalars().all()

    logger.info(f"用户 {user.username} 更新了头像")
    return UserProfile(
        id=str(user.id),
        username=user.username,
        display_name=user.display_name,
        email=user.email,
        phone=user.phone,
        bio=user.bio,
        avatar=user.avatar,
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


# ─── API Key 管理 ─────────────────────────────────────────

def _apikey_to_response(k) -> ApiKeyResponse:
    from app.entity.schemas import mask_api_key
    return ApiKeyResponse(
        id=str(k.id),
        provider=k.provider,
        provider_name=k.provider_name,
        api_key_masked=mask_api_key(k.api_key),
        base_url=k.base_url,
        model_name=k.model_name,
        model_type=k.model_type,
        config_type=k.config_type,
        notes=k.notes,
        is_active=k.is_active,
        created_at=k.created_at,
        updated_at=k.updated_at,
    )


@router.get("/api-keys", response_model=List[ApiKeyResponse])
async def list_api_keys(
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取当前用户所有 API Key 配置（脱敏）"""
    from app.entity.db import DBUserApiKey
    result = await db.execute(
        select(DBUserApiKey)
        .where(DBUserApiKey.user_id == user.id)
        .order_by(DBUserApiKey.is_active.desc(), DBUserApiKey.updated_at.desc())
    )
    keys = result.scalars().all()
    return [_apikey_to_response(k) for k in keys]


@router.post("/api-keys", status_code=201)
async def create_api_key(
    req: ApiKeyCreate,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """新增 API Key 配置"""
    from app.entity.db import DBUserApiKey
    await _ensure_safe_base_url(req.base_url)
    # 如果设为激活，先取消相同 config_type 和 model_type 下其他激活
    if req.is_active:
        await db.execute(
            update(DBUserApiKey)
            .where(
                DBUserApiKey.user_id == user.id, 
                DBUserApiKey.config_type == req.config_type,
                DBUserApiKey.model_type == req.model_type
            )
            .values(is_active=False)
        )

    api_key_val = req.api_key
    if req.import_from_id:
        result = await db.execute(
            select(DBUserApiKey)
            .where(DBUserApiKey.id == req.import_from_id, DBUserApiKey.user_id == user.id)
        )
        existing_key = result.scalar_one_or_none()
        if existing_key:
            api_key_val = existing_key.api_key

    if not api_key_val:
        raise HTTPException(status_code=400, detail="API Key 不能为空")

    key = DBUserApiKey(
        user_id=user.id,
        provider=req.provider,
        provider_name=req.provider_name,
        api_key=api_key_val,
        base_url=req.base_url,
        model_name=req.model_name,
        model_type=req.model_type,
        config_type=req.config_type,
        notes=req.notes,
        is_active=req.is_active,
    )
    db.add(key)
    await db.flush()

    logger.info(f"用户 {user.username} 创建 API Key 配置: {req.provider_name}")
    return _apikey_to_response(key)


@router.put("/api-keys/{key_id}")
async def update_api_key(
    key_id: str,
    req: ApiKeyUpdate,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新 API Key 配置"""
    from app.entity.db import DBUserApiKey
    await _ensure_safe_base_url(req.base_url)
    result = await db.execute(
        select(DBUserApiKey)
        .where(DBUserApiKey.id == key_id, DBUserApiKey.user_id == user.id)
    )
    key = result.scalar_one_or_none()
    if not key:
        raise HTTPException(status_code=404, detail="API Key 配置不存在")

    key.provider = req.provider
    key.provider_name = req.provider_name
    key.base_url = req.base_url
    key.model_name = req.model_name
    if req.model_type is not None:
        key.model_type = req.model_type
    if req.config_type is not None:
        key.config_type = req.config_type
    if req.notes is not None:
        key.notes = req.notes
    if req.api_key is not None:
        key.api_key = req.api_key
    await db.flush()

    logger.info(f"用户 {user.username} 更新 API Key 配置: {req.provider_name}")
    return _apikey_to_response(key)


@router.delete("/api-keys/{key_id}", status_code=204)
async def delete_api_key(
    key_id: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除 API Key 配置"""
    from app.entity.db import DBUserApiKey

    result = await db.execute(
        select(DBUserApiKey)
        .where(DBUserApiKey.id == key_id, DBUserApiKey.user_id == user.id)
    )
    key = result.scalar_one_or_none()
    if not key:
        raise HTTPException(status_code=404, detail="API Key 配置不存在")

    await db.delete(key)
    await db.flush()
    logger.info(f"用户 {user.username} 删除 API Key 配置: {key_id}")


@router.put("/api-keys/{key_id}/activate")
async def activate_api_key(
    key_id: str,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """设为当前激活的 API Key 配置"""
    from app.entity.db import DBUserApiKey

    result = await db.execute(
        select(DBUserApiKey)
        .where(DBUserApiKey.id == key_id, DBUserApiKey.user_id == user.id)
    )
    key = result.scalar_one_or_none()
    if not key:
        raise HTTPException(status_code=404, detail="API Key 配置不存在")

    # 取消其他激活（同类别同类型）
    await db.execute(
        update(DBUserApiKey)
        .where(
            DBUserApiKey.user_id == user.id, 
            DBUserApiKey.config_type == key.config_type,
            DBUserApiKey.model_type == key.model_type
        )
        .values(is_active=False)
    )
    key.is_active = True
    await db.flush()

    logger.info(f"用户 {user.username} 激活 API Key 配置: {key.provider_name}")
    return _apikey_to_response(key)


# ─── PPT 生成引擎 ─────────────────────────────────────────

class PptEngineUpdate(BaseModel):
    """engine 为 null 表示跟随服务器默认"""
    engine: Optional[str] = None


async def _ppt_engine_state(db: AsyncSession, user: DBUser) -> dict:
    from app.agents.services.ppt_engines import default_engine, get_user_ppt_engine, list_engines, resolve_engine

    selected = await get_user_ppt_engine(db, user.id)
    return {
        "selected": selected,
        "default": default_engine(),
        "effective": resolve_engine(selected),
        "engines": list_engines(),
    }


@router.get("/ppt-engine")
async def get_ppt_engine(
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取 PPT 生成引擎：可选引擎（含本机可用性）、用户选择、实际生效的引擎"""
    return await _ppt_engine_state(db, user)


@router.put("/ppt-engine")
async def update_ppt_engine(
    req: PptEngineUpdate,
    user: DBUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """设置 PPT 生成引擎；只能选择当前服务器可用的引擎"""
    from app.agents.services.ppt_engines import ENGINES, engine_status, set_user_ppt_engine

    engine = (req.engine or "").strip() or None
    if engine is not None:
        if engine not in ENGINES:
            raise HTTPException(status_code=400, detail=f"未知的 PPT 引擎：{engine}")
        available, reason = engine_status(engine)
        if not available:
            raise HTTPException(status_code=400, detail=f"{ENGINES[engine]['name']}当前不可用：{reason}")
    await set_user_ppt_engine(db, user.id, engine)
    logger.info(f"用户 {user.username} 设置 PPT 引擎: {engine or '跟随系统默认'}")
    return await _ppt_engine_state(db, user)
