import os
from pathlib import Path
from dotenv import load_dotenv

# 项目根目录（src/ 的上一级）
PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)
DATA_DIR = os.path.join(PROJECT_ROOT, 'data')
LOG_DIR = os.path.join(PROJECT_ROOT, 'logs')

# 确保目录存在
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

# 从 .env 文件加载环境变量
load_dotenv(os.path.join(PROJECT_ROOT, '.env'))

# 通义千问 API 配置（通过环境变量读取，不硬编码）
API_KEY = os.environ.get("DASHSCOPE_API_KEY", "")
API_URL = os.environ.get(
    "DASHSCOPE_API_URL",
    "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
)
MODEL = os.environ.get("DASHSCOPE_MODEL", "qwen-turbo")
THINK_SEP = "|||THINK|||"
SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "change-me-in-production")

# SQLite 数据库路径
DB_PATH = os.path.join(DATA_DIR, 'travel.db')

# 安全配置
MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 请求体最大 16MB
INPUT_MAX_LENGTH = 2000                # 用户输入最大字符数
