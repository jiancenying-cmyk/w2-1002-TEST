import math
import re
from urllib.parse import quote_plus
from bs4 import BeautifulSoup
import requests
from data_store import normalize_restaurant, save_restaurants_cache

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-TW,zh;q=0.9,en-US;q=0.8,en;q=0.7",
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
    "bakery": "烘焙點心",
    "beverages": "飲料",
}


def _bbox_for_radius_km(lat: float, lon: float, radius_km: float = 5.0) -> tuple[float, float, float, float]:
    lat_delta = radius_km / 111.0
    cos_lat = max(0.2, math.cos(math.radians(lat)))
    lon_delta = radius_km / (111.0 * cos_lat)
    return (lat - lat_delta, lon - lon_delta, lat + lat_delta, lon + lon_delta)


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
            resp = requests.get(url, headers=HEADERS, timeout=8)
            resp.raise_for_status()
            data = resp.json()
            if isinstance(data, list) and data:
                item = data[0]
                lat = float(item["lat"])
                lon = float(item["lon"])
                south, west, north, east = _bbox_for_radius_km(lat, lon, radius_km=5.0)
                return {
                    "display_name": item.get("display_name") or clean_region,
                    "lat": lat,
                    "lon": lon,
                    "south": south,
                    "west": west,
                    "north": north,
                    "east": east,
                }
        except Exception as exc:
            print(f"[scraper] geocode 失敗 ({q}): {exc}")
            continue
    return None


def _classify_text(text: str, amenity: str = "", shop: str = "") -> tuple[str, str]:
    combined = f"{amenity} {shop} {text}".lower()

    if amenity == "cafe" or shop in {"coffee", "tea", "beverages"} or any(
        k in combined for k in ("coffee", "cafe", "tea", "飲料", "手搖", "咖啡", "茶")
    ):
        category = "飲料 / 手搖 / 咖啡"
    elif amenity == "ice_cream" or shop in {"ice_cream", "confectionery", "pastry", "bakery"} or any(
        k in combined for k in ("ice_cream", "dessert", "cake", "豆花", "冰", "甜品", "甜點", "烘焙")
    ):
        category = "甜點 / 冰品 / 豆花"
    elif any(k in combined for k in ("hot_pot", "hotpot", "火鍋", "湯鍋", "麻辣")):
        category = "火鍋 / 湯鍋"
    elif any(k in combined for k in ("bbq", "barbecue", "grill", "kebab", "燒烤", "串燒", "烤肉")):
        category = "燒烤 / 串燒"
    elif any(k in combined for k in ("sushi", "ramen", "japanese", "donburi", "丼", "日式", "拉麵", "壽司")):
        category = "丼飯 / 日式料理"
    elif any(k in combined for k in ("thai", "vietnamese", "indonesian", "malaysian", "南洋", "泰式", "越式", "河粉")):
        category = "泰式 / 越式 / 南洋料理"
    elif any(k in combined for k in ("noodle", "麵", "鍋燒", "牛肉麵", "陽春麵")):
        category = "麵食類"
    elif any(k in combined for k in ("dumpling", "包子", "水餃", "鍋貼")):
        category = "水餃 / 鍋貼 / 包子"
    elif any(k in combined for k in ("breakfast", "brunch", "早餐", "早午餐", "豆漿", "蛋餅")):
        category = "中式早餐 / 傳統點心" if any(x in combined for x in ("豆漿", "蛋餅", "中式")) else "西式早午餐"
    elif amenity == "fast_food" or any(k in combined for k in ("burger", "fried_chicken", "chicken", "pizza", "炸", "鹹酥雞", "速食")):
        category = "速食 / 炸物"
    elif any(k in combined for k in ("salad", "healthy", "輕食", "健康", "舒肥")):
        category = "健康餐 / 輕食"
    elif any(k in combined for k in ("korean", "italian", "mexican", "indian", "韓式", "義式", "異國", "咖哩")):
        category = "異國料理"
    elif any(k in combined for k in ("bento", "rice", "便當", "飯", "爌肉", "雞腿飯")):
        category = "飯類 / 便當"
    else:
        category = "小吃 / 滷味"

    if any(k in combined for k in ("宵夜", "消夜", "深夜", "鹹酥雞", "串燒", "滷味")):
        meal_time = "宵夜"
    elif "早餐" in category:
        meal_time = "早餐"
    elif category in {"火鍋 / 湯鍋", "燒烤 / 串燒", "異國料理"}:
        meal_time = "晚餐"
    else:
        meal_time = "午餐"

    return meal_time, category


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
        return f"{fallback_region}（{float(lat):.5f}, {float(lon):.5f}）"
    return fallback_region


