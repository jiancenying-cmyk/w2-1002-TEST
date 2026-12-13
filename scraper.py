import re
from urllib.parse import quote_plus
import requests
from data_store import normalize_restaurant, save_restaurants_cache

HEADERS = {
    "User-Agent": "GourmetFinderApp/1.0 (student-project; contact@example.com)",
    "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
}

OVERPASS_ENDPOINTS = [
    "https://overpass-api.de/api/interpreter",
    "https://lz4.overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

CUISINE_ZH_MAP = {
    "chinese": "中式料理",
    "taiwanese": "台灣小吃",
    "japanese": "日式料理",
    "korean": "韓式料理",
    "thai": "泰式料理",
    "vietnamese": "越式料理",
    "italian": "義式料理",
    "american": "美式餐點",
    "burger": "漢堡速食",
    "pizza": "披薩",
    "ramen": "拉麵",
    "sushi": "壽司",
    "noodle": "麵食",
    "hot_pot": "火鍋",
    "hotpot": "火鍋",
    "bbq": "燒烤",
    "barbecue": "燒烤",
    "coffee_shop": "咖啡飲品",
    "cafe": "咖啡輕食",
    "bubble_tea": "手搖飲品",
    "tea": "茶飲",
    "breakfast": "早餐",
    "brunch": "早午餐",
    "dumpling": "水餃鍋貼",
    "chicken": "炸物速食",
    "ice_cream": "冰品甜點",
    "dessert": "甜點",
}


def _translate_cuisine(raw: str) -> str:
    if not raw:
        return ""
    parts = [p.strip().lower() for p in re.split(r"[;,/]", raw) if p.strip()]
    translated = [CUISINE_ZH_MAP.get(p, p) for p in parts]
    return "、".join(dict.fromkeys(translated))


def _geocode_region(region: str) -> dict | None:
    clean_region = (region or "").strip()
    if not clean_region or clean_region in {"不限", "不限地點", "全部"}:
        return None

    # 若輸入包含「巷／弄／號」，也準備一份「縣市＋鄉鎮市區」備援座標
    candidates = [clean_region]
    district_match = re.search(r"(.+?[市縣].+?[區鎮鄉市])", clean_region)
    if district_match and district_match.group(1) != clean_region:
        candidates.append(district_match.group(1))

    queries: list[str] = []
    for c in candidates:
        queries.append(c)
        if "台灣" not in c and "臺灣" not in c:
            queries.append(f"{c} 台灣")

    for q in queries:
        try:
            url = (
                "https://nominatim.openstreetmap.org/search"
                f"?q={quote_plus(q)}&format=jsonv2&limit=1&accept-language=zh-TW"
            )
            resp = requests.get(url, headers=HEADERS, timeout=6)
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, list) and data:
                item = data[0]
                lat = float(item["lat"])
                lon = float(item["lon"])
                delta = 0.03  # 約方圓 3 公里
                return {
                    "display_name": item.get("display_name") or clean_region,
                    "lat": lat,
                    "lon": lon,
                    "south": lat - delta,
                    "west": lon - delta,
                    "north": lat + delta,
                    "east": lon + delta,
                }
        except Exception:
            continue
    return None


def _classify_osm_tags(tags: dict) -> tuple[str, str, str]:
    amenity = (tags.get("amenity") or "").lower()
    cuisine = (tags.get("cuisine") or "").lower()
    name = (tags.get("name") or "").strip()
    combined = f"{amenity} {cuisine} {name}".lower()

    if amenity == "cafe" or any(k in combined for k in ("coffee", "cafe", "tea", "飲料", "手搖", "咖啡", "茶", "50嵐", "清心", "迷客夏", "麻古", "路易莎")):
        category = "飲料 / 手搖 / 咖啡"
    elif amenity == "ice_cream" or any(k in combined for k in ("ice_cream", "dessert", "cake", "豆花", "冰", "甜品", "甜點")):
        category = "甜點 / 冰品 / 豆花"
    elif any(k in combined for k in ("hot_pot", "hotpot", "火鍋", "湯鍋", "麻辣", "三媽", "六扇門", "錢都")):
        category = "火鍋 / 湯鍋"
    elif any(k in combined for k in ("bbq", "barbecue", "grill", "kebab", "燒烤", "串燒", "烤肉")):
        category = "燒烤 / 串燒"
    elif any(k in combined for k in ("sushi", "ramen", "japanese", "donburi", "丼", "日式", "拉麵", "壽司")):
        category = "丼飯 / 日式料理"
    elif any(k in combined for k in ("thai", "vietnamese", "indonesian", "malaysian", "南洋", "泰式", "越式", "河粉")):
        category = "泰式 / 越式 / 南洋料理"
    elif any(k in combined for k in ("noodle", "麵", "鍋燒", "牛肉麵", "陽春麵")):
        category = "麵食類"
    elif any(k in combined for k in ("dumpling", "包子", "水餃", "鍋貼", "八方雲集", "四海遊龍")):
        category = "水餃 / 鍋貼 / 包子"
    elif any(k in combined for k in ("breakfast", "brunch", "早餐", "早午餐", "豆漿", "蛋餅", "美而美", "弘爺", "拉亞", "麥味登")):
        category = "中式早餐 / 傳統點心" if any(x in combined for x in ("豆漿", "蛋餅", "中式", "永和")) else "西式早午餐"
    elif amenity == "fast_food" or any(k in combined for k in ("burger", "fried_chicken", "chicken", "pizza", "炸", "鹹酥雞", "速食", "麥當勞", "肯德基", "摩斯", "胖老爹")):
        category = "速食 / 炸物"
    elif any(k in combined for k in ("salad", "healthy", "輕食", "健康", "舒肥")):
        category = "健康餐 / 輕食"
    elif any(k in combined for k in ("korean", "italian", "mexican", "indian", "韓式", "義式", "異國", "咖哩")):
        category = "異國料理"
    elif any(k in combined for k in ("bento", "rice", "便當", "飯", "池上", "悟饕", "爌肉", "雞腿飯")):
        category = "飯類 / 便當"
    else:
        category = "小吃 / 滷味"

    opening = (tags.get("opening_hours") or "").strip()
    if any(k in combined for k in ("宵夜", "消夜", "深夜", "鹹酥雞", "串燒", "滷味", "永和豆漿")) or any(
        h in opening for h in ("00:", "01:", "02:", "23:", "22:")
    ):
        meal_time = "宵夜"
    elif "早餐" in category or any(h in opening for h in ("05:", "06:", "07:", "08:")):
        meal_time = "早餐"
    elif category in {"火鍋 / 湯鍋", "燒烤 / 串燒", "異國料理"}:
        meal_time = "晚餐"
    else:
        meal_time = "午餐"

    zh_cuisine = _translate_cuisine(tags.get("cuisine") or "")
    food_hint = zh_cuisine if zh_cuisine else "依現場菜單為主"
    return meal_time, category, food_hint


