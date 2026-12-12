import re
from urllib.parse import quote_plus
import requests
from bs4 import BeautifulSoup
from data_store import (
    CATEGORIES,
    DEFAULT_RESTAURANTS,
    default_hours_by_meal_time,
    normalize_restaurant,
    save_restaurants_cache,
)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-TW,zh;q=0.9,en;q=0.8",
}


def infer_meal_time(category_name: str, text: str = "") -> str:
    combined = f"{category_name} {text}"
    if "早餐" in category_name or "早餐" in combined:
        return "早餐"
    if "火鍋" in category_name or "異國" in category_name or "晚餐" in combined:
        return "晚餐"
    return "午餐"


def infer_price_max(category_name: str) -> int:
    price_map = {
        "中式早餐 / 傳統點心": 85,
        "西式早午餐": 150,
        "麵食類": 115,
        "飯類 / 便當": 135,
        "水餃 / 鍋貼 / 包子": 135,
        "健康餐 / 輕食": 155,
        "速食 / 炸物": 165,
        "小吃 / 滷味": 140,
        "火鍋 / 湯鍋": 240,
        "異國料理": 230,
    }
    return price_map.get(category_name, 130)


def fetch_duckduckgo_snippets(query: str, limit: int = 3) -> list[str]:
    url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=6)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        titles = [el.get_text(" ", strip=True) for el in soup.select(".result__title")]
        return titles[:limit]
    except Exception:
        return []


def run_scraper(region: str = "虎尾") -> dict:
    scraped_items: list[dict] = []
    seen_names: set[str] = set()

    for cat in CATEGORIES:
        cat_name = cat["name"]
        titles = fetch_duckduckgo_snippets(f"{region} {cat['short']} 美食 推薦", limit=2)
        for t in titles:
            clean_title = re.sub(r"\s*[-–|｜].*$", "", t).strip()
            if 2 <= len(clean_title) <= 24 and clean_title not in seen_names:
                seen_names.add(clean_title)
                meal_time = infer_meal_time(cat_name, clean_title)
                p_max = infer_price_max(cat_name)
                scraped_items.append(
                    normalize_restaurant(
                        {
                            "meal_time": meal_time,
                            "category": cat_name,
                            "store_name": clean_title,
                            "recommended_food": f"{cat['short']}招牌精選",
                            "price_range": f"${max(50, p_max - 45)} - ${p_max}",
                            "price_max": p_max,
                            "business_hours": default_hours_by_meal_time(meal_time),
                            "address": f"雲林縣{region}鎮市區",
                            "source": "網路爬蟲",
                        }
                    )
                )

    for base in DEFAULT_RESTAURANTS:
        if base["store_name"] not in seen_names:
            seen_names.add(base["store_name"])
            scraped_items.append(normalize_restaurant(base))

    save_restaurants_cache(scraped_items)
    live_count = sum(1 for item in scraped_items if item.get("source") == "網路爬蟲")
    return {
        "total": len(scraped_items),
        "live_scraped": live_count,
        "items": scraped_items,
    }