from io import BytesIO
import math
import random
from flask import Flask, jsonify, render_template, request, send_file
from ai_recommender import generate_ai_recommendation
from data_store import CATEGORIES, MEAL_TIMES, get_all_restaurants
from exporter import save_excel_to_project
from scraper import run_scraper

app = Flask(__name__)


def _ensure_meal_times() -> list[str]:
    times = list(MEAL_TIMES) if MEAL_TIMES else ["早餐", "午餐", "晚餐"]
    if "宵夜" not in times:
        times.append("宵夜")
    return times


def _get_category_pool(meal_time: str) -> list[dict]:
    if not CATEGORIES:
        return []
    if meal_time and meal_time != "不限":
        matched = [c for c in CATEGORIES if meal_time in c.get("times", [])]
        if matched:
            return matched
    return list(CATEGORIES)


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _match_location(
    item: dict,
    location: str,
    lat: float | None = None,
    lon: float | None = None,
    radius_km: float = 5.0,
) -> bool:
    loc = (location or "").strip()
    if not loc or loc in {"不限", "不限地點", "全部", "目前位置"}:
        if lat is None or lon is None:
            return True

    if lat is not None and lon is not None:
        try:
            s_lat = item.get("lat")
            s_lon = item.get("lon")
            if s_lat is not None and s_lon is not None and str(s_lat).strip() != "" and str(s_lon).strip() != "":
                if _haversine_km(float(lat), float(lon), float(s_lat), float(s_lon)) <= radius_km:
                    return True
        except (ValueError, TypeError):
            pass

    if not loc or loc in {"不限", "不限地點", "全部", "目前位置"}:
        return False

    region_val = str(item.get("region", "")).strip()
    addr_val = str(item.get("address", "")).strip()

    # 若 loc 包含縣市鄉鎮區，也比對鄉鎮市區層級
    short_loc = loc
    for suffix in ("路", "街", "巷", "弄", "號", "段"):
        if suffix in short_loc:
            idx = short_loc.find(suffix)
            # 保留到鄉鎮市區為止
            for town_suffix in ("區", "鎮", "鄉", "市"):
                t_idx = short_loc.find(town_suffix)
                if t_idx != -1:
                    short_loc = short_loc[: t_idx + 1]
                    break
            break

    candidates = [c for c in (loc, short_loc) if c]
    for target in candidates:
        if (
            (region_val and (target in region_val or region_val in target))
            or (addr_val and target in addr_val)
        ):
            return True
    return False


def _parse_coords(payload: dict) -> tuple[float | None, float | None]:
    try:
        lat = payload.get("lat")
        lon = payload.get("lon")
        if lat is not None and lon is not None and str(lat).strip() != "" and str(lon).strip() != "":
            return float(lat), float(lon)
    except (ValueError, TypeError):
        pass
    return None, None


def _get_location_pool(
    location: str,
    lat: float | None = None,
    lon: float | None = None,
    auto_fetch: bool = True,
) -> tuple[list[dict], str]:
    loc = (location or "").strip()
    all_items = get_all_restaurants()

    if (not loc or loc in {"不限", "不限地點", "全部", "目前位置"}) and (lat is None or lon is None):
        return all_items, ""

    # 1. 先從本地快取找符合地點或 5 公里範圍的真實店家
    cached_matched = [
        r for r in all_items if _match_location(r, loc, lat=lat, lon=lon, radius_km=5.0)
    ]
    if cached_matched:
        return cached_matched, ""

    # 2. 快取沒有才呼叫抓取器即時查詢並累積進快取
    if auto_fetch:
        summary = run_scraper(region=loc or "目前位置", lat=lat, lon=lon)
        fetched = summary.get("items") or []
        if fetched:
            return fetched, ""
        return [], summary.get("error", "")

    return [], f"尚未取得「{loc}」的店家資料，請先點選「查詢此地店家」。"


def filter_restaurants(
    meal_time: str = "",
    category: str = "",
    budget_max: str = "",
    location: str = "",
    lat: float | None = None,
    lon: float | None = None,
) -> tuple[list[dict], str, str]:
    base_items, fetch_msg = _get_location_pool(location, lat=lat, lon=lon, auto_fetch=True)
    if not base_items:
        return [], "empty", fetch_msg

    res = base_items
    if meal_time and meal_time != "不限":
        res = [r for r in res if r.get("meal_time") == meal_time]
    if category and category != "不限":
        res = [r for r in res if r.get("category") == category]
    if budget_max and budget_max != "不限":
        try:
            limit = int(budget_max)
            res = [r for r in res if int(r.get("price_max", 0)) in (0,) or int(r.get("price_max", 0)) <= limit]
        except (ValueError, TypeError):
            pass

    if res:
        return res, "exact", ""
    return [], "no_match", ""


@app.route("/")
def index():
    return render_template(
        "index.html",
        meal_times=_ensure_meal_times(),
        categories=CATEGORIES,
    )


