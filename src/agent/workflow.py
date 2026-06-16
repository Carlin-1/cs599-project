from langgraph.graph import StateGraph, END
from typing import TypedDict
from tools.agents import (
    agent_parse_info,
    agent_day_schedule,
    agent_food_recommend,
    agent_hotel_traffic,
    agent_budget_calc,
    agent_merge_final,
)


class TravelState(TypedDict):
    user_input: str
    history_ctx: str
    intent: str
    info_extract: str
    day_plan: str
    food_plan: str
    hotel_traffic: str
    budget_plan: str
    final_result: str


def build_travel_workflow():
    """构建 LangGraph 并行多智能体工作流"""
    workflow = StateGraph(TravelState)

    # 注册所有节点
    workflow.add_node("parse_agent", agent_parse_info)
    workflow.add_node("schedule_agent", agent_day_schedule)
    workflow.add_node("food_agent", agent_food_recommend)
    workflow.add_node("hotel_traffic_agent", agent_hotel_traffic)
    workflow.add_node("budget_agent", agent_budget_calc)
    workflow.add_node("merge_agent", agent_merge_final)

    # 解析完成后 → 4 个 Agent 并行运行
    workflow.set_entry_point("parse_agent")
    workflow.add_edge("parse_agent", "schedule_agent")
    workflow.add_edge("parse_agent", "food_agent")
    workflow.add_edge("parse_agent", "hotel_traffic_agent")
    workflow.add_edge("parse_agent", "budget_agent")

    # 4 个并行全部完成后 → 汇总
    workflow.add_edge("schedule_agent", "merge_agent")
    workflow.add_edge("food_agent", "merge_agent")
    workflow.add_edge("hotel_traffic_agent", "merge_agent")
    workflow.add_edge("budget_agent", "merge_agent")

    # 汇总完成 → 结束
    workflow.add_edge("merge_agent", END)

    return workflow.compile()


# 编译全局工作流
travel_multi_agent = build_travel_workflow()
