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


def build_map_url(store_name: str, address: str, lat: float | None = None, lon: float | None = None) -> str:
    if lat is not None and lon is not None:
        query = quote_plus(f"{store_name} {lat},{lon}".strip())
    else:
        query = quote_plus(f"{store_name} {address}".strip())
    return f"https://www.google.com/maps/search/?api=1&query={query}"


def _store_unique_key(item: dict) -> tuple[str, str]:
    name = str(item.get("store_name") or "").strip()
    lat = item.get("lat")
    lon = item.get("lon")
    if lat is not None and lon is not None:
        try:
            return (name, f"{float(lat):.4f},{float(lon):.4f}")
        except (ValueError, TypeError):
            pass
    return (name, str(item.get("address") or "").strip())


def normalize_restaurant(row: dict) -> dict:
    item = dict(row)
    region = (item.get("region") or "").strip() or "未指定地點"
    address = (item.get("address") or "").strip() or region
    store_name = (item.get("store_name") or "").strip()
    lat = item.get("lat")
    lon = item.get("lon")

    price_max_raw = item.get("price_max")
    try:
        price_max = int(price_max_raw) if price_max_raw is not None and str(price_max_raw).strip() != "" else 0
    except (ValueError, TypeError):
        price_max = 0

    price_range = (item.get("price_range") or "").strip()
    if not price_range:
        price_range = f"最高 ${price_max}" if price_max > 0 else "依店家標示"

    item["region"] = region
    item["address"] = address
    item["store_name"] = store_name
    item["meal_time"] = (item.get("meal_time") or "午餐").strip()
    item["category"] = (item.get("category") or "小吃 / 滷味").strip()
    item["recommended_food"] = (item.get("recommended_food") or "依現場菜單為主").strip()
    item["business_hours"] = (item.get("business_hours") or "依地圖／現場標示").strip()
    item["source"] = (item.get("source") or "OpenStreetMap").strip()
    item["price_max"] = price_max
    if lat is not None:
        item["lat"] = lat
    if lon is not None:
        item["lon"] = lon
    item["map_url"] = build_map_url(store_name, address, lat=lat, lon=lon)
    return item


def save_restaurants_cache(items: list[dict], merge_existing: bool = True) -> list[dict]:
    """預設與既有快取合併去重，絕不洗掉先前已找到的店家"""
    merged: list[dict] = []
    seen: set[tuple[str, str]] = set()

    def add_list(rows: list[dict]) -> None:
        for r in rows:
            if not (r.get("store_name") or "").strip():
                continue
            norm = normalize_restaurant(r)
            key = _store_unique_key(norm)
            if key not in seen:
                seen.add(key)
                merged.append(norm)

    if merge_existing:
        add_list(get_all_restaurants())
    add_list(items)

    CACHE_FILE.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    return merged


def get_all_restaurants() -> list[dict]:
    if not CACHE_FILE.exists():
        return []
    try:
        raw = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        if isinstance(raw, list):
            return [normalize_restaurant(r) for r in raw if (r.get("store_name") or "").strip()]
    except Exception:
        pass
    return []