def _query_overpass(south: float, west: float, north: float, east: float) -> list[dict]:
    ql = f"""
    [out:json][timeout:15];
    (
      node["amenity"~"restaurant|fast_food|cafe|ice_cream|bar|food_court"]["name"]({south},{west},{north},{east});
      way["amenity"~"restaurant|fast_food|cafe|ice_cream|bar|food_court"]["name"]({south},{west},{north},{east});
      node["shop"~"bakery|pastry|confectionery|coffee|tea|beverages|ice_cream"]["name"]({south},{west},{north},{east});
      way["shop"~"bakery|pastry|confectionery|coffee|tea|beverages|ice_cream"]["name"]({south},{west},{north},{east});
    );
    out center 500;
    """
    for endpoint in OVERPASS_ENDPOINTS:
        try:
            resp = requests.post(endpoint, data={"data": ql}, headers=HEADERS, timeout=16)
            resp.raise_for_status()
            payload = resp.json()
            elements = payload.get("elements")
            if isinstance(elements, list) and elements:
                print(f"[scraper] Overpass ({endpoint}) 取得 {len(elements)} 筆")
                return elements
        except Exception as exc:
            print(f"[scraper] Overpass ({endpoint}) 失敗: {exc}")
            continue
    return []


def _query_nominatim_places(clean_region: str, south: float, west: float, north: float, east: float) -> list[dict]:
    """Overpass 失敗或無結果時的備援：透過 Nominatim 搜尋區域內餐飲地標"""
    district_match = re.search(r"(.+?[市縣].+?[區鎮鄉市])", clean_region)
    area = district_match.group(1) if district_match else clean_region
    keywords = [f"restaurant {area}", f"cafe {area}", f"美食 {area}", f"小吃 {area}"]
    collected: list[dict] = []

    for kw in keywords:
        try:
            url = (
                "https://nominatim.openstreetmap.org/search"
                f"?q={quote_plus(kw)}&format=jsonv2&addressdetails=1&limit=30"
                f"&viewbox={west},{north},{east},{south}&bounded=0&accept-language=zh-TW"
            )
            resp = requests.get(url, headers=HEADERS, timeout=8)
            resp.raise_for_status()
            rows = resp.json()
            if isinstance(rows, list):
                for r in rows:
                    name = (r.get("name") or "").strip()
                    if not name:
                        disp = (r.get("display_name") or "").split(",")[0].strip()
                        name = disp
                    if not name:
                        continue
                    collected.append({
                        "store_name": name,
                        "lat": r.get("lat"),
                        "lon": r.get("lon"),
                        "category_hint": r.get("type") or r.get("class") or "",
                        "address": r.get("display_name") or area,
                        "source": "OpenStreetMap 搜尋",
                    })
        except Exception as exc:
            print(f"[scraper] Nominatim 搜尋 ({kw}) 失敗: {exc}")
            continue

    print(f"[scraper] Nominatim 備援共取得 {len(collected)} 筆")
    return collected


def _clean_store_candidate(raw_title: str) -> str:
    cleaned = re.split(r"\s*[-–—|｜/／]\s*", (raw_title or "").strip())[0]
    cleaned = re.sub(r"\[[^\]]*\]|\([^)]*\)|【[^】]*】", "", cleaned).strip()
    if len(cleaned) < 2 or len(cleaned) > 28:
        return ""
    if any(w in cleaned for w in ("推薦", "必吃", "懶人包", "排行", "美食地圖", "精選", "分店", "評論")):
        return ""
    return cleaned


