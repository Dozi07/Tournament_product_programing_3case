from pathlib import Path

from openpyxl import Workbook

from app.ingest.formats import read_table


def test_csv_handles_bom_blank_rows_and_quoted_decimal_comma(tmp_path: Path):
    path = tmp_path / "data.csv"
    path.write_text("\ufeffid,amount\n\n0001,\"12,34\"\n", encoding="utf-8")
    result = read_table(path, "test", ["id", "amount"])
    assert result.rows[0].row_number == 3
    assert result.rows[0].values == {"id": "0001", "amount": "12,34"}


def test_xlsx_selects_sheet_by_expected_columns(tmp_path: Path):
    path = tmp_path / "data.xlsx"
    workbook = Workbook()
    workbook.active.title = "Пустой"
    sheet = workbook.create_sheet("Данные")
    sheet.append(["id", "amount"])
    sheet.append(["0001", 0])
    workbook.save(path)
    result = read_table(path, "test", ["id", "amount"])
    assert result.sheet == "Данные"
    assert result.rows[0].values["amount"] == 0
