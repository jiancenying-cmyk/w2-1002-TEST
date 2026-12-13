from io import BytesIO
import random
from flask import Flask, jsonify, render_template, request, send_file
from ai_recommender import generate_ai_recommendation
from data_store import (
    CATEGORIES,
    MEAL_TIMES,
    build_region_starter_restaurants,
    get_all_restaurants,
)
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
        if meal_time == "宵夜":
            fallback = [c for c in CATEGORIES if c.get("name") not in {"早餐", "早午餐"}]
            if fallback:
                return fallback
    return list(CATEGORIES)


def _match_location(item: dict, location: str) -> bool:
    loc = (location or "").strip()
    if not loc or loc in {"不限", "不限地點", "全部"}:
        return True
    region_val = str(item.get("region", ""))
    addr_val = str(item.get("address", ""))
    return (loc in region_val) or (region_val in loc) or (loc in addr_val)


def _get_location_pool(location: str) -> list[dict]:
    loc = (location or "").strip()
    all_items = get_all_restaurants()
    if not loc or loc in {"不限", "不限地點", "全部"}:
        return all_items
    matched_loc = [r for r in all_items if _match_location(r, loc)]
    if matched_loc:
        return matched_loc
    return build_region_starter_restaurants(loc)


def filter_restaurants(
    meal_time: str = "",
    category: str = "",
    budget_max: str = "",
    location: str = "",
    min_results: int = 6,
) -> tuple[list[dict], str]:
    base_items = _get_location_pool(location)

    def apply_conds(items: list[dict], t: str, c: str, b: str) -> list[dict]:
        res = items
        if t and t != "不限":
            res = [r for r in res if r.get("meal_time") == t]
        if c and c != "不限":
            res = [r for r in res if r.get("category") == c]
        if b and b != "不限":
            try:
                limit = int(b)
                res = [r for r in res if int(r.get("price_max", 0)) <= limit]
            except (ValueError, TypeError):
                pass
        return res

    exact = apply_conds(base_items, meal_time, category, budget_max)
    if exact:
        merged: list[dict] = []
        seen_keys: set[tuple[str, str]] = set()

        def add_unique(rows: list[dict]) -> None:
            for r in rows:
                key = (str(r.get("store_name", "")), str(r.get("address", "")))
                if key not in seen_keys:
                    seen_keys.add(key)
                    merged.append(r)

        add_unique(exact)
        if len(merged) < min_results:
            add_unique(apply_conds(base_items, meal_time, category, "不限"))
        if len(merged) < min_results:
            add_unique(apply_conds(base_items, meal_time, "不限", budget_max))
        if len(merged) < min_results:
            add_unique(apply_conds(base_items, meal_time, "不限", "不限"))
        if len(merged) < min_results:
            add_unique(apply_conds(base_items, "不限", "不限", budget_max))
        if len(merged) < min_results:
            add_unique(base_items)

        mode = "exact" if len(exact) >= min_results else "enriched"
        return merged, mode

    relaxed_budget = apply_conds(base_items, meal_time, category, "不限")
    if relaxed_budget:
        return relaxed_budget, "relaxed_budget"

    relaxed_cat = apply_conds(base_items, meal_time, "不限", budget_max)
    if relaxed_cat:
        return relaxed_cat, "relaxed_category"

    by_time = apply_conds(base_items, meal_time, "不限", "不限")
    if by_time:
        return by_time, "relaxed_time_and_cat"

    if budget_max and budget_max != "不限":
        by_budget = apply_conds(base_items, "不限", "不限", budget_max)
        if by_budget:
            return by_budget, "relaxed_time_and_category_to_budget"

    return base_items, "fallback_all"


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

    pool = _get_category_pool(meal_time)
    if not pool:
        pool = [{"name": "不限", "times": _ensure_meal_times()}]

    valid_pairs: list[tuple[dict, list[dict]]] = []
    for cat in pool:
        cat_name = cat.get("name", "不限")
        matched, mode = filter_restaurants(
            meal_time=meal_time,
            category=cat_name,
            budget_max=budget_max,
            location=location,
        )
        if matched and mode in ("exact", "enriched", "relaxed_category"):
            valid_pairs.append((cat, matched))

    if valid_pairs:
        chosen_category, candidates = random.choice(valid_pairs)
        match_mode = "exact"
    else:
        chosen_category = random.choice(pool)
        cat_name = chosen_category.get("name", "不限")
        candidates, match_mode = filter_restaurants(
            meal_time=meal_time,
            category=cat_name,
            budget_max=budget_max,
            location=location,
        )
        if not candidates:
            candidates = _get_location_pool(location)
            match_mode = "fallback_all"

    picked_store = random.choice(candidates)
    ai_note = generate_ai_recommendation(
        stores=[picked_store],
        meal_time=meal_time,
        category=chosen_category.get("name", "不限"),
        budget_max=budget_max,
    )
    return jsonify({
        "category": chosen_category.get("name", "不限"),
        "budget_max": budget_max,
        "location": location,
        "match_mode": match_mode,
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

    matched, match_mode = filter_restaurants(
        meal_time=meal_time,
        category=category,
        budget_max=budget_max,
        location=location,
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
        "location": location,
        "ai_recommendation": ai_note,
    })


@app.route("/api/scrape", methods=["POST"])
def api_scrape():
    payload = request.get_json(silent=True) or {}
    region = (payload.get("region") or payload.get("location") or "不限").strip() or "不限"
    summary = run_scraper(region=region)
    return jsonify({
        "message": f"已完成「{summary['region']}」美食更新，共整理 {summary['total']} 筆資料（即時抓取 {summary['live_scraped']} 筆）。",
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

    matched, _ = filter_restaurants(
        meal_time=meal_time,
        category=category,
        budget_max=budget_max,
        location=location,
    )
    target_rows = matched if matched else _get_location_pool(location)
    excel_bytes, saved_path = save_excel_to_project(target_rows, "美食推薦清單.xlsx")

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