def _fallback_web_search(clean_region: str, lat: float | None = None, lon: float | None = None) -> list[dict]:
    district_match = re.search(r"(.+?[市縣].+?[區鎮鄉市])", clean_region)
    search_area = district_match.group(1) if district_match else clean_region
    query = f"{search_area} 美食 餐廳 店家"
    url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"

    found: list[dict] = []
    seen: set[str] = set()
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        for res in soup.select(".result"):
            title_el = res.select_one(".result__title")
            snippet_el = res.select_one(".result__snippet")
            title_text = title_el.get_text(" ", strip=True) if title_el else ""
            snippet_text = snippet_el.get_text(" ", strip=True) if snippet_el else ""
            name = _clean_store_candidate(title_text)
            if not name or name in seen:
                continue
            seen.add(name)

            meal_time, category = _classify_text(f"{name} {snippet_text}")
            found.append(
                normalize_restaurant(
                    {
                        "region": clean_region,
                        "meal_time": meal_time,
                        "category": category,
                        "store_name": name,
                        "recommended_food": snippet_text[:45] if snippet_text else "依現場菜單為主",
                        "price_range": "依店家標示",
                        "price_max": 0,
                        "business_hours": "依現場／地圖標示",
                        "address": search_area,
                        "lat": lat,
                        "lon": lon,
                        "source": "網頁搜尋備援",
                    }
                )
            )
            if len(found) >= 25:
                break
        print(f"[scraper] 網頁搜尋備援取得 {len(found)} 筆")
    except Exception as exc:
        print(f"[scraper] 網頁搜尋備援失敗: {exc}")
    return found


def run_scraper(region: str = "不限", lat: float | None = None, lon: float | None = None) -> dict:
    clean_region = (region or "").strip() or "目前位置"

    if lat is not None and lon is not None:
        south, west, north, east = _bbox_for_radius_km(float(lat), float(lon), radius_km=5.0)
    else:
        if clean_region in {"不限", "不限地點", "全部", "目前位置"}:
            return {
                "region": clean_region,
                "total": 0,
                "live_scraped": 0,
                "error": "請先定位或輸入具體地點再查詢店家。",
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
    seen: set[tuple[str, str]] = set()

    for el in elements:
        tags = el.get("tags") or {}
        store_name = (tags.get("name:zh") or tags.get("name") or "").strip()
        if not store_name:
            continue

        center = el.get("center") or {}
        s_lat = el.get("lat") if el.get("lat") is not None else center.get("lat")
        s_lon = el.get("lon") if el.get("lon") is not None else center.get("lon")

        amenity = (tags.get("amenity") or "").lower()
        shop = (tags.get("shop") or "").lower()
        zh_cuisine = _translate_cuisine(tags.get("cuisine") or "")
        meal_time, category = _classify_text(f"{store_name} {zh_cuisine}", amenity=amenity, shop=shop)
        food_hint = zh_cuisine if zh_cuisine else "依現場菜單為主"
        address = _format_osm_address(tags, clean_region, s_lat, s_lon)
        hours = (tags.get("opening_hours") or "").strip() or "依地圖／現場標示"

        norm_item = normalize_restaurant(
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
        coord_key = f"{float(s_lat):.4f},{float(s_lon):.4f}" if s_lat is not None and s_lon is not None else address
        uniq = (store_name, coord_key)
        if uniq not in seen:
            seen.add(uniq)
            items.append(norm_item)

    if not items:
        nom_rows = _query_nominatim_places(clean_region, south, west, north, east)
        for row in nom_rows:
            name = row["store_name"]
            meal_time, category = _classify_text(f"{name} {row.get('category_hint', '')}")
            norm_item = normalize_restaurant(
                {
                    "region": clean_region,
                    "meal_time": meal_time,
                    "category": category,
                    "store_name": name,
                    "recommended_food": _translate_cuisine(row.get("category_hint", "")) or "依現場菜單為主",
                    "price_range": "依店家標示",
                    "price_max": 0,
                    "business_hours": "依地圖／現場標示",
                    "address": row.get("address") or clean_region,
                    "lat": row.get("lat"),
                    "lon": row.get("lon"),
                    "source": row.get("source") or "OpenStreetMap 搜尋",
                }
            )
            uniq = (name, str(row.get("lat") or row.get("address") or ""))
            if uniq not in seen:
                seen.add(uniq)
                items.append(norm_item)

    if not items:
        items = _fallback_web_search(clean_region, lat=lat, lon=lon)

    merged_all = save_restaurants_cache(items, merge_existing=True)
    return {
        "region": clean_region,
        "total": len(items),
        "cached_total": len(merged_all),
        "live_scraped": len(items),
        "error": "" if items else f"目前地圖與網頁搜尋暫時未取得「{clean_region}」方圓約 5 公里內的店家資料。",
        "items": items,
    }