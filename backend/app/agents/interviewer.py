import json
import logging
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.messages import AIMessage
from pydantic import BaseModel, Field

from app.agents.state import SystemState
from app.models.schemas import TeachingIntent

logger = logging.getLogger(__name__)


class InterviewerOutput(BaseModel):
    """访谈节点的结构化输出"""
    reply_to_user: str = Field(description="回复给教师的自然语言话术，可以是提问、确认、或总结等。")
    updated_intent: TeachingIntent = Field(description="根据当前对话历史和最新输入，更新后的完整教学意图结构。")


async def interviewer_node(state: SystemState) -> dict:
    """
    访谈/需求澄清 Agent：与教师多轮对话，提取并确认教学意图
    """
    messages = state.get("messages", [])
    current_intent = state.get("teacher_intent", {})
    rag_context = state.get("rag_context", "")
    
    parser = PydanticOutputParser(pydantic_object=InterviewerOutput)
    
    llm_configs = state.get("llm_configs", {})
    llm_config = llm_configs.get("interviewer") or llm_configs.get("default") or {}
    from app.config import settings
    llm = ChatOpenAI(
        temperature=settings.LLM_TEMPERATURE,
        model_name=llm_config.get("model", settings.LLM_MODEL),
        api_key=llm_config.get("api_key", settings.LLM_API_KEY),
        base_url=llm_config.get("base_url", settings.LLM_BASE_URL),
    )
    
    # 构建参考资料提示
    rag_hint = ""
    if rag_context:
        rag_hint = f"""

以下是系统已经从用户上传的文件或知识库中提取的参考资料，你可以基于这些内容来回答用户的问题或辅助教学设计：
--- 参考资料开始 ---
{rag_context}
--- 参考资料结束 ---"""

    prompt = ChatPromptTemplate.from_messages([
        ("system", """你是一个专业的"教学设计师（Instructional Designer）"。
你的任务是：通过自然语言与教师进行多轮对话，主动询问、确认细节，直到完全理解教师的教学意图。

当前已经收集到的意图信息（JSON格式）：
{current_intent}
""" + rag_hint + """
工作流规则：
1. 如果用户询问了上传文件的内容，请基于上方的参考资料如实回答。
2. 分析还有哪些核心要素（如：学科、主题、受众、目标、课时）是缺失的？
3. 向教师提出1-2个问题来澄清这些缺失的信息，不要一次性问太多。
4. 如果收集到了新的信息，请将其填充或修改到最新的意图信息中。
5. 如果教师的回答暗示需求已经交代完毕或明确表示"就这这些"了，请在更新后的意图中将 `is_complete` 标记为 true，并通过话语正式向老师确认。

【重要】你必须严格按照以下JSON格式返回，不要输出任何JSON之外的文字：
{format_instructions}"""),
        ("placeholder", "{messages}")
    ])
    
    # 拆分执行：先调 LLM，再尝试解析，解析失败时用原始回复兜底
    prompt_chain = prompt | llm
    
    try:
        raw_response = await prompt_chain.ainvoke({
            "messages": messages, 
            "current_intent": json.dumps(current_intent, ensure_ascii=False),
            "format_instructions": parser.get_format_instructions()
        })
        raw_text = raw_response.content
    except Exception as e:
        logger.error(f"Interviewer LLM call failed: {e}", exc_info=True)
        return {
            "messages": [AIMessage(content="抱歉，我刚刚没理解清楚您的诉求，能再说具体点吗？关于这堂课的主题或对象？")],
            "error_occurred": True
        }
    
    # 尝试解析 JSON 结构化输出
    try:
        response_model = parser.parse(raw_text)
        reply = response_model.reply_to_user
        new_intent = response_model.updated_intent.model_dump()
        
        return {
            "teacher_intent": new_intent,
            "messages": [AIMessage(content=reply)]
        }
    except Exception as e:
        # JSON 解析失败，但 LLM 回复内容本身通常是有效的自然语言
        logger.warning(f"Interviewer JSON parse failed, using raw LLM output as reply: {raw_text[:100]}...")
        return {
            "teacher_intent": current_intent,  # 保持意图不变
            "messages": [AIMessage(content=raw_text)]
        }