def _format_osm_address(tags: dict, fallback_region: str, lat: float | None, lon: float | None) -> str:
    parts = [
        tags.get("addr:city", ""),
        tags.get("addr:district", ""),
        tags.get("addr:street", ""),
        tags.get("addr:housenumber", ""),
    ]
    joined = "".join(p.strip() for p in parts if p and p.strip())
    if joined:
        return joined
    if lat is not None and lon is not None:
        return f"{fallback_region}（{lat:.5f}, {lon:.5f}）"
    return fallback_region


def _query_overpass(south: float, west: float, north: float, east: float) -> list[dict]:
    ql = f"""
    [out:json][timeout:12];
    (
      node["amenity"~"restaurant|fast_food|cafe|ice_cream|bar"]["name"]({south},{west},{north},{east});
      way["amenity"~"restaurant|fast_food|cafe|ice_cream|bar"]["name"]({south},{west},{north},{east});
    );
    out center 150;
    """
    for endpoint in OVERPASS_ENDPOINTS:
        try:
            resp = requests.post(endpoint, data={"data": ql}, headers=HEADERS, timeout=14)
            resp.raise_for_status()
            payload = resp.json()
            elements = payload.get("elements")
            if isinstance(elements, list):
                return elements
        except Exception:
            continue
    return []


def run_scraper(region: str = "不限", lat: float | None = None, lon: float | None = None) -> dict:
    clean_region = (region or "").strip() or "目前位置"

    if lat is not None and lon is not None:
        delta = 0.03  # 約方圓 3 公里
        south, north = float(lat) - delta, float(lat) + delta
        west, east = float(lon) - delta, float(lon) + delta
    else:
        if clean_region in {"不限", "不限地點", "全部", "目前位置"}:
            return {
                "region": clean_region,
                "total": 0,
                "live_scraped": 0,
                "error": "請先定位或輸入具體地點再查詢地圖店家。",
                "items": [],
            }
        geo = _geocode_region(clean_region)
        if not geo:
            return {
                "region": clean_region,
                "total": 0,
                "live_scraped": 0,
                "error": f"找不到「{clean_region}」的地理座標，請嘗試更明確的鄉鎮市區或路名。",
                "items": [],
            }
        south, west, north, east = geo["south"], geo["west"], geo["north"], geo["east"]

    elements = _query_overpass(south, west, north, east)
    items: list[dict] = []
    seen: set[str] = set()

    for el in elements:
        tags = el.get("tags") or {}
        store_name = (tags.get("name:zh") or tags.get("name") or "").strip()
        if not store_name or store_name in seen:
            continue
        if re.fullmatch(r"[\d\s\-_/]+", store_name):
            continue

        seen.add(store_name)
        center = el.get("center") or {}
        s_lat = el.get("lat") if el.get("lat") is not None else center.get("lat")
        s_lon = el.get("lon") if el.get("lon") is not None else center.get("lon")

        meal_time, category, food_hint = _classify_osm_tags(tags)
        address = _format_osm_address(tags, clean_region, s_lat, s_lon)
        hours = (tags.get("opening_hours") or "").strip() or "依地圖／現場標示"

        items.append(
            normalize_restaurant(
                {
                    "region": clean_region,
                    "meal_time": meal_time,
                    "category": category,
                    "store_name": store_name,
                    "recommended_food": food_hint,
                    "price_range": "依店家標示",
                    "price_max": 0,
                    "business_hours": hours,
                    "address": address,
                    "lat": s_lat,
                    "lon": s_lon,
                    "source": "OpenStreetMap",
                }
            )
        )

    save_restaurants_cache(items)
    return {
        "region": clean_region,
        "total": len(items),
        "live_scraped": len(items),
        "error": "" if items else f"「{clean_region}」周邊地圖目前尚無已標註店名的餐飲資料。",
        "items": items,
    }