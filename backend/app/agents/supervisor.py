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
    next_node: Literal["interviewer", "rag_agent", "architect", "editor", "finish"] = Field(
        description="下一步要流转的节点:\n"
                    "- interviewer: 需要向教师提问澄清需求，或处于闲聊/问诊阶段\n"
                    "- rag_agent: 教师提供了外部资料，需要提取和解析\n"
                    "- architect: 意图基本明确，要求生成大纲/蓝图\n"
                    "- editor: 教师要求修改已生成的课件/大纲\n"
                    "- finish: 任务结束，返回最终结果"
    )
    reasoning: str = Field(description="做出此路由决定的推理过程")


async def supervisor_node(state: SystemState, llm: ChatOpenAI) -> dict:
    """
    主管 Agent：负责评估当前状态并决定下一步操作
    """
    messages = state.get("messages", [])
    current_input = state.get("current_input", "")
    
    parser = PydanticOutputParser(pydantic_object=RouteResponse)
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", """你是一个"多模态AI互动式教学智能体"的主管（Supervisor）。
你需要根据教师当前的输入和整个对话历史，决定下一步的工作流。

你的下属（可路由节点）有：
1. interviewer：负责在缺少必要信息（如教学目标、受众）时向老师发问，澄清需求。
2. rag_agent：当老师提到文件、参考资料时，负责去解析资料。
3. architect：当老师的意图已经足够清晰，或者老师明确要求"生成课件/教案"时，去设计课件大纲。
4. editor：当老师对已生成的课件或大纲提出修改意见时，去执行修改。
5. finish：如果只是普通的寒暄结束，或者暂时没有可以执行的动作，回到用户等待。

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

    return {"_next_route": next_step}
