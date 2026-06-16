"""Function Calling 工具定义 — Agent 可调用的外部工具（符合 OpenAI Tool Schema）"""

import requests
import logging

logger = logging.getLogger("travel_agent")

# ===================== 工具注册表 =====================
TOOL_REGISTRY = {}


def register_tool(name, description, parameters, func):
    """注册工具到全局注册表"""
    TOOL_REGISTRY[name] = {
        "name": name,
        "description": description,
        "parameters": parameters,
        "function": func,
    }
    logger.info(f"Tool registered: {name}")


# ===================== 工具1：天气查询 =====================
def get_weather(city: str) -> str:
    """获取指定城市的天气信息（调用 wttr.in 免费 API）"""
    try:
        resp = requests.get(
            f"https://wttr.in/{city}?format=j1&lang=zh",
            timeout=10,
        )
        data = resp.json()
        current = data.get("current_condition", [{}])[0]
        temp = current.get("temp_C", "N/A")
        desc = (
            current.get("lang_zh", [{}])[0].get("value", "")
            or current.get("weatherDesc", [{}])[0].get("value", "N/A")
        )
        humidity = current.get("humidity", "N/A")
        return f"{city}当前天气：{desc}，温度{temp}°C，湿度{humidity}%"
    except Exception as e:
        logger.warning(f"Weather tool failed for {city}: {e}")
        return f"无法获取{city}天气信息（{e}）"


register_tool(
    name="get_weather",
    description="获取指定城市的天气信息，包括温度、天气状况和湿度",
    parameters={
        "type": "object",
        "properties": {
            "city": {"type": "string", "description": "城市名称"},
        },
        "required": ["city"],
    },
    func=get_weather,
)


# ===================== 工具2：景点搜索 =====================
ATTRACTIONS_DB = {
    "成都": ["宽窄巷子", "大熊猫繁育研究基地", "锦里古街", "武侯祠", "杜甫草堂", "春熙路", "青城山", "都江堰"],
    "武汉": ["黄鹤楼", "东湖", "户部巷", "武汉大学", "江汉路步行街", "汉口江滩"],
    "广州": ["白云山", "广州塔", "珠江新城", "上下九步行街", "沙面岛"],
    "深圳": ["深圳湾公园", "大梅沙海滨公园", "华侨城", "东部华侨城", "欢乐谷"],
    "天津": ["天津之眼", "古文化街", "意大利风情区", "天津博物馆", "海河"],
    "南京": ["中山陵", "夫子庙", "玄武湖", "总统府", "秦淮河"],
    "杭州": ["西湖", "灵隐寺", "千岛湖", "宋城", "西溪湿地", "龙井茶园"],
    "乌鲁木齐": ["天山天池", "红山公园", "国际大巴扎", "新疆博物馆", "南山风景区"],
    "重庆": ["洪崖洞", "解放碑", "磁器口古镇", "长江索道", "武隆天生三桥", "南山一棵树"],
    "北京": ["故宫", "长城", "天安门广场", "颐和园", "天坛", "南锣鼓巷", "鸟巢", "798艺术区"],
    "上海": ["外滩", "东方明珠", "南京路步行街", "豫园", "迪士尼乐园", "田子坊"],
    "西安": ["兵马俑", "大雁塔", "回民街", "古城墙", "华清池", "大唐不夜城"],
    "丽江": ["丽江古城", "玉龙雪山", "泸沽湖", "束河古镇", "蓝月谷"],
    "厦门": ["鼓浪屿", "南普陀寺", "曾厝垵", "环岛路", "中山路步行街"],
    "三亚": ["亚龙湾", "天涯海角", "蜈支洲岛", "南山寺", "大东海"],
    "大理": ["洱海", "大理古城", "崇圣寺三塔", "双廊古镇", "苍山"],
    "苏州": ["拙政园", "虎丘", "周庄古镇", "平江路", "留园"],
    "昆明": ["滇池", "石林", "翠湖公园", "西山", "官渡古镇"],
    "拉萨": ["布达拉宫", "大昭寺", "八廓街", "纳木错", "羊卓雍措"],
    "合肥": ["包公园", "逍遥津", "安徽博物院", "合肥大蜀山", "李鸿章故居"],
    "哈尔滨": ["冰雪大世界", "中央大街", "索菲亚教堂", "太阳岛", "哈尔滨极地馆"],
    "桂林": ["漓江", "阳朔西街", "遇龙河", "龙脊梯田", "象鼻山", "银子岩", "兴坪古镇", "十里画廊"],
    "张家界": ["武陵源", "天门山", "玻璃栈道", "袁家界", "金鞭溪", "凤凰古城", "宝峰湖", "黄龙洞"],
    "黄山": ["黄山风景区", "宏村", "西递", "屯溪老街", "翡翠谷", "齐云山", "呈坎"],
    "青岛": ["栈桥", "八大关", "五四广场", "崂山", "金沙滩", "信号山", "德国总督楼", "小麦岛"],
    "威海": ["刘公岛", "火炬八街", "成山头", "那香海", "乳山银滩"],
    "福州": ["三坊七巷", "鼓山", "上下杭", "西湖公园", "永泰云顶"],
    "泉州": ["开元寺", "西街", "清源山", "洛阳桥", "崇武古城"],
    "敦煌": ["莫高窟", "鸣沙山月牙泉", "玉门关", "雅丹魔鬼城", "沙洲夜市"],
    "九寨沟": ["九寨沟风景区", "黄龙", "若尔盖草原", "九曲黄河第一湾", "树正群海"],
    "西双版纳": ["星光夜市", "曼听公园", "野象谷", "植物园", "告庄西双景"],
    "凤凰": ["凤凰古城", "沱江", "虹桥", "南方长城", "德夯苗寨"],
    "平遥": ["平遥古城", "乔家大院", "王家大院", "双林寺", "镇国寺"],
    "大同": ["云冈石窟", "悬空寺", "平遥古城", "应县木塔", "大同古城墙"],
    "洛阳": ["龙门石窟", "白马寺", "老君山", "洛阳古城", "明堂天堂"],
    "无锡": ["灵山大佛", "鼋头渚", "三国城", "惠山古镇", "南长街"],
    "扬州": ["瘦西湖", "个园", "何园", "东关街", "大明寺"],
    "宁波": ["天一阁", "老外滩", "东钱湖", "溪口古镇", "象山影视城"],
    "温州": ["雁荡山", "楠溪江", "江心屿", "洞头岛", "南麂列岛"],
    "珠海": ["长隆海洋王国", "情侣路", "外伶仃岛", "东澳岛", "圆明新园"],
    "澳门": ["大三巴牌坊", "威尼斯人", "澳门塔", "议事亭前地", "官也街"],
    "香港": ["维多利亚港", "太平山顶", "迪士尼乐园", "海洋公园", "中环", "铜锣湾", "尖沙咀", "黄大仙祠"],
    "安阳": ["殷墟", "安阳博物馆", "龙山文化遗址", "文峰塔", "天宁寺", "红旗渠", "汤阴铁塔", "安阳古城"],
}


