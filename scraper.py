import re
from urllib.parse import quote_plus
import requests
from bs4 import BeautifulSoup
from data_store import (
    CATEGORIES,
    build_region_starter_restaurants,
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

LATE_NIGHT_KEYWORDS = ("宵夜", "消夜", "鹹酥雞", "鹽酥雞", "滷味", "豆漿", "燒餅", "深夜", "半夜", "串燒")


def infer_meal_time(category_name: str, text: str = "", times: list[str] | None = None) -> str:
    combined = f"{category_name} {text}"
    if any(kw in combined for kw in LATE_NIGHT_KEYWORDS):
        return "宵夜"
    if times == ["宵夜"]:
        return "宵夜"
    if "早餐" in category_name or "早餐" in combined:
        return "早餐"
    if "火鍋" in category_name or "異國" in category_name or "燒烤" in category_name or "晚餐" in combined:
        return "晚餐"
    return "午餐"


def infer_price_max(category_name: str, meal_time: str = "") -> int:
    price_map = {
        "中式早餐 / 傳統點心": 95 if meal_time == "宵夜" else 85,
        "西式早午餐": 150,
        "麵食類": 120 if meal_time == "宵夜" else 115,
        "飯類 / 便當": 135,
        "水餃 / 鍋貼 / 包子": 135,
        "健康餐 / 輕食": 155,
        "速食 / 炸物": 135 if meal_time == "宵夜" else 165,
        "小吃 / 滷味": 120 if meal_time == "宵夜" else 140,
        "火鍋 / 湯鍋": 220 if meal_time == "宵夜" else 240,
        "異國料理": 230,
        "飲料 / 手搖 / 咖啡": 80,
        "甜點 / 冰品 / 豆花": 80,
        "燒烤 / 串燒": 250 if meal_time == "宵夜" else 320,
        "丼飯 / 日式料理": 210,
        "泰式 / 越式 / 南洋料理": 195,
    }
    return price_map.get(category_name, 130)


def fetch_duckduckgo_snippets(query: str, limit: int = 4) -> list[str]:
    url = f"https://html.duckduckgo.com/html/?q={quote_plus(query)}"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=6)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        titles = [el.get_text(" ", strip=True) for el in soup.select(".result__title")]
        return titles[:limit]
    except Exception:
        return []


def _append_from_titles(
    titles: list[str],
    cat: dict,
    region: str,
    seen_names: set[str],
    scraped_items: list[dict],
    forced_meal_time: str = "",
) -> None:
    cat_name = cat["name"]
    for t in titles:
        clean_title = re.sub(r"\s*[-–|｜].*$", "", t).strip()
        if 2 <= len(clean_title) <= 24 and clean_title not in seen_names:
            seen_names.add(clean_title)
            meal_time = forced_meal_time or infer_meal_time(
                cat_name, clean_title, times=cat.get("times")
            )
            p_max = infer_price_max(cat_name, meal_time=meal_time)
            scraped_items.append(
                normalize_restaurant(
                    {
                        "region": region,
                        "meal_time": meal_time,
                        "category": cat_name,
                        "store_name": clean_title,
                        "recommended_food": f"{cat['short']}招牌精選",
                        "price_range": f"${max(35, p_max - 45)} - ${p_max}",
                        "price_max": p_max,
                        "business_hours": default_hours_by_meal_time(meal_time),
                        "address": f"{region} 美食周邊",
                        "source": "網路爬蟲",
                    }
                )
            )


def run_scraper(region: str = "不限") -> dict:
    clean_region = (region or "").strip() or "不限"
    scraped_items: list[dict] = []
    seen_names: set[str] = set()

    if clean_region not in {"不限", "不限地點", "全部"}:
        for cat in CATEGORIES:
            titles = fetch_duckduckgo_snippets(f"{clean_region} {cat['short']} 美食 推薦", limit=4)
            _append_from_titles(titles, cat, clean_region, seen_names, scraped_items)

            if "宵夜" in cat.get("times", []):
                night_titles = fetch_duckduckgo_snippets(
                    f"{clean_region} {cat['short']} 宵夜 推薦", limit=4
                )
                _append_from_titles(
                    night_titles,
                    cat,
                    clean_region,
                    seen_names,
                    scraped_items,
                    forced_meal_time="宵夜",
                )

    for base in build_region_starter_restaurants(clean_region):
        if base["store_name"] not in seen_names:
            seen_names.add(base["store_name"])
            scraped_items.append(normalize_restaurant(base))

    save_restaurants_cache(scraped_items)
    live_count = sum(1 for item in scraped_items if item.get("source") == "網路爬蟲")
    return {
        "region": clean_region,
        "total": len(scraped_items),
        "live_scraped": live_count,
        "items": scraped_items,
    }