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
        return "目前沒有符合條件的店家，建議放寬預算上限或選擇「不限」後再讓 AI 為你分析。"

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    budget_label = _format_budget_label(budget_max)
    top_stores = stores[:3]
    summary_lines = [
        (
            f"- {s['store_name']}（{s['meal_time']}｜{s['category']}｜"
            f"營業時間：{s.get('business_hours', '未標示')}｜{s['price_range']}｜招牌：{s['recommended_food']}）"
        )
        for s in top_stores
    ]

    meal_hint = ""
    if meal_time == "宵夜":
        meal_hint = "若為宵夜時段，請特別留意營業時間是否開到深夜，並考量份量與熱食口感。"
    elif budget_label != "不限":
        meal_hint = f"請優先考量符合「{budget_label}」預算上限的選項。"

    if api_key:
        try:
            from google import genai  # type: ignore

            client = genai.Client(api_key=api_key)
            prompt = (
                "你是繁體中文的校園美食推薦助手。請根據以下條件與候選店家，"
                "挑出最適合的 1～2 家並用簡短條列說明推薦理由（約 80～140 字，可適度提到營業時間與價格）：\n"
                f"時段：{meal_time}，類型：{category}，預算上限：{budget_label}\n"
                f"{meal_hint}\n"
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
    hours = best.get("business_hours", "未標示")
    reason_parts = [
        f"在「時段：{meal_time}、類型：{category}、預算：{budget_label}」條件下，優先推薦 **{best['store_name']}**。",
        f"主打「{best['recommended_food']}」，營業時間為 {hours}，價格落在 {best['price_range']}。",
    ]
    if meal_time == "宵夜":
        reason_parts.append("宵夜出門前建議再次確認當日營業時段與晚間供應狀況。")
    if len(top_stores) > 1:
        others = "、".join(s["store_name"] for s in top_stores[1:])
        reason_parts.append(f"若想換換口味，也可參考：{others}。")
    return " ".join(reason_parts)