def search_attractions(city: str, style: str = "") -> str:
    """搜索目的地热门景点（本地知识库）"""
    results = ATTRACTIONS_DB.get(city, ["暂无该城市景点数据，请参考通用旅游平台"])
    if style:
        return f"{city}热门景点（{style}风格推荐）：{', '.join(results[:5])}"
    return f"{city}热门景点推荐：{', '.join(results)}"


register_tool(
    name="search_attractions",
    description="搜索指定城市的热门景点和旅游地点",
    parameters={
        "type": "object",
        "properties": {
            "city": {"type": "string", "description": "城市名称"},
            "style": {"type": "string", "description": "旅行风格偏好（可选）"},
        },
        "required": ["city"],
    },
    func=search_attractions,
)


# ===================== 工具3：预算计算器 =====================
def calculate_budget(days: int, people: int = 1, level: str = "中档") -> str:
    """按消费等级计算旅行预算估算"""
    RATES = {
        "经济": {"住宿": 150, "餐饮": 80, "交通": 50, "门票": 60, "其他": 30},
        "中档": {"住宿": 350, "餐饮": 150, "交通": 80, "门票": 80, "其他": 50},
        "豪华": {"住宿": 800, "餐饮": 300, "交通": 200, "门票": 100, "其他": 100},
    }
    rates = RATES.get(level, RATES["中档"])
    total_per_day = sum(rates.values())
    total = total_per_day * days * people

    breakdown = "\n".join(f"  - {k}：{v}元/人/天" for k, v in rates.items())
    return (
        f"预算估算（{level}标准，{days}天，{people}人）：\n"
        f"{breakdown}\n"
        f"  日均：{total_per_day}元/人\n"
        f"  总计：约{total}元"
    )


register_tool(
    name="calculate_budget",
    description="根据旅行天数、人数和消费等级估算旅行预算",
    parameters={
        "type": "object",
        "properties": {
            "days": {"type": "integer", "description": "旅行天数"},
            "people": {"type": "integer", "description": "出行人数，默认1人"},
            "level": {
                "type": "string",
                "description": "消费等级：经济/中档/豪华",
                "enum": ["经济", "中档", "豪华"],
            },
        },
        "required": ["days"],
    },
    func=calculate_budget,
)


# ===================== 工具调用统一入口 =====================
def call_tool(tool_name: str, **kwargs) -> str:
    """统一工具调用入口，带日志和错误处理"""
    if tool_name not in TOOL_REGISTRY:
        logger.error(f"Tool not found: {tool_name}")
        return f"工具 {tool_name} 不存在"
    try:
        result = TOOL_REGISTRY[tool_name]["function"](**kwargs)
        logger.info(f"Tool called: {tool_name}({kwargs}) -> success")
        return result
    except Exception as e:
        logger.error(f"Tool call failed: {tool_name}({kwargs}) -> {e}")
        return f"工具调用失败：{str(e)}"


def get_tool_descriptions() -> str:
    """获取所有已注册工具的描述（供 Agent 了解可用工具）"""
    descriptions = []
    for name, tool in TOOL_REGISTRY.items():
        params = tool["parameters"].get("properties", {})
        param_str = ", ".join(
            f"{k}: {v.get('description', v.get('type', ''))}" for k, v in params.items()
        )
        descriptions.append(f"- {name}({param_str}): {tool['description']}")
    return "\n".join(descriptions)


# ===================== 辅助：从文本提取城市名 =====================
MAJOR_CITIES = list(ATTRACTIONS_DB.keys()) + [
    "深圳", "武汉", "长沙", "桂林", "青岛", "哈尔滨", "大连", "郑州",
    "天津", "成都", "贵阳", "福州", "海口", "珠海", "厦门", "三亚",
    "大理", "苏州", "昆明", "拉萨", "合肥", "威海", "福州", "泉州",
    "敦煌", "九寨沟", "西双版纳", "凤凰", "平遥", "大同", "洛阳", "无锡",
    "扬州", "宁波", "温州", "珠海", "澳门", "香港", "安阳",
]


def extract_city(text: str) -> str:
    """从文本中提取城市名"""
    for city in MAJOR_CITIES:
        if city in text:
            return city
    return ""
