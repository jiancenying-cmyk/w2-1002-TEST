from io import BytesIO
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

BASE_DIR = Path(__file__).resolve().parent


def build_excel_bytes(stores: list[dict]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "美食推薦清單"

    headers = [
        "適合時段",
        "餐點類型",
        "店家名稱",
        "菜色／標籤",
        "價格區間",
        "營業時間",
        "地址",
        "資料來源",
        "Google Maps 導航連結",
    ]
    ws.append(headers)

    header_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    body_align = Alignment(vertical="center", wrap_text=True)

    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = header_align

    for s in stores:
        ws.append([
            s.get("meal_time", ""),
            s.get("category", ""),
            s.get("store_name", ""),
            s.get("recommended_food", ""),
            s.get("price_range", ""),
            s.get("business_hours", ""),
            s.get("address", ""),
            s.get("source", ""),
            s.get("map_url", ""),
        ])

    for row in ws.iter_rows(min_row=2, max_row=ws.max_row, min_col=1, max_col=len(headers)):
        for cell in row:
            cell.alignment = body_align

    col_widths = {
        "A": 12,
        "B": 24,
        "C": 26,
        "D": 24,
        "E": 16,
        "F": 20,
        "G": 34,
        "H": 16,
        "I": 48,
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
    try:
        save_path.write_bytes(excel_bytes)
    except OSError:
        pass
    return excel_bytes, save_path