import sys
import os
import logging

# 将当前文件所在目录（src/）加入 Python 搜索路径，确保同级模块可正常导入
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, jsonify
from api.routes import api
from config import SECRET_KEY, LOG_DIR, MAX_CONTENT_LENGTH

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(name)s] %(levelname)s: %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(os.path.join(LOG_DIR, 'app.log'), encoding='utf-8')
    ]
)

app = Flask(
    __name__,
    template_folder=os.path.join(os.path.dirname(__file__), 'templates')
)
app.config['SECRET_KEY'] = SECRET_KEY
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH


# ===================== CORS 安全配置 =====================
@app.after_request
def add_cors_headers(response):
    """为所有响应添加 CORS 头（生产环境应限制具体域名）"""
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, DELETE, OPTIONS'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type'
    return response


# ===================== 全局错误处理 =====================
@app.errorhandler(400)
def bad_request(e):
    return jsonify({"error": "请求参数错误", "detail": str(e)}), 400


@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "资源不存在"}), 404


@app.errorhandler(413)
def request_too_large(e):
    return jsonify({"error": "请求数据过大"}), 413


@app.errorhandler(500)
def internal_error(e):
    return jsonify({"error": "服务器内部错误"}), 500


app.register_blueprint(api)

if __name__ == '__main__':
    app.run(debug=True, host='127.0.0.1', port=5000)
