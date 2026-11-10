"""对话检索范围持久化，课件任务使用同一范围的快照。"""
from fastapi import HTTPException
from sqlalchemy import select

from app.entity.db import DBPersonalLibrary


async def save_knowledge_selection(db, session, request, user_id):
    library_id = request.library_id if request.knowledge_source in ('personal', 'all') else None
    if library_id:
        owned = await db.scalar(select(DBPersonalLibrary.id).where(
            DBPersonalLibrary.id == library_id, DBPersonalLibrary.user_id == user_id,
        ))
        if owned is None:
            raise HTTPException(status_code=404, detail='知识库不存在')
    session.knowledge_source = request.knowledge_source
    session.library_id = library_id


def selection_snapshot(session):
    return {'knowledge_source': session.knowledge_source or 'system',
            'library_id': str(session.library_id) if session.library_id else None}
