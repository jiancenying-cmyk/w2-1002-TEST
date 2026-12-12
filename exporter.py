from io import BytesIO
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

BASE_DIR = Path(__file__).resolve().parent


def build_excel_bytes(stores: list[dict]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "美食推薦清單"

    headers = [
        "適合時段",
        "餐點類型",
        "店家名稱",
        "推薦食物",
        "價格區間",
        "營業時間",
        "地址",
        "Google Maps 導航連結",
    ]
    ws.append(headers)

    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font

    for s in stores:
        ws.append([
            s.get("meal_time", ""),
            s.get("category", ""),
            s.get("store_name", ""),
            s.get("recommended_food", ""),
            s.get("price_range", ""),
            s.get("business_hours", ""),
            s.get("address", ""),
            s.get("map_url", ""),
        ])

    col_widths = {
        "A": 12,
        "B": 24,
        "C": 24,
        "D": 28,
        "E": 16,
        "F": 18,
        "G": 32,
        "H": 48,
    }
    for col_letter, width in col_widths.items():
        ws.column_dimensions[col_letter].width = width

    output = BytesIO()
    wb.save(output)
    output.seek(0)
    return output.getvalue()


def save_excel_to_project(stores: list[dict], filename: str = "美食推薦清單.xlsx") -> tuple[bytes, Path]:
    excel_bytes = build_excel_bytes(stores)
    save_path = BASE_DIR / filename
    save_path.write_bytes(excel_bytes)
    return excel_bytes, save_path