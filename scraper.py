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


def _geocode_region(region: str) -> dict | None:
    clean_region = (region or "").strip()
    if not clean_region or clean_region in {"不限", "不限地點", "全部"}:
        return None

    queries = [clean_region]
    if "台灣" not in clean_region and "臺灣" not in clean_region:
        queries.append(f"{clean_region} 台灣")

    for q in queries:
        try:
            url = (
                "https://nominatim.openstreetmap.org/search"
                f"?q={quote_plus(q)}&format=jsonv2&limit=1&accept-language=zh-TW"
            )
            resp = requests.get(url, headers=HEADERS, timeout=8)
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, list) and data:
                item = data[0]
                lat = float(item["lat"])
                lon = float(item["lon"])
                bbox = item.get("boundingbox")
                if bbox and len(bbox) == 4:
                    south, north, west, east = map(float, bbox)
                    # 若範圍過大（例如整座城市），縮小半徑約 2.5km 以免逾時
                    if abs(north - south) > 0.08 or abs(east - west) > 0.08:
                        delta = 0.025
                        south, north = lat - delta, lat + delta
                        west, east = lon - delta, lon + delta
                else:
                    delta = 0.025
                    south, north = lat - delta, lat + delta
                    west, east = lon - delta, lon + delta

                return {
                    "display_name": item.get("display_name") or clean_region,
                    "lat": lat,
                    "lon": lon,
                    "south": south,
                    "west": west,
                    "north": north,
                    "east": east,
                }
        except Exception:
            continue
    return None


def _classify_osm_tags(tags: dict) -> tuple[str, str, str]:
    amenity = (tags.get("amenity") or "").lower()
    cuisine = (tags.get("cuisine") or "").lower()
    name = (tags.get("name") or "").strip()
    combined = f"{amenity} {cuisine} {name}".lower()

    if amenity == "cafe" or any(k in combined for k in ("coffee", "cafe", "tea", "飲料", "手搖", "咖啡", "茶")):
        category = "飲料 / 手搖 / 咖啡"
    elif amenity == "ice_cream" or any(k in combined for k in ("ice_cream", "dessert", "cake", "豆花", "冰", "甜品", "甜點")):
        category = "甜點 / 冰品 / 豆花"
    elif any(k in combined for k in ("hot_pot", "hotpot", "火鍋", "湯鍋", "麻辣")):
        category = "火鍋 / 湯鍋"
    elif any(k in combined for k in ("bbq", "barbecue", "grill", "kebab", "燒烤", "串燒", "烤肉")):
        category = "燒烤 / 串燒"
    elif any(k in combined for k in ("sushi", "ramen", "japanese", "donburi", "丼", "日式", "拉麵", "壽司")):
        category = "丼飯 / 日式料理"
    elif any(k in combined for k in ("thai", "vietnamese", "indonesian", "malaysian", "南洋", "泰式", "越式", "河粉")):
        category = "泰式 / 越式 / 南洋料理"
    elif any(k in combined for k in ("noodle", "麵", "鍋燒")):
        category = "麵食類"
    elif any(k in combined for k in ("dumpling", "包子", "水餃", "鍋貼")):
        category = "水餃 / 鍋貼 / 包子"
    elif any(k in combined for k in ("breakfast", "brunch", "早餐", "早午餐", "豆漿", "蛋餅")):
        category = "中式早餐 / 傳統點心" if any(x in combined for x in ("豆漿", "蛋餅", "中式")) else "西式早午餐"
    elif amenity == "fast_food" or any(k in combined for k in ("burger", "fried_chicken", "chicken", "pizza", "炸", "鹹酥雞", "速食")):
        category = "速食 / 炸物"
    elif any(k in combined for k in ("salad", "healthy", "輕食", "健康", "舒肥")):
        category = "健康餐 / 輕食"
    elif any(k in combined for k in ("korean", "italian", "mexican", "indian", "韓式", "義式", "異國")):
        category = "異國料理"
    elif any(k in combined for k in ("bento", "rice", "便當", "飯")):
        category = "飯類 / 便當"
    else:
        category = "小吃 / 滷味"

    opening = (tags.get("opening_hours") or "").strip()
    if any(k in combined for k in ("宵夜", "消夜", "深夜", "鹹酥雞", "串燒", "滷味")) or any(
        h in opening for h in ("00:", "01:", "02:", "23:", "22:")
    ):
        meal_time = "宵夜"
    elif "早餐" in category or any(h in opening for h in ("05:", "06:", "07:", "08:")):
        meal_time = "早餐"
    elif category in {"火鍋 / 湯鍋", "燒烤 / 串燒", "異國料理"}:
        meal_time = "晚餐"
    else:
        meal_time = "午餐"

    food_hint = tags.get("cuisine") or tags.get("name:zh") or "依現場菜單為主"
    return meal_time, category, str(food_hint)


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
        return f"{fallback_region}（座標 {lat:.5f}, {lon:.5f}）"
    return fallback_region


def _query_overpass(south: float, west: float, north: float, east: float) -> list[dict]:
    ql = f"""
    [out:json][timeout:18];
    (
      node["amenity"~"restaurant|fast_food|cafe|ice_cream|bar"]["name"]({south},{west},{north},{east});
      way["amenity"~"restaurant|fast_food|cafe|ice_cream|bar"]["name"]({south},{west},{north},{east});
    );
    out center 120;
    """
    for endpoint in OVERPASS_ENDPOINTS:
        try:
            resp = requests.post(endpoint, data={"data": ql}, headers=HEADERS, timeout=22)
            resp.raise_for_status()
            payload = resp.json()
            elements = payload.get("elements")
            if isinstance(elements, list):
                return elements
        except Exception:
            continue
    return []


def run_scraper(region: str = "不限") -> dict:
    clean_region = (region or "").strip() or "不限"
    if clean_region in {"不限", "不限地點", "全部"}:
        return {
            "region": clean_region,
            "total": 0,
            "live_scraped": 0,
            "error": "請先輸入或定位具體地點（例如：虎尾鎮、基隆市安樂區、西門町）再查詢地圖店家。",
            "items": [],
        }

    geo = _geocode_region(clean_region)
    if not geo:
        return {
            "region": clean_region,
            "total": 0,
            "live_scraped": 0,
            "error": f"找不到「{clean_region}」的地理座標，請嘗試更明確的鄉鎮市區或商圈名稱。",
            "items": [],
        }

    elements = _query_overpass(geo["south"], geo["west"], geo["north"], geo["east"])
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
        lat = el.get("lat") if el.get("lat") is not None else center.get("lat")
        lon = el.get("lon") if el.get("lon") is not None else center.get("lon")

        meal_time, category, food_hint = _classify_osm_tags(tags)
        address = _format_osm_address(tags, clean_region, lat, lon)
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
                    "lat": lat,
                    "lon": lon,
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