import json
import os
import re
from urllib.parse import quote_plus
import requests
from bs4 import BeautifulSoup
from data_store import normalize_restaurant, save_restaurants_cache

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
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
                delta = 0.015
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


def _search_web_snippets(query: str, limit: int = 4) -> str:
    url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=6)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        blocks = []
        for res in soup.select(".result")[:limit]:
            title = res.select_one(".result__title")
            snippet = res.select_one(".result__snippet")
            t_text = title.get_text(" ", strip=True) if title else ""
            s_text = snippet.get_text(" ", strip=True) if snippet else ""
            if t_text or s_text:
                blocks.append(f"{t_text}：{s_text}")
        return "\n".join(blocks)
    except Exception:
        return ""


def _enrich_store_from_web(item: dict) -> dict:
    """從網路搜尋摘要萃取該真實店家的營業時間、價格區間與推薦餐點"""
    store_name = item["store_name"]
    region = item["region"]
    snippets = _search_web_snippets(f'"{store_name}" {region} 營業時間 價格 菜單')
    if not snippets:
        return item

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if api_key:
        try:
            from google import genai  # type: ignore

            client = genai.Client(api_key=api_key)
            prompt = (
                f"請根據以下關於「{store_name}（{region}）」的網路搜尋摘要，"
                "整理出 JSON 格式（只輸出 JSON，不要 markdown 標記）：\n"
                '{"business_hours": "營業時間，若摘要沒寫請填 null", '
                '"price_range": "人均或餐點價格區間如 $80 - $150，若摘要沒寫請填 null", '
                '"price_max": 最高價格整數或 0, '
                '"recommended_food": "摘要提到的招牌餐點或菜色，若沒寫請填 null", '
                '"address": "摘要提到的完整地址，若沒寫請填 null"}\n'
                f"搜尋摘要：\n{snippets}"
            )
            resp = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
            )
            raw_text = (getattr(resp, "text", "") or "").strip()
            raw_text = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_text)
            parsed = json.loads(raw_text)
            if isinstance(parsed, dict):
                if parsed.get("business_hours"):
                    item["business_hours"] = str(parsed["business_hours"]).strip()
                if parsed.get("price_range"):
                    item["price_range"] = str(parsed["price_range"]).strip()
                if parsed.get("price_max"):
                    try:
                        item["price_max"] = int(parsed["price_max"])
                    except (ValueError, TypeError):
                        pass
                if parsed.get("recommended_food"):
                    item["recommended_food"] = str(parsed["recommended_food"]).strip()
                if parsed.get("address") and "（" in item.get("address", ""):
                    item["address"] = str(parsed["address"]).strip()
                item["source"] = "地圖＋網路資訊"
                return normalize_restaurant(item)
        except Exception:
            pass

    # 若未設定 Gemini Key 或解析失敗，改用正規表達式從摘要抓時間與價格
    hours_match = re.search(
        r"(\d{1,2}:\d{2}\s*[-~～至]\s*\d{1,2}:\d{2})",
        snippets,
    )
    if hours_match and item.get("business_hours") == "依地圖／現場標示":
        item["business_hours"] = hours_match.group(1)
        item["source"] = "地圖＋網路資訊"

    price_range_match = re.search(
        r"(?:\$|NT\$?\s*)?(\d{2,4})\s*[-~～至]\s*(?:\$|NT\$?\s*)?(\d{2,4})\s*元?",
        snippets,
    )
    if price_range_match:
        low, high = int(price_range_match.group(1)), int(price_range_match.group(2))
        if 20 <= low <= high <= 5000:
            item["price_range"] = f"${low} - ${high}"
            item["price_max"] = high
            item["source"] = "地圖＋網路資訊"
    else:
        single_price = re.search(r"(?:均消|平均消費|約)\s*(?:\$|NT\$?\s*)?(\d{2,4})\s*元?", snippets)
        if single_price:
            val = int(single_price.group(1))
            if 20 <= val <= 5000:
                item["price_range"] = f"約 ${val}"
                item["price_max"] = val
                item["source"] = "地圖＋網路資訊"

    return normalize_restaurant(item)


def _query_overpass(south: float, west: float, north: float, east: float) -> list[dict]:
    ql = f"""
    [out:json][timeout:18];
    (
      node["amenity"~"restaurant|fast_food|cafe|ice_cream|bar"]["name"]({south},{west},{north},{east});
      way["amenity"~"restaurant|fast_food|cafe|ice_cream|bar"]["name"]({south},{west},{north},{east});
    );
    out center 100;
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


def run_scraper(region: str = "不限", lat: float | None = None, lon: float | None = None) -> dict:
    clean_region = (region or "").strip() or "目前位置"

    if lat is not None and lon is not None:
        delta = 0.015
        south, north = float(lat) - delta, float(lat) + delta
        west, east = float(lon) - delta, float(lon) + delta
    else:
        if clean_region in {"不限", "不限地點", "全部", "目前位置"}:
            return {
                "region": clean_region,
                "total": 0,
                "live_scraped": 0,
                "error": "請先定位或輸入具體地點（例如：雲林縣虎尾鎮）再查詢地圖店家。",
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

        base_item = normalize_restaurant(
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
        items.append(base_item)

    # 針對前 15 家真實店家自動從網路摘要補齊營業時間、價格區間與招牌餐點（避免查詢過久逾時）
    for idx in range(min(15, len(items))):
        items[idx] = _enrich_store_from_web(items[idx])

    save_restaurants_cache(items)
    return {
        "region": clean_region,
        "total": len(items),
        "live_scraped": len(items),
        "error": "" if items else f"「{clean_region}」周邊地圖目前尚無已標註店名的餐飲資料。",
        "items": items,
    }