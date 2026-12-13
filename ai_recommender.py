import os


def _format_budget_label(budget_max: str) -> str:
    cleaned = str(budget_max or "不限").strip()
    if not cleaned or cleaned == "不限":
        return "不限"
    if cleaned.isdigit():
        return f"${cleaned} 元以下"
    return cleaned


def generate_ai_recommendation(
    stores: list[dict],
    meal_time: str = "不限",
    category: str = "不限",
    budget_max: str = "不限",
) -> str:
    if not stores:
        return "目前此地點與條件下查無符合的店家，建議切換地點或放寬時段／類型條件。"

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    budget_label = _format_budget_label(budget_max)
    top_stores = stores[:3]
    summary_lines = [
        (
            f"- {s['store_name']}（{s['meal_time']}｜{s['category']}｜"
            f"營業時間：{s.get('business_hours', '依地圖／現場標示')}｜{s['price_range']}｜地址：{s['address']}）"
        )
        for s in top_stores
    ]

    if api_key:
        try:
            from google import genai  # type: ignore

            client = genai.Client(api_key=api_key)
            prompt = (
                "你是繁體中文的美食推薦助手。請根據以下條件與地圖查詢到的候選店家，"
                "挑出 1～2 家並用簡短條列說明推薦理由（約 80～140 字，不可捏造未提供的價格或菜單）：\n"
                f"時段：{meal_time}，類型：{category}，預算上限：{budget_label}\n"
                "候選店家：\n" + "\n".join(summary_lines)
            )
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
            )
            if response and getattr(response, "text", None):
                return response.text.strip()
        except Exception:
            pass

    best = top_stores[0]
    return (
        f"在「地點：{best['region']}、時段：{meal_time}、類型：{category}、預算：{budget_label}」條件下，"
        f"推薦 **{best['store_name']}**（地址：{best['address']}，營業時間：{best.get('business_hours', '依地圖／現場標示')}）。"
        f"出發前可點選 Google Maps 連結確認最新營業與菜單資訊。"
    )