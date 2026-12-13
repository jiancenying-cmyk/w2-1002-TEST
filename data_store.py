import json
from pathlib import Path
from urllib.parse import quote_plus

BASE_DIR = Path(__file__).resolve().parent
CACHE_FILE = BASE_DIR / "restaurants_cache.json"

MEAL_TIMES = ["早餐", "午餐", "晚餐", "宵夜"]

CATEGORIES = [
    {"name": "飯類 / 便當", "times": ["午餐", "晚餐"], "short": "飯類", "icon": "🍱"},
    {"name": "麵食類", "times": ["早餐", "午餐", "晚餐", "宵夜"], "short": "麵食", "icon": "🍜"},
    {"name": "火鍋 / 湯鍋", "times": ["午餐", "晚餐", "宵夜"], "short": "火鍋", "icon": "🍲"},
    {"name": "西式早午餐", "times": ["早餐", "午餐"], "short": "早午餐", "icon": "🍔"},
    {"name": "中式早餐 / 傳統點心", "times": ["早餐", "宵夜"], "short": "中式早點", "icon": "🥟"},
    {"name": "速食 / 炸物", "times": ["午餐", "晚餐", "宵夜"], "short": "速食炸物", "icon": "🍗"},
    {"name": "水餃 / 鍋貼 / 包子", "times": ["早餐", "午餐", "晚餐", "宵夜"], "short": "水餃鍋貼", "icon": "🥠"},
    {"name": "健康餐 / 輕食", "times": ["午餐", "晚餐"], "short": "健康輕食", "icon": "🥗"},
    {"name": "異國料理", "times": ["午餐", "晚餐"], "short": "異國料理", "icon": "🍛"},
    {"name": "小吃 / 滷味", "times": ["午餐", "晚餐", "宵夜"], "short": "小吃滷味", "icon": "🍢"},
    {"name": "飲料 / 手搖 / 咖啡", "times": ["早餐", "午餐", "晚餐", "宵夜"], "short": "手搖咖啡", "icon": "🧋"},
    {"name": "甜點 / 冰品 / 豆花", "times": ["午餐", "晚餐", "宵夜"], "short": "甜點冰品", "icon": "🍨"},
    {"name": "燒烤 / 串燒", "times": ["晚餐", "宵夜"], "short": "燒烤串燒", "icon": "🔥"},
    {"name": "丼飯 / 日式料理", "times": ["午餐", "晚餐"], "short": "丼飯日式", "icon": "🍣"},
    {"name": "泰式 / 越式 / 南洋料理", "times": ["午餐", "晚餐"], "short": "南洋料理", "icon": "🍋"},
]

DEFAULT_RESTAURANTS = [
    {
        "region": "虎尾",
        "meal_time": "早餐",
        "category": "中式早餐 / 傳統點心",
        "store_name": "晨光傳統豆漿店",
        "recommended_food": "手工蛋餅、冰豆漿",
        "price_range": "$40 - $85",
        "price_max": 85,
        "business_hours": "05:30 - 11:00",
        "address": "雲林縣虎尾鎮中正路120號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "早餐",
        "category": "西式早午餐",
        "store_name": "好時光早午餐",
        "recommended_food": "花生培根堡、脆薯",
        "price_range": "$75 - $150",
        "price_max": 150,
        "business_hours": "06:30 - 13:30",
        "address": "雲林縣虎尾鎮林森路二段88號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "早餐",
        "category": "麵食類",
        "store_name": "巷口鍋燒意麵早點",
        "recommended_food": "原味鍋燒意麵、紅茶",
        "price_range": "$70 - $110",
        "price_max": 110,
        "business_hours": "06:00 - 11:30",
        "address": "雲林縣虎尾鎮和平路52號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "早餐",
        "category": "水餃 / 鍋貼 / 包子",
        "store_name": "虎尾鮮肉包早點鋪",
        "recommended_food": "現蒸鮮肉包、豆漿",
        "price_range": "$45 - $90",
        "price_max": 90,
        "business_hours": "05:30 - 10:30",
        "address": "雲林縣虎尾鎮民生路35號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "午餐",
        "category": "飯類 / 便當",
        "store_name": "大塊香雞腿便當",
        "recommended_food": "酥炸雞腿飯、滷排骨飯",
        "price_range": "$95 - $130",
        "price_max": 130,
        "business_hours": "10:30 - 14:00",
        "address": "雲林縣虎尾鎮工專路45號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "午餐",
        "category": "麵食類",
        "store_name": "阿嬤手工乾麵館",
        "recommended_food": "麻醬乾麵、餛飩湯",
        "price_range": "$60 - $110",
        "price_max": 110,
        "business_hours": "10:30 - 14:30",
        "address": "雲林縣虎尾鎮民主路32號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "午餐",
        "category": "水餃 / 鍋貼 / 包子",
        "store_name": "福興手工水餃館",
        "recommended_food": "高麗菜水餃、酸辣湯",
        "price_range": "$75 - $135",
        "price_max": 135,
        "business_hours": "11:00 - 14:30",
        "address": "雲林縣虎尾鎮福興路90號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "午餐",
        "category": "健康餐 / 輕食",
        "store_name": "輕盈舒肥餐盒屋",
        "recommended_food": "舒肥嫩雞胸餐盒、藜麥飯",
        "price_range": "$110 - $155",
        "price_max": 155,
        "business_hours": "10:30 - 13:30",
        "address": "雲林縣虎尾鎮中山路78號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "午餐",
        "category": "西式早午餐",
        "store_name": "日安拼盤輕食坊",
        "recommended_food": "嫩煎雞腿拼盤、拿鐵",
        "price_range": "$110 - $180",
        "price_max": 180,
        "business_hours": "08:00 - 15:00",
        "address": "雲林縣虎尾鎮公安路19號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "午餐",
        "category": "丼飯 / 日式料理",
        "store_name": "晴日日式丼飯屋",
        "recommended_food": "炙燒牛五花丼、味增湯",
        "price_range": "$130 - $210",
        "price_max": 210,
        "business_hours": "11:00 - 14:30",
        "address": "雲林縣虎尾鎮林森路一段168號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "午餐",
        "category": "泰式 / 越式 / 南洋料理",
        "store_name": "南洋香茅小館",
        "recommended_food": "打拋豬肉飯、越式河粉",
        "price_range": "$115 - $195",
        "price_max": 195,
        "business_hours": "11:00 - 14:00",
        "address": "雲林縣虎尾鎮中正路176號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "晚餐",
        "category": "火鍋 / 湯鍋",
        "store_name": "暖心個人小火鍋",
        "recommended_food": "原味昆布鍋、起司牛奶鍋",
        "price_range": "$160 - $240",
        "price_max": 240,
        "business_hours": "17:00 - 22:30",
        "address": "雲林縣虎尾鎮林森路一段210號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "晚餐",
        "category": "異國料理",
        "store_name": "首爾風味食堂",
        "recommended_food": "韓式石鍋拌飯、部隊鍋",
        "price_range": "$140 - $230",
        "price_max": 230,
        "business_hours": "17:00 - 21:30",
        "address": "雲林縣虎尾鎮博愛路61號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "晚餐",
        "category": "速食 / 炸物",
        "store_name": "咔滋脆皮炸雞專賣",
        "recommended_food": "椒鹽雞排、黃金地瓜條",
        "price_range": "$80 - $165",
        "price_max": 165,
        "business_hours": "16:30 - 23:00",
        "address": "雲林縣虎尾鎮中正路245號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "晚餐",
        "category": "小吃 / 滷味",
        "store_name": "巷口精選滷味攤",
        "recommended_food": "王子麵、米血、百頁豆腐",
        "price_range": "$70 - $140",
        "price_max": 140,
        "business_hours": "17:30 - 23:30",
        "address": "雲林縣虎尾鎮光復路66號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "晚餐",
        "category": "飯類 / 便當",
        "store_name": "虎尾香酥爌肉飯",
        "recommended_food": "古早味爌肉飯、筍絲湯",
        "price_range": "$85 - $130",
        "price_max": 130,
        "business_hours": "17:00 - 21:00",
        "address": "雲林縣虎尾鎮華南路41號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "晚餐",
        "category": "燒烤 / 串燒",
        "store_name": "炭火香串燒居酒屋",
        "recommended_food": "醬燒雞腿串、培根干貝捲",
        "price_range": "$150 - $320",
        "price_max": 320,
        "business_hours": "17:30 - 00:00",
        "address": "雲林縣虎尾鎮民主路88號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "晚餐",
        "category": "甜點 / 冰品 / 豆花",
        "store_name": "甜心古早味豆花冰店",
        "recommended_food": "綜合手工豆花、黑糖粉圓冰",
        "price_range": "$45 - $85",
        "price_max": 85,
        "business_hours": "13:00 - 22:30",
        "address": "雲林縣虎尾鎮和平路104號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "午餐",
        "category": "飲料 / 手搖 / 咖啡",
        "store_name": "虎尾茶研所手搖飲",
        "recommended_food": "四季春青茶、珍珠鮮奶茶",
        "price_range": "$35 - $75",
        "price_max": 75,
        "business_hours": "09:30 - 22:00",
        "address": "雲林縣虎尾鎮中正路152號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "宵夜",
        "category": "速食 / 炸物",
        "store_name": "夜貓子鹹酥雞攤",
        "recommended_food": "無骨鹹酥雞、四季豆、甜不辣",
        "price_range": "$65 - $135",
        "price_max": 135,
        "business_hours": "20:00 - 01:30",
        "address": "雲林縣虎尾鎮中正路198號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "宵夜",
        "category": "小吃 / 滷味",
        "store_name": "深夜暖胃加熱滷味",
        "recommended_food": "科學麵、凍豆腐、貢丸",
        "price_range": "$60 - $120",
        "price_max": 120,
        "business_hours": "19:30 - 01:00",
        "address": "雲林縣虎尾鎮光復路102號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "宵夜",
        "category": "麵食類",
        "store_name": "不打烊深夜鍋燒麵",
        "recommended_food": "沙茶鍋燒意麵、加蛋",
        "price_range": "$80 - $125",
        "price_max": 125,
        "business_hours": "20:00 - 02:00",
        "address": "雲林縣虎尾鎮林森路二段156號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "宵夜",
        "category": "中式早餐 / 傳統點心",
        "store_name": "星夜豆漿燒餅坊",
        "recommended_food": "起司蛋餅、燒餅油條、溫豆漿",
        "price_range": "$45 - $95",
        "price_max": 95,
        "business_hours": "21:00 - 04:00",
        "address": "雲林縣虎尾鎮工專路18號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "宵夜",
        "category": "火鍋 / 湯鍋",
        "store_name": "半夜想喝湯小鍋鋪",
        "recommended_food": "蒜香蛤蜊湯鍋、肉燥飯",
        "price_range": "$150 - $220",
        "price_max": 220,
        "business_hours": "18:00 - 01:00",
        "address": "雲林縣虎尾鎮博愛路118號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "宵夜",
        "category": "燒烤 / 串燒",
        "store_name": "月光串燒烤肉攤",
        "recommended_food": "鹽烤松阪豬、烤甜玉米、雞翅",
        "price_range": "$120 - $260",
        "price_max": 260,
        "business_hours": "19:00 - 01:30",
        "address": "雲林縣虎尾鎮華南路88號",
        "source": "預設資料",
    },
    {
        "region": "虎尾",
        "meal_time": "宵夜",
        "category": "甜點 / 冰品 / 豆花",
        "store_name": "夜甜豆花芋圓舖",
        "recommended_food": "熱花生湯、綜合芋圓",
        "price_range": "$50 - $90",
        "price_max": 90,
        "business_hours": "16:00 - 00:30",
        "address": "雲林縣虎尾鎮民生路92號",
        "source": "預設資料",
    },
]