@app.route("/api/spin", methods=["POST"])
def api_spin():
    payload = request.get_json(silent=True) or {}
    meal_time = str(payload.get("meal_time", "不限")).strip() or "不限"
    budget_max = str(payload.get("budget_max", "不限")).strip() or "不限"
    location = str(payload.get("location", "不限")).strip() or "不限"
    lat, lon = _parse_coords(payload)

    pool = _get_category_pool(meal_time)
    if not pool:
        pool = [{"name": "小吃 / 滷味", "times": _ensure_meal_times()}]

    valid_pairs: list[tuple[dict, list[dict]]] = []
    for cat in pool:
        cat_name = cat.get("name", "不限")
        matched, mode, _ = filter_restaurants(
            meal_time=meal_time,
            category=cat_name,
            budget_max=budget_max,
            location=location,
            lat=lat,
            lon=lon,
        )
        if matched and mode == "exact":
            valid_pairs.append((cat, matched))

    note_prefix = ""
    if valid_pairs:
        chosen_category, candidates = random.choice(valid_pairs)
        picked_store = random.choice(candidates)
    else:
        fallback_items, _, err_msg = filter_restaurants(
            meal_time="不限",
            category="不限",
            budget_max="不限",
            location=location,
            lat=lat,
            lon=lon,
        )
        if not fallback_items:
            return jsonify({
                "category": "",
                "budget_max": budget_max,
                "location": location,
                "match_mode": "empty",
                "store": None,
                "message": err_msg or f"目前在「{location}」約 5 公里內查不到餐飲店家。",
                "ai_recommendation": "",
            })
        picked_store = random.choice(fallback_items)
        chosen_category = {"name": picked_store.get("category", "小吃 / 滷味")}
        note_prefix = f"（該區「{meal_time}」標籤較少，已改從附近店家抽出）"

    ai_note = generate_ai_recommendation(
        stores=[picked_store],
        meal_time=meal_time,
        category=chosen_category.get("name", "不限"),
        budget_max=budget_max,
    )
    if note_prefix:
        ai_note = f"{note_prefix}\n{ai_note}"

    return jsonify({
        "category": chosen_category.get("name", "不限"),
        "budget_max": budget_max,
        "location": location,
        "match_mode": "exact" if valid_pairs else "relaxed",
        "store": picked_store,
        "ai_recommendation": ai_note,
    })


@app.route("/api/search", methods=["POST"])
def api_search():
    payload = request.get_json(silent=True) or {}
    meal_time = str(payload.get("meal_time", "不限")).strip() or "不限"
    category = str(payload.get("category", "不限")).strip() or "不限"
    budget_max = str(payload.get("budget_max", "不限")).strip() or "不限"
    location = str(payload.get("location", "不限")).strip() or "不限"
    lat, lon = _parse_coords(payload)

    matched, match_mode, err_msg = filter_restaurants(
        meal_time=meal_time,
        category=category,
        budget_max=budget_max,
        location=location,
        lat=lat,
        lon=lon,
    )
    ai_note = generate_ai_recommendation(
        stores=matched,
        meal_time=meal_time,
        category=category,
        budget_max=budget_max,
    )
    return jsonify({
        "results": matched,
        "match_mode": match_mode,
        "message": err_msg,
        "location": location,
        "ai_recommendation": ai_note,
    })


@app.route("/api/scrape", methods=["POST"])
def api_scrape():
    payload = request.get_json(silent=True) or {}
    region = (payload.get("region") or payload.get("location") or "不限").strip() or "不限"
    lat, lon = _parse_coords(payload)
    summary = run_scraper(region=region, lat=lat, lon=lon)
    msg = summary.get("error") or (
        f"已完成「{summary['region']}」地圖查詢，共取得 {summary['total']} 筆店家資料。"
    )
    return jsonify({
        "message": msg,
        "total": summary["total"],
        "live_scraped": summary["live_scraped"],
    })


@app.route("/api/export", methods=["POST"])
def api_export():
    payload = request.get_json(silent=True) or {}
    meal_time = str(payload.get("meal_time", "不限")).strip() or "不限"
    category = str(payload.get("category", "不限")).strip() or "不限"
    budget_max = str(payload.get("budget_max", "不限")).strip() or "不限"
    location = str(payload.get("location", "不限")).strip() or "不限"
    lat, lon = _parse_coords(payload)

    matched, _, _ = filter_restaurants(
        meal_time=meal_time,
        category=category,
        budget_max=budget_max,
        location=location,
        lat=lat,
        lon=lon,
    )
    excel_bytes, saved_path = save_excel_to_project(matched, "美食推薦清單.xlsx")

    response = send_file(
        BytesIO(excel_bytes),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=saved_path.name,
    )
    response.headers["X-Saved-Path"] = str(saved_path)
    return response


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)