from io import BytesIO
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


def _match_location(item: dict, location: str) -> bool:
    loc = (location or "").strip()
    if not loc or loc in {"不限", "不限地點", "全部", "目前位置"}:
        return True
    region_val = str(item.get("region", ""))
    addr_val = str(item.get("address", ""))
    return (loc in region_val) or (region_val in loc) or (loc in addr_val)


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

    if lat is not None and lon is not None and auto_fetch:
        summary = run_scraper(region=loc or "目前位置", lat=lat, lon=lon)
        fetched = summary.get("items") or []
        if fetched:
            return fetched, ""
        return [], summary.get("error", "")

    if not loc or loc in {"不限", "不限地點", "全部", "目前位置"}:
        return all_items, ""

    matched_loc = [r for r in all_items if _match_location(r, loc)]
    if matched_loc:
        return matched_loc, ""

    if auto_fetch:
        summary = run_scraper(region=loc, lat=lat, lon=lon)
        fetched = summary.get("items") or []
        return fetched, summary.get("error", "")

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
                "message": err_msg or f"目前在「{location}」地圖上查不到餐飲店家。",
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