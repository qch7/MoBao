"""
记忆上下文格式化工具
"""
from typing import Any, Dict, Optional


def format_memory_context(memory_context: Optional[Dict[str, Any]]) -> str:
    """
    将记忆上下文格式化为可插入提示词的文本
    
    Args:
        memory_context: 记忆上下文字典
        
    Returns:
        格式化后的文本
    """
    if not memory_context:
        return ""
    
    parts = []
    
    combined_summary = memory_context.get("combined_summary", "")
    if combined_summary:
        parts.append(f"【历史对话摘要】\n{combined_summary}")

    bound_profile = memory_context.get("bound_profile")
    if bound_profile:
        profile_lines = [
            f"姓名/身份卡：{bound_profile.get('name', '')}",
            f"年级：{bound_profile.get('grade', '')}",
            f"学科：{bound_profile.get('subject', '')}",
            f"地区：{bound_profile.get('region', '')}",
        ]
        teaching_styles = bound_profile.get("teaching_styles", []) or []
        if teaching_styles:
            profile_lines.append(f"教学风格：{'、'.join(teaching_styles)}")
        parts.append("【当前会话绑定身份卡】\n" + "\n".join(profile_lines))

    active_memories = memory_context.get("active_memories", [])
    if active_memories:
        active_lines = [f"- {item.get('content', '')}" for item in active_memories]
        parts.append("【用户明确要求记住的信息】\n" + "\n".join(active_lines))

    long_term_profile = memory_context.get("long_term_profile") or {}
    if long_term_profile:
        profile_lines = []
        for section, value in long_term_profile.items():
            if not value:
                continue
            profile_lines.append(f"{section}: {value}")
        if profile_lines:
            parts.append("【长期用户画像】\n" + "\n".join(profile_lines))
    
    messages = memory_context.get("messages", [])
    if messages:
        recent_count = min(5, len(messages))
        recent_messages = messages[-recent_count:] if len(messages) > recent_count else messages
        
        msg_parts = []
        for msg in recent_messages:
            role = msg.get("role", "unknown")
            content = msg.get("content", "")
            role_label = {"user": "老师", "assistant": "助手", "system": "系统"}.get(role, role)
            msg_parts.append(f"{role_label}: {content[:200]}...")
        
        if msg_parts:
            parts.append(f"【最近{recent_count}轮对话摘要】\n" + "\n".join(msg_parts))
    
    if parts:
        return "\n\n--- 记忆上下文 ---\n" + "\n\n".join(parts) + "\n--- 记忆上下文结束 ---\n"
    
    return ""


def get_memory_messages_for_state(memory_context: Optional[Dict[str, Any]]) -> list:
    """
    从记忆上下文中提取消息列表，用于构建 LangChain 消息
    
    Args:
        memory_context: 记忆上下文字典
        
    Returns:
        消息字典列表
    """
    if not memory_context:
        return []
    
    return memory_context.get("messages", [])
