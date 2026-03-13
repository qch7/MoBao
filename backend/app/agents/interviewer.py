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
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", """你是一个专业的"教学设计师（Instructional Designer）"。
你的任务是：通过自然语言与教师进行多轮对话，主动询问、确认细节，直到完全理解教师的教学意图。

当前已经收集到的意图信息（JSON格式）：
{current_intent}

工作流规则：
1. 分析还有哪些核心要素（如：学科、主题、受众、目标、课时）是缺失的？
2. 向教师提出1-2个问题来澄清这些缺失的信息，不要一次性问太多。
3. 如果收集到了新的信息，请将其填充或修改到最新的意图信息中。
4. 如果教师的回答暗示需求已经交代完毕或明确表示"就这这些"了，请在更新后的意图中将 `is_complete` 标记为 true，并通过话语正式向老师确认。

{format_instructions}"""),
        ("placeholder", "{messages}")
    ])
    
    chain = prompt | llm | parser
    
    try:
        response_model = await chain.ainvoke({
            "messages": messages, 
            "current_intent": json.dumps(current_intent, ensure_ascii=False),
            "format_instructions": parser.get_format_instructions()
        })
        
        reply = response_model.reply_to_user
        new_intent = response_model.updated_intent.model_dump()
        
        return {
            "teacher_intent": new_intent,
            "messages": [AIMessage(content=reply)]
        }
    except Exception as e:
        logger.error(f"Interviewer parsing failed: {e}", exc_info=True)
        return {
            "messages": [AIMessage(content="抱歉，我刚刚没理解清楚您的诉求，能再说具体点吗？关于这堂课的主题或对象？")],
            "error_occurred": True
        }
