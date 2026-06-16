"""Agent 可观测性模块 — 调用追踪、耗时统计、日志记录"""

import time
import json
import logging
from datetime import datetime

logger = logging.getLogger("travel_agent")


class AgentTracer:
    """Agent 调用追踪器：记录每个 Agent 的执行时间和结果摘要"""

    def __init__(self):
        self.traces = []

    def trace(self, agent_name: str):
        def decorator(func):
            def wrapper(state):
                start = time.time()
                logger.info(f"[{agent_name}] started")
                result = func(state)
                duration = time.time() - start
                trace_entry = {
                    "agent": agent_name,
                    "duration": round(duration, 2),
                    "timestamp": datetime.now().isoformat(),
                    "status": "success",
                }
                self.traces.append(trace_entry)
                logger.info(f"[{agent_name}] completed in {duration:.2f}s")
                return result
            return wrapper
        return decorator

    def get_summary(self):
        if not self.traces:
            return {"total_agents": 0, "total_time": 0, "agents": []}
        total = sum(t["duration"] for t in self.traces)
        return {
            "total_agents": len(self.traces),
            "total_time": round(total, 2),
            "agents": self.traces,
        }

    def reset(self):
        self.traces = []


# 全局追踪器实例
tracer = AgentTracer()
