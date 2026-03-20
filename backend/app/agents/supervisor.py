from typing import Literal
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field
from langchain_core.output_parsers import PydanticOutputParser
import logging

from app.agents.state import SystemState

logger = logging.getLogger(__name__)


# 定义路由枚举
class RouteResponse(BaseModel):
    """主管节点的路由决策"""
    next_node: Literal["interviewer", "rag_agent", "architect", "generate", "finish"] = Field(
        description="下一步要流转的节点:\n"
                    "- interviewer: 需要向教师提问澄清需求，或处于闲聊/问诊阶段\n"
                    "- rag_agent: 教师提供了外部资料，需要提取和解析\n"
                    "- architect: 意图基本明确，要求设计大纲/蓝图（注意：此时不直接生成课件）\n"
                    "- generate: 教师确认大纲无误，明确要求开始生成课件（如“开始生成”、“没问题”等确认语境）\n"
                    "- finish: 任务结束，返回最终结果"
    )
    reasoning: str = Field(description="做出此路由决定的推理过程")


async def supervisor_node(state: SystemState) -> dict:
    """
    主管 Agent：负责评估当前状态并决定下一步操作
    """
    messages = state.get("messages", [])
    current_input = state.get("current_input", "")
    file_ids = state.get("file_ids", [])
    rag_context = state.get("rag_context", "")
    blueprint = state.get("blueprint", {})

    # New attachments in the current turn should always be parsed first.
    # rag_agent will clear file_ids after consumption, so this does not loop.
    if file_ids:
        logger.info(
            "Supervisor routing decision: rag_agent (deterministic: current turn has %s file attachments)",
            len(file_ids),
        )
        return {"next_route": "rag_agent"}
    
    parser = PydanticOutputParser(pydantic_object=RouteResponse)
    
    llm_configs = state.get("llm_configs", {})
    llm_config = llm_configs.get("supervisor") or llm_configs.get("default") or {}
    from app.config import settings
    llm = ChatOpenAI(
        temperature=settings.LLM_TEMPERATURE,
        model_name=llm_config.get("model", settings.LLM_MODEL),
        api_key=llm_config.get("api_key", settings.LLM_API_KEY),
        base_url=llm_config.get("base_url", settings.LLM_BASE_URL),
    )

    # 构建状态提示，让 Supervisor 感知已有成果
    state_hints = []
    if file_ids:
        state_hints.append(f"【附件信息】当前用户消息附带了 {len(file_ids)} 个文件附件。如果这些文件尚未被解析，应路由到 rag_agent。")
    if rag_context:
        state_hints.append("【已有参考资料】系统已通过 rag_agent 读取并解析了参考资料，无需再次路由到 rag_agent。应该继续对话或设计大纲。")
    if blueprint:
        state_hints.append(f"【已有蓝图】大纲「{blueprint.get('title', '')}」已设计完成。如果教师确认无误，可路由到 generate；如有修改意见，可路由到 architect 重新设计。")

    state_hint_str = "\n".join(state_hints) if state_hints else ""
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", """你是一个"多模态AI互动式教学智能体"的主管（Supervisor）。
你需要根据教师当前的输入和整个对话历史，决定下一步的工作流。

你的下属（可路由节点）有：
1. interviewer：负责在缺少必要信息（如教学目标、受众）时向老师发问，澄清需求。也负责回答用户的普通问题。
2. rag_agent：当老师**新上传了文件**且尚未被解析时，负责去解析资料。注意：如果资料已经被解析过（见下方状态信息），不要重复路由到此节点。
3. architect：当老师的意图已经足够清晰，或者老师要求"设计课件大纲"时，去设计大纲。注意：此时仅生成大纲供用户审核，不直接生成文件。
4. generate：当老师确认大纲无误，明确要求"开始生成"、或表示"没问题"时，选择此节点以实际开始生成课件。
5. finish：如果只是普通的寒暄结束，或者暂时没有可以执行的动作，回到用户等待。

""" + state_hint_str + """

请思考后选择一个最合适的节点。

{format_instructions}"""),
        ("placeholder", "{messages}"),
        ("user", "最新输入: {current_input}")
    ])
    
    chain = prompt | llm | parser
    
    try:
        decision = await chain.ainvoke({
            "messages": messages, 
            "current_input": current_input,
            "format_instructions": parser.get_format_instructions()
        })
        next_step = decision.next_node
        logger.info(f"Supervisor routing decision: {next_step} (reasoning: {decision.reasoning})")
    except Exception as e:
        logger.error(f"Supervisor routing failed: {e}", exc_info=True)
        next_step = "interviewer"

    return {"next_route": next_step}
            updates["final_reply"] = decision.final_reply
    else:
        updates["next_route"] = decision.target_agent

    return updates
