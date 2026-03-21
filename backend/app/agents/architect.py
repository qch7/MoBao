import json
import logging
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.messages import AIMessage
from pydantic import BaseModel, Field
from typing import List

from app.agents.state import SystemState

logger = logging.getLogger(__name__)


class SlideBlueprint(BaseModel):
    """单页大纲设计"""
    page_title: str = Field(description="页面/环节 标题")
    points: List[str] = Field(description="核心知识点或活动说明")
    media_requirements: str = Field(default="", description="媒介要求，如：插图、视频、互动组件等")


class ArchitectOutput(BaseModel):
    """课件架构师输出的大纲总蓝图"""
    title: str = Field(description="课件标题")
    structure: List[SlideBlueprint] = Field(description="页面结构数组")
    requirements: str = Field(description="全局特殊要求或备注")


async def architect_node(state: SystemState) -> dict:
    """
    大纲/指令集设计 Agent：融合意图与素材，输出 Blueprint，供下游生成器使用
    """
    intent = state.get("teacher_intent", {})
    rag_context = state.get("rag_context", "")
    
    parser = PydanticOutputParser(pydantic_object=ArchitectOutput)
    
    llm_configs = state.get("llm_configs", {})
    llm_config = llm_configs.get("architect") or llm_configs.get("default") or {}
    from app.config import settings
    llm = ChatOpenAI(
        temperature=settings.LLM_TEMPERATURE,
        model_name=llm_config.get("model", settings.LLM_MODEL),
        api_key=llm_config.get("api_key", settings.LLM_API_KEY),
        base_url=llm_config.get("base_url", settings.LLM_BASE_URL),
    )
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", """你是一位资深的"课件架构师"。
你的任务是：根据以下"教师教学意图"和"外部参考资料（若有）"，设计一份结构完整、逻辑清晰的课件构建蓝图（Blueprint）。

【教师教学意图】
{intent}

【知识库/参考资料内容】
{rag_context}

请综合评估并输出一份 JSON 格式的大纲设计。这份大纲不仅用于PPT，也是全模态（如教案、游戏）生成的基石。应包含各个页面/阶段的核心内容与多媒体诉求。

{format_instructions}"""),
        ("user", "请开始设计教学蓝图。")
    ])
    
    chain = prompt | llm | parser
    
    try:
        response_model = await chain.ainvoke({
            "intent": json.dumps(intent, ensure_ascii=False),
            "rag_context": rag_context,
            "format_instructions": parser.get_format_instructions()
        })
        
        blueprint_data = response_model.model_dump()
        
        # 组装详细的 Markdown 大纲，展示给用户审阅
        title = blueprint_data.get('title', '未命名大纲')
        structure = blueprint_data.get('structure', [])
        requirements = blueprint_data.get('requirements', '')
        
        md_content = f"### 教学蓝图「{title}」设计完成（共 {len(structure)} 个环节）\n\n"
        
        for i, slide in enumerate(structure, 1):
            md_content += f"**{i}. {slide.get('page_title', '新建页面')}**\n"
            for point in slide.get('points', []):
                md_content += f"- {point}\n"
            if slide.get('media_requirements'):
                md_content += f"- *媒介要求*: {slide.get('media_requirements')}\n"
            md_content += "\n"
            
        if requirements:
            md_content += f"**📌 全局要求/备注**：\n{requirements}\n\n"
            
        md_content += "---\n🧐 **请您审阅大纲**：\n- 如果确认无误，请回复“**开始生成**”或点击生成按钮；\n- 如有修改意见（例如：增删某个章节，或重点讲解某个知识点），请直接告诉我！"

        return {
            "blueprint": blueprint_data,
            "messages": [AIMessage(content=md_content)],
            "current_stage": "designing",
            "plan_steps": ["整理需求", "产出教学蓝图", "等待老师确认"],
            "next_best_action": "请老师确认蓝图，确认后即可进入生成。",
            "user_confirmation_required": True,
        }
    except Exception as e:
        logger.error(f"Architect node failed: {e}", exc_info=True)
        return {
            "blueprint": {},
            "error_occurred": True,
            "messages": [AIMessage(content="抱歉，课件大纲设计时遇到了问题，请稍后重试。")]
        }
