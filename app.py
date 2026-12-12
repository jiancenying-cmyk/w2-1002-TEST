from io import BytesIO
import random
from flask import Flask, jsonify, render_template, request, send_file
from ai_recommender import generate_ai_recommendation
from data_store import CATEGORIES, MEAL_TIMES, get_all_restaurants
from exporter import save_excel_to_project
from scraper import run_scraper

app = Flask(__name__)


def filter_restaurants(
    meal_time: str = "",
    category: str = "",
    budget_max: str = "",
) -> tuple[list[dict], str]:
    all_items = get_all_restaurants()

    def apply_conds(items: list[dict], t: str, c: str, b: str) -> list[dict]:
        res = items
        if t and t != "不限":
            res = [r for r in res if r["meal_time"] == t]
        if c and c != "不限":
            res = [r for r in res if r["category"] == c]
        if b and b != "不限":
            try:
                limit = int(b)
                res = [r for r in res if r["price_max"] <= limit]
            except ValueError:
                pass
        return res

    # 第 1 層：完全符合所有條件
    exact = apply_conds(all_items, meal_time, category, budget_max)
    if exact:
        return exact, "exact"

    # 第 2 層：放寬預算上限，保留時段與類型
    relaxed_budget = apply_conds(all_items, meal_time, category, "不限")
    if relaxed_budget:
        return relaxed_budget, "relaxed_budget"

    # 第 3 層：保留時段與預算，放寬餐點類型
    relaxed_cat = apply_conds(all_items, meal_time, "不限", budget_max)
    if relaxed_cat:
        return relaxed_cat, "relaxed_category"

    # 第 4 層：放寬預算與類型，保留時段
    by_time = apply_conds(all_items, meal_time, "不限", "不限")
    if by_time:
        return by_time, "relaxed_time_and_cat"

    # 第 5 層：回傳全部店家
    return all_items, "fallback_all"


@app.route("/")
def index():
    return render_template(
        "index.html",
        meal_times=MEAL_TIMES,
        categories=CATEGORIES,
    )


@app.route("/api/spin", methods=["POST"])
def api_spin():
    payload = request.get_json(silent=True) or {}
    meal_time = payload.get("meal_time", "不限")

    if meal_time and meal_time != "不限":
        pool = [c for c in CATEGORIES if meal_time in c["times"]]
    else:
        pool = CATEGORIES

    chosen_category = random.choice(pool)
    candidates, _ = filter_restaurants(meal_time=meal_time, category=chosen_category["name"])
    if not candidates:
        candidates, _ = filter_restaurants(category=chosen_category["name"])
    if not candidates:
        candidates = get_all_restaurants()

    picked_store = random.choice(candidates)
    ai_note = generate_ai_recommendation(
        stores=[picked_store],
        meal_time=meal_time,
        category=chosen_category["name"],
        budget_max="不限",
    )
    return jsonify({
        "category": chosen_category["name"],
        "store": picked_store,
        "ai_recommendation": ai_note,
    })


@app.route("/api/search", methods=["POST"])
def api_search():
    payload = request.get_json(silent=True) or {}
    meal_time = payload.get("meal_time", "不限")
    category = payload.get("category", "不限")
    budget_max = payload.get("budget_max", "不限")

    matched, match_mode = filter_restaurants(
        meal_time=meal_time,
        category=category,
        budget_max=budget_max,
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
        "ai_recommendation": ai_note,
    })


@app.route("/api/scrape", methods=["POST"])
def api_scrape():
    payload = request.get_json(silent=True) or {}
    region = (payload.get("region") or "虎尾").strip() or "虎尾"
    summary = run_scraper(region=region)
    return jsonify({
        "message": f"已完成「{region}」爬蟲更新，共整理 {summary['total']} 筆店家資料（即時抓取 {summary['live_scraped']} 筆）。",
        "total": summary["total"],
        "live_scraped": summary["live_scraped"],
    })


@app.route("/api/export", methods=["POST"])
def api_export():
    payload = request.get_json(silent=True) or {}
    meal_time = payload.get("meal_time", "不限")
    category = payload.get("category", "不限")
    budget_max = payload.get("budget_max", "不限")

    matched, _ = filter_restaurants(
        meal_time=meal_time,
        category=category,
        budget_max=budget_max,
    )
    target_rows = matched if matched else get_all_restaurants()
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