import requests
import logging
from config import API_KEY, API_URL, MODEL

logger = logging.getLogger("travel_agent")


def call_qwen(prompt: str) -> str:
    """通用大模型调用（所有 Agent 共用）"""
    logger.info(f"LLM call: prompt length={len(prompt)}")
    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.7,
    }
    try:
        response = requests.post(API_URL, headers=headers, json=payload, timeout=30)
        result = response.json()["choices"][0]["message"]["content"]
        logger.info(f"LLM response: length={len(result)}")
        return result
    except requests.exceptions.Timeout:
        logger.error("LLM call timed out (30s)")
        return "请求超时，请稍后重试"
    except KeyError:
        logger.error("LLM response format error")
        return "模型返回格式异常，请重试"
    except Exception as e:
        logger.error(f"LLM call failed: {e}")
        return f"模块生成失败：{str(e)}"
