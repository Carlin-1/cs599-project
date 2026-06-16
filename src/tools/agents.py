import re
import logging
from harness.llm import call_qwen
from harness.observability import tracer
from tools.function_tools import call_tool, extract_city, get_tool_descriptions

logger = logging.getLogger("travel_agent")
TOOL_DESC = get_tool_descriptions()


@tracer.trace("意图路由")
def agent_route_intent(state):
    """根据用户当前输入和历史对话，判断意图属于哪一类"""
    has_history = bool(state.get("history_ctx", "").strip())
    history_hint = f"\n历史对话摘要（最近）：\n{state['history_ctx'][-800:]}" if has_history else ""

    prompt = f"""你是一个意图分类器。根据用户当前输入和历史对话，判断用户意图属于哪一类：

- new_plan：用户要规划一次全新的旅行（如"帮我规划成都3天游"、"我想去北京"）
- modify_plan：用户想修改或调整已有的旅行计划（如"第二天换成大熊猫基地"、"预算加1000"、"换个酒店"）
- follow_up：用户在问一个简单的旅行相关问题，不需要生成或修改完整计划（如"北京有什么特产"、"成都几月去最好"）

历史对话：{"有" if has_history else "无"}{history_hint}

用户当前输入：{state['user_input']}

只输出一个词：new_plan 或 modify_plan 或 follow_up"""

    result = call_qwen(prompt).strip().lower()
    for keyword in ("new_plan", "modify_plan", "follow_up"):
        if keyword in result:
            return {"intent": keyword}
    return {"intent": "modify_plan" if has_history else "new_plan"}


@tracer.trace("需求解析")
def agent_parse_info(state):
    has_history = bool(state.get("history_ctx", "").strip())
    history_section = ""
    if has_history:
        history_section = f"""
重要：结合以下历史对话中已提取的需求信息，与用户当前输入合并，输出完整的结构化需求。
如果用户只修改了部分内容，保留历史中未修改的部分。

历史对话上下文：
{state['history_ctx'][-1500:]}"""

    prompt = f"""
你是【需求解析智能体】，从用户的旅行需求中提取结构化信息：
出发城市、目的地、游玩天数、人均预算、旅行风格（美食/网红/自然/人文/小众）

可用工具：
{TOOL_DESC}
{history_section}

用户描述：{state['user_input']}

只输出完整的结构化信息，不要多余废话。"""
    result = call_qwen(prompt)
    return {"info_extract": result}


@tracer.trace("行程规划")
def agent_day_schedule(state):
    info = state["info_extract"]
    city = extract_city(info)

    # 调用工具获取辅助信息（Function Calling）
    tool_context = ""
    if city:
        weather = call_tool("get_weather", city=city)
        attractions = call_tool("search_attractions", city=city)
        tool_context = f"\n\n工具调用结果：\n- 天气：{weather}\n- 热门景点：{attractions}"

    prompt = f"""
你是【行程规划智能体】，按天生成上午/下午/晚上安排。

可用工具：
{TOOL_DESC}

历史上下文：{state['history_ctx']}

需求：{state['info_extract']}{tool_context}
"""
    return {"day_plan": call_qwen(prompt)}


@tracer.trace("美食推荐")
def agent_food_recommend(state):
    prompt = f"""
你是【美食推荐智能体】，推荐当地必吃美食、小吃、店铺。

可用工具：
{TOOL_DESC}

历史上下文：{state['history_ctx']}

需求：{state['info_extract']}
"""
    return {"food_plan": call_qwen(prompt)}


@tracer.trace("住宿交通")
def agent_hotel_traffic(state):
    prompt = f"""
你是【住宿交通智能体】，推荐住宿区域+往返/市内交通。

可用工具：
{TOOL_DESC}

历史上下文：{state['history_ctx']}

需求：{state['info_extract']}
"""
    return {"hotel_traffic": call_qwen(prompt)}


@tracer.trace("预算核算")
def agent_budget_calc(state):
    info = state["info_extract"]

    # 尝试从解析结果中提取天数
    days = 3
    day_match = re.search(r'(\d+)\s*[天日]', info)
    if day_match:
        days = int(day_match.group(1))

    # 调用预算计算工具（Function Calling）
    budget_ref = call_tool("calculate_budget", days=days)

    prompt = f"""
你是【预算智能体】，拆分住宿/餐饮/门票/交通预算。

可用工具：
{TOOL_DESC}

历史上下文：{state['history_ctx']}

需求：{state['info_extract']}

参考预算工具计算结果：
{budget_ref}
"""
    return {"budget_plan": call_qwen(prompt)}


@tracer.trace("汇总整合")
def agent_merge_final(state):
    prompt = f"""
你是【汇总智能体】，整合为完整旅行攻略。

历史上下文：{state['history_ctx']}

1.需求解析：{state['info_extract']}
2.每日行程：{state['day_plan']}
3.美食推荐：{state['food_plan']}
4.住宿交通：{state['hotel_traffic']}
5.预算明细：{state['budget_plan']}
"""
    return {"final_result": call_qwen(prompt)}


@tracer.trace("计划修改")
def agent_modify_plan(state):
    """基于已有旅行计划，根据用户要求增量修改"""
    prompt = f"""你是一个旅行计划修改助手。

用户之前已经生成了如下旅行计划（完整内容）：
{state['history_ctx'][-3000:]}

用户现在要求修改：
{state['user_input']}

请你根据用户的修改要求，在原有计划基础上进行调整，输出修改后的完整旅行攻略。
要求：
1. 保留用户未要求修改的部分
2. 只修改用户明确提到的内容
3. 输出格式与原计划保持一致
4. 输出完整的修改后计划（不是只输出修改部分）"""

    result = call_qwen(prompt)
    return {"final_result": result}


@tracer.trace("问答回复")
def agent_follow_up(state):
    """回答用户的旅行相关追问"""
    prompt = f"""你是一个旅行顾问助手，回答用户关于旅行的问题。

历史对话上下文：
{state['history_ctx'][-1000:]}

用户问题：{state['user_input']}

请简洁专业地回答用户的问题。如果与之前的旅行计划有关，请结合上下文作答。"""

    result = call_qwen(prompt)
    return {"final_result": result}
