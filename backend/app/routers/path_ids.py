"""路径编号校验：格式错误的编号按“不存在”处理，不会带着非法 UUID 进入数据库查询。"""
import uuid

from fastapi import HTTPException, Request


async def reject_malformed_ids(request: Request) -> None:
    for name, value in request.path_params.items():
        if name.endswith("_id"):
            try:
                uuid.UUID(str(value))
            except ValueError:
                raise HTTPException(status_code=404, detail="资源不存在")