def default_hours_by_meal_time(meal_time: str) -> str:
    hours_map = {
        "早餐": "06:00 - 11:00",
        "午餐": "11:00 - 14:00",
        "晚餐": "17:00 - 22:00",
        "宵夜": "20:00 - 01:30",
    }
    return hours_map.get(meal_time, "11:00 - 20:00")


def build_map_url(store_name: str, address: str) -> str:
    query = quote_plus(f"{store_name} {address}".strip())
    return f"https://www.google.com/maps/search/?api=1&query={query}"


def normalize_restaurant(row: dict) -> dict:
    item = dict(row)
    region = (item.get("region") or "").strip()
    address = (item.get("address") or "").strip()
    if not region and address:
        region = address
    if not region:
        region = "不限地點"
    if not address:
        address = f"{region}美食商圈"

    item["region"] = region
    item["address"] = address
    item.setdefault("meal_time", "午餐")
    item.setdefault("category", "飯類 / 便當")
    item.setdefault("store_name", "未命名店家")
    item.setdefault("recommended_food", "招牌餐點")
    item.setdefault("price_max", 120)
    item.setdefault("price_range", f"${max(50, int(item['price_max']) - 40)} - ${int(item['price_max'])}")
    item.setdefault("business_hours", default_hours_by_meal_time(item["meal_time"]))
    item.setdefault("source", "系統資料")
    item["price_max"] = int(item["price_max"])
    item["map_url"] = build_map_url(item["store_name"], item["address"])
    return item


