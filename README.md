# AI 旅行规划多智能体系统 (TravelAgent)

## 项目简介

基于 LangGraph 多智能体协作的 AI 旅行规划系统。系统通过意图路由识别用户意图（新规划 / 修改已有计划 / 追问），由 9 个专业化 Agent 协作生成包含行程、美食、住宿、交通、预算的完整旅行攻略，并支持多轮对话上下文迭代优化。

## 方向

方向一：Agentic AI 原生开发

## 技术栈

- AI IDE: Trae CN / Claude Code
- LLM: 通义千问 (Qwen) API
- Agent 框架: LangGraph
- Web 框架: Flask (SSE 流式输出)
- 数据库: SQLite
- 语言: Python 3.10+

## 核心技术要素

| 要素 | 实现方式 |
|------|---------|
| SDD 规格驱动开发 | Product Spec / Architecture Spec / API Spec（见 docs/） |
| 工具使用 / Function Calling | 天气查询、景点搜索、预算计算（OpenAI Tool Schema 格式） |
| 记忆机制 | 会话内对话记忆（history_ctx）+ SQLite 持久化，支持多轮上下文迭代优化 |
| 意图路由 | 根据用户输入与历史上下文分类（新规划/修改/追问），智能选择执行路径 |
| 状态管理与多步骤推理 | LangGraph StateGraph 并行工作流 |
| 多智能体协作 | 9 Agent 分工：意图路由、需求解析、行程、美食、住宿、预算、汇总、计划修改、问题答复 |
| 可观测性 | Agent 调用追踪 (Tracer) + 结构化日志 + /traces API |

## 目录结构

```
src/
├── agent/workflow.py        # LangGraph 并行工作流定义
├── api/routes.py            # Flask 路由与 SSE 流式接口
├── config.py                # 环境变量配置（API Key 等）
├── app.py                   # Flask 应用入口
├── harness/
│   ├── llm.py               # LLM 统一调用封装
│   └── observability.py     # Agent 追踪器与日志
├── tools/
│   ├── agents.py            # 9 个智能体定义（意图路由 + 6 规划智能体 + 修改/答复）
│   └── function_tools.py    # 工具注册表 + 天气/景点/预算工具
└── templates/index.html     # Web 前端界面
docs/                        # 项目文档
data/                        # SQLite 数据库（运行时生成）
logs/                        # 日志文件（运行时生成）
```

## 环境搭建

### 1. 依赖安装

```bash
pip install -r requirements.txt
```

### 2. 环境变量配置

复制示例文件并填入你的 API Key：

```bash
cp .env.example .env
# 编辑 .env，填入你的通义千问 API Key
```

**严禁在代码中硬编码 API Key。** 所有敏感信息通过 `.env` 环境变量管理。

### 3. 启动

```bash
python src/app.py
```

访问 http://127.0.0.1:5000 即可使用。

## 项目状态

- [x] Proposal
- [x] MVP
- [x] Final

## 致谢

- LangGraph: https://github.com/langchain-ai/langgraph
- 通义千问 API: https://dashscope.aliyun.com/
- 天气数据: https://wttr.in/
