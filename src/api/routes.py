from flask import Blueprint, render_template, request, jsonify, stream_with_context, Response
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor, as_completed
import uuid
import requests
import json
import sqlite3
import logging
from tools.agents import (
    agent_route_intent, agent_parse_info, agent_day_schedule, agent_food_recommend,
    agent_hotel_traffic, agent_budget_calc, agent_merge_final,
    agent_modify_plan, agent_follow_up,
)
from config import THINK_SEP, API_KEY, API_URL, MODEL, DB_PATH, INPUT_MAX_LENGTH
from harness.observability import tracer

logger = logging.getLogger("travel_agent")
api = Blueprint("api", __name__)


# ===================== SQLite 数据库工具 =====================
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def db_connection():
    """数据库连接上下文管理器，确保连接总是被关闭"""
    conn = get_db()
    try:
        yield conn
    finally:
        conn.close()


def init_db():
    with db_connection() as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS sessions
                     (id TEXT PRIMARY KEY, name TEXT, history TEXT)''')
        conn.commit()


init_db()


def _sse(text):
    """将多行文本转义为 SSE 单行 data（前端用 \\n → 换行还原）"""
    return text.replace('\n', '\\n')


# ===================== 统一错误响应 =====================
def error_response(message, status_code=400):
    """统一错误响应格式"""
    return jsonify({"error": message}), status_code


# ===================== 页面路由 =====================
@api.route('/')
def index():
    return render_template('index.html')


# ===================== 会话管理 API =====================
@api.route('/create_session', methods=['POST'])
def create_session():
    session_id = str(uuid.uuid4())
    name = "新会话"
    with db_connection() as conn:
        conn.execute("INSERT INTO sessions (id, name, history) VALUES (?, ?, ?)",
                     (session_id, name, "[]"))
        conn.commit()
    logger.info(f"Session created: {session_id}")
    return jsonify({"session_id": session_id})


@api.route('/get_sessions', methods=['GET'])
def get_sessions():
    with db_connection() as conn:
        rows = conn.execute("SELECT id, name FROM sessions").fetchall()
    return jsonify({"sessions": [{"id": r["id"], "name": r["name"]} for r in rows]})


@api.route('/get_session_history/<session_id>', methods=['GET'])
def get_session_history(session_id):
    with db_connection() as conn:
        r = conn.execute("SELECT name, history FROM sessions WHERE id=?", (session_id,)).fetchone()
    if not r:
        return error_response("会话不存在", 404)
    return jsonify({"history": json.loads(r["history"]), "name": r["name"]})


@api.route('/rename_session', methods=['POST'])
def rename_session():
    d = request.get_json(silent=True)
    if not d or "session_id" not in d or "new_name" not in d:
        return error_response("缺少必要参数：session_id 或 new_name")
    new_name = d["new_name"].strip()[:50]  # 限制名称长度
    if not new_name:
        return error_response("会话名称不能为空")
    with db_connection() as conn:
        conn.execute("UPDATE sessions SET name=? WHERE id=?", (new_name, d["session_id"]))
        conn.commit()
    return jsonify({"success": True})


@api.route('/delete_session/<session_id>', methods=['DELETE'])
def delete_session(session_id):
    with db_connection() as conn:
        conn.execute("DELETE FROM sessions WHERE id=?", (session_id,))
        conn.commit()
    return jsonify({"success": True})


# ===================== 会话自动重命名 =====================
def auto_rename_session(session_id, text):
    try:
        prompt = f"生成不超过12字的旅行标题，直接输出：{text}"
        headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}
        payload = {"model": MODEL, "messages": [{"role": "user", "content": prompt}], "temperature": 0.3}
        resp = requests.post(API_URL, headers=headers, json=payload, timeout=10)
        name = resp.json()["choices"][0]["message"]["content"].strip().strip('"\'')
        if name:
            with db_connection() as conn:
                conn.execute("UPDATE sessions SET name=? WHERE id=?", (name, session_id))
                conn.commit()
    except Exception:
        pass


# ===================== 可观测性 API =====================
@api.route('/traces', methods=['GET'])
def get_traces():
    """获取最近一次请求的 Agent 追踪信息"""
    return jsonify(tracer.get_summary())


# ===================== 流式旅行规划接口 =====================
@api.route('/get_plan', methods=['POST'])
def get_plan():
    data = request.get_json(silent=True)
    if not data:
        return error_response("请求体不是合法 JSON")

    user_input = data.get("content", "").strip()
    session_id = data.get("session_id", "").strip()

    # 输入校验
    if not user_input:
        return error_response("请输入旅行需求")
    if len(user_input) > INPUT_MAX_LENGTH:
        return error_response(f"输入过长，最多 {INPUT_MAX_LENGTH} 字")
    if not session_id:
        return error_response("缺少会话 ID")

    logger.info(f"New plan request: session={session_id}, input={user_input[:50]}...")
    tracer.reset()

    # 自动重命名会话
    auto_rename_session(session_id, user_input)

    # 加载上下文记忆
    with db_connection() as conn:
        r = conn.execute("SELECT history FROM sessions WHERE id=?", (session_id,)).fetchone()
    if not r:
        return error_response("会话不存在", 404)
    history = json.loads(r["history"])

    history_ctx = ""
    for item in history:
        role = "用户" if item["type"] == "user" else "AI"
        pure_content = item["content"].split(THINK_SEP)[-1] if THINK_SEP in item["content"] else item["content"]
        history_ctx += f"{role}：{pure_content}\n"

    def generate():
        state = {
            "user_input": user_input, "history_ctx": history_ctx,
            "intent": "", "info_extract": "", "day_plan": "", "food_plan": "",
            "hotel_traffic": "", "budget_plan": "", "final_result": "",
        }
        think_content = []
        save_data = None

        try:
            # ---- 意图路由 ----
            yield "data: 🧠 正在理解你的意图...\n\n"
            state.update(agent_route_intent(state))
            intent = state["intent"]
            logger.info(f"Intent classified: {intent}")

            if intent == "new_plan":
                # ===== 新请求：走完整 6-agent 流水线 =====
                yield "data: 🧠 正在分析你的旅行需求...\n\n"
                state.update(agent_parse_info(state))
                think_content.append(f"🧠 旅行需求分析：\n{state['info_extract']}")
                yield f"data: {_sse(state['info_extract'])}\n\n"

                yield "data: ⚡ 并行生成行程/美食/住宿/预算...\n\n"

                agent_tasks = {
                    'day_plan': (agent_day_schedule, '🗓️ 每日行程：'),
                    'food_plan': (agent_food_recommend, '🍜 美食推荐：'),
                    'hotel_traffic': (agent_hotel_traffic, '🏨 住宿交通：'),
                    'budget_plan': (agent_budget_calc, '💰 预算核算：'),
                }

                with ThreadPoolExecutor(max_workers=4) as pool:
                    futures = {
                        pool.submit(fn, state): (key, label)
                        for key, (fn, label) in agent_tasks.items()
                    }
                    for future in as_completed(futures):
                        key, label = futures[future]
                        result = future.result()
                        state.update(result)
                        content = result[key]
                        think_content.append(f"\n{label}{content}")
                        yield f"data: {_sse(label + content)}\n\n"

                yield "data: ✨ 正在整合完整旅行攻略...\n\n"
                state.update(agent_merge_final(state))

                final_think = "\n".join(think_content)
                final_result = state["final_result"]
                save_data = f"{final_think}{THINK_SEP}{final_result}"

                yield f"data: final|||{_sse(final_result)}\n\n"

            elif intent == "modify_plan":
                # ===== 修改已有计划：1 次 LLM 调用 =====
                yield "data: 📝 正在根据你的要求修改旅行计划...\n\n"
                state.update(agent_modify_plan(state))

                think_content.append(f"📝 计划修改：用户要求 - {user_input}")
                final_result = state["final_result"]
                think_str = "\n".join(think_content)
                save_data = f"{think_str}{THINK_SEP}{final_result}"
                yield f"data: final|||{_sse(final_result)}\n\n"

            else:  # follow_up
                # ===== 简单问答：1 次 LLM 调用 =====
                yield "data: 💬 正在回答你的问题...\n\n"
                state.update(agent_follow_up(state))

                think_content.append("💬 问答回复")
                final_result = state["final_result"]
                think_str = "\n".join(think_content)
                save_data = f"{think_str}{THINK_SEP}{final_result}"
                yield f"data: final|||{_sse(final_result)}\n\n"

        except Exception as e:
            logger.error(f"Plan generation failed: {e}", exc_info=True)
            yield f"data: ⚠️ 生成过程中出现异常：{str(e)}\n\n"
            yield "data: final|||抱歉，旅行攻略生成失败，请稍后重试。\n\n"
            return

        # 保存聊天记录（仅在生成成功后）
        history.append({"type": "user", "content": user_input})
        history.append({"type": "ai", "content": save_data})
        try:
            with db_connection() as conn:
                conn.execute("UPDATE sessions SET history=? WHERE id=?",
                              (json.dumps(history, ensure_ascii=False), session_id))
                conn.commit()
        except Exception as e:
            logger.error(f"Failed to save chat history: {e}")

        # 记录追踪摘要
        summary = tracer.get_summary()
        logger.info(f"Plan completed: intent={intent}, {summary['total_agents']} agents, {summary['total_time']}s total")

    return Response(stream_with_context(generate()), content_type='text/event-stream')