def build_region_starter_restaurants(region: str) -> list[dict]:
    clean_region = (region or "").strip()
    if not clean_region or clean_region in {"不限", "不限地點", "全部"}:
        return [normalize_restaurant(r) for r in DEFAULT_RESTAURANTS]

    templates = [
        ("早餐", "中式早餐 / 傳統點心", f"{clean_region}傳統豆漿早點", "手工蛋餅、燒餅油條、豆漿", 85),
        ("早餐", "西式早午餐", f"{clean_region}晨光早午餐", "起司嫩蛋堡、脆薯、紅茶", 150),
        ("早餐", "水餃 / 鍋貼 / 包子", f"{clean_region}現蒸鮮肉包鋪", "鮮肉包、韭菜包、豆漿", 90),
        ("午餐", "飯類 / 便當", f"{clean_region}招牌便當屋", "酥炸雞腿飯、滷排骨飯", 135),
        ("午餐", "麵食類", f"{clean_region}手工製麵所", "麻醬乾麵、餛飩湯", 115),
        ("午餐", "健康餐 / 輕食", f"{clean_region}輕食餐盒館", "舒肥雞胸餐盒、藜麥飯", 155),
        ("午餐", "丼飯 / 日式料理", f"{clean_region}日式丼飯專賣", "炙燒牛丼、炸豬排丼", 210),
        ("午餐", "泰式 / 越式 / 南洋料理", f"{clean_region}南洋風味小館", "打拋豬飯、越式河粉", 195),
        ("午餐", "飲料 / 手搖 / 咖啡", f"{clean_region}茶飲咖啡吧", "四季春青茶、拿鐵、珍珠奶茶", 80),
        ("晚餐", "火鍋 / 湯鍋", f"{clean_region}暖心小火鍋", "原味昆布鍋、起司牛奶鍋", 240),
        ("晚餐", "小吃 / 滷味", f"{clean_region}人氣滷味攤", "王子麵、米血、百頁豆腐", 120),
        ("晚餐", "異國料理", f"{clean_region}異國風味食堂", "咖哩飯、韓式拌飯", 230),
        ("晚餐", "燒烤 / 串燒", f"{clean_region}炭火串燒屋", "醬燒雞腿串、烤玉米、甜不辣", 320),
        ("晚餐", "甜點 / 冰品 / 豆花", f"{clean_region}古早味甜品冰店", "綜合豆花、黑糖粉圓冰", 80),
        ("宵夜", "速食 / 炸物", f"{clean_region}深夜鹹酥雞", "無骨鹹酥雞、四季豆、甜不辣", 135),
        ("宵夜", "麵食類", f"{clean_region}宵夜鍋燒麵", "沙茶鍋燒意麵、加蛋", 120),
        ("宵夜", "中式早餐 / 傳統點心", f"{clean_region}深夜豆漿店", "起司蛋餅、溫豆漿、蘿蔔糕", 95),
        ("宵夜", "燒烤 / 串燒", f"{clean_region}深夜串燒烤肉", "烤肉串、雞翅、玉米筍", 250),
        ("宵夜", "甜點 / 冰品 / 豆花", f"{clean_region}宵夜暖甜豆花", "熱花生湯、綜合芋圓", 80),
    ]
    rows = []
    for meal_time, category, store_name, food, p_max in templates:
        rows.append(
            normalize_restaurant(
                {
                    "region": clean_region,
                    "meal_time": meal_time,
                    "category": category,
                    "store_name": store_name,
                    "recommended_food": food,
                    "price_range": f"${max(35, p_max - 45)} - ${p_max}",
                    "price_max": p_max,
                    "business_hours": default_hours_by_meal_time(meal_time),
                    "address": f"{clean_region}商圈周邊",
                    "source": "在地推薦",
                }
            )
        )
    return rows


def save_restaurants_cache(items: list[dict]) -> None:
    cleaned = [normalize_restaurant(r) for r in items]
    CACHE_FILE.write_text(json.dumps(cleaned, ensure_ascii=False, indent=2), encoding="utf-8")


def get_all_restaurants() -> list[dict]:
    if CACHE_FILE.exists():
        try:
            raw = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
            if isinstance(raw, list) and raw:
                return [normalize_restaurant(r) for r in raw]
        except Exception:
            pass
    return [normalize_restaurant(r) for r in DEFAULT_RESTAURANTS]