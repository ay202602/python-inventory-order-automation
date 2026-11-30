import datetime

import pandas as pd
import pytest
from openpyxl import load_workbook

import orders
import stock

# 発注書テストで使う発注日
ORDER_DATE = datetime.date(2026, 11, 29)

# 発注書テストで使うセル位置設定（orders.build_order_workbook が使うデフォルトと同じ値）
LAYOUT = orders.OrderSheetLayout()


def _row(item_id: int, current_stock: int, reorder_point: int = 10, order_unit: int = 10) -> dict:
    return {
        "item_id": item_id,
        "item_name": "item_name",
        "supplier_name": "supplier",
        "reorder_point": reorder_point,
        "order_unit": order_unit,
        "current_stock": current_stock,
    }


@pytest.mark.parametrize(
    ("shortage", "order_unit", "expected"),
    [
        (12, 10, 20),  # 端数は切り上げ
        (10, 10, 10),  # ちょうど倍数ならそのまま
        (1, 10, 10),  # 最小の不足でも1単位
        (25, 10, 30),
        (0, 10, 0),  # 不足なし
        (-3, 10, 0),  # マイナスも発注しない
        (7, 1, 7),  # 発注単位1ならそのまま
    ],
)
def test_calc_order_quantity(shortage: int, order_unit: int, expected: int):
    """不足数を発注単位の倍数に切り上げる"""
    assert orders.calc_order_quantity(shortage=shortage, order_unit=order_unit) == expected


@pytest.mark.parametrize("order_unit", [0, -10])
def test_calc_order_quantity_rejects_invalid_unit(order_unit: int):
    """発注単位が1未満ならエラー"""
    with pytest.raises(ValueError):
        orders.calc_order_quantity(shortage=5, order_unit=order_unit)


def test_add_order_quantity_adds_column_without_changing_input():
    """order_quantity 列が付き、元のDataFrame（extract_shortageのdf）は変更されない"""
    shortage_df = stock.extract_shortage(
        stock.to_stock_df([_row(item_id=1, current_stock=0), _row(item_id=2, current_stock=10)])
    )

    result = orders.add_order_quantity(shortage_df)

    # 発注数量が 不足10→10、不足0（在庫=発注点）→0 であること
    assert result["order_quantity"].tolist() == [10, 0]

    # 引数の shortage_df が書き換えられていないこと（order_quantity 列が増えていない）
    assert "order_quantity" not in shortage_df.columns


def test_add_order_quantity_rounds_up_by_order_unit():
    """発注単位ごとに切り上げられる（不足12・単位10 → 20）"""
    shortage_df = stock.extract_shortage(
        stock.to_stock_df([_row(item_id=1, current_stock=3, reorder_point=15, order_unit=10)])
    )

    assert orders.add_order_quantity(shortage_df)["order_quantity"].tolist() == [20]


def test_add_order_quantity_keeps_column_when_empty():
    """不足が0件でも order_quantity 列を保つ"""
    shortage_df = stock.extract_shortage(stock.to_stock_df([_row(item_id=1, current_stock=11)]))

    result = orders.add_order_quantity(shortage_df)

    # 結果が0件であること
    assert result.empty

    # order_quantity 列が存在すること
    assert "order_quantity" in result.columns


def _order_df(rows: list[tuple[str, str, int]]) -> pd.DataFrame:
    """(発注先, 備品名, 発注数量) のリストから発注対象のDataFrameを作る"""
    return pd.DataFrame(rows, columns=["supplier_name", "item_name", "order_quantity"])


def test_split_by_supplier_excludes_zero_and_groups():
    """発注数量0は除外され、発注先ごとに分かれる"""
    df = _order_df([("A社", "ペン", 10), ("B社", "紙", 20), ("A社", "糊", 0), ("A社", "針", 5)])

    result = orders.split_by_supplier(df)

    # 発注先が A社・B社の順に分かれていること
    assert list(result) == ["A社", "B社"]

    # A社の明細から発注数量0の「糊」が除外されていること
    assert result["A社"]["item_name"].tolist() == ["ペン", "針"]


def test_split_by_supplier_empty():
    """対象がなければ空dict"""
    assert orders.split_by_supplier(_order_df([("A社", "ペン", 0)])) == {}


def test_build_order_workbook_writes_cells():
    """宛名・発注日・品名・数量が所定のセルに入る"""
    items = _order_df([("A社", "ペン", 10), ("A社", "紙", 20)])

    buffer = orders.build_order_workbook(supplier_name="A社", order_date=ORDER_DATE, items=items)
    sheet = load_workbook(buffer).active

    # シートが取得できていること
    assert sheet is not None

    # 宛名・発注日が所定のセルに入っていること
    assert sheet[LAYOUT.supplier_cell].value == "A社"
    assert sheet[LAYOUT.date_cell].value == datetime.datetime(2026, 11, 29)

    # 品名・数量が明細開始行から順に入っていること
    assert sheet["B9"].value == "ペン"
    assert sheet["C9"].value == 10
    assert sheet["B10"].value == "紙"
    assert sheet["C10"].value == 20


def test_build_order_workbook_max_rows():
    """最大行数ちょうどは出力でき、超えると ValueError"""
    ok = _order_df([("A社", f"品{i}", 1) for i in range(LAYOUT.max_rows)])

    buffer = orders.build_order_workbook(supplier_name="A社", order_date=ORDER_DATE, items=ok)
    sheet = load_workbook(buffer).active

    # シートが取得できていること
    assert sheet is not None

    last_row = LAYOUT.first_row + LAYOUT.max_rows - 1

    # 最終行（明細開始行 + 最大行数 - 1）まで書き込まれていること
    assert sheet[f"{LAYOUT.name_column}{last_row}"].value == f"品{LAYOUT.max_rows - 1}"
    assert sheet[f"{LAYOUT.quantity_column}{last_row}"].value == 1

    # 最終行の次の行には書き込まれていないこと
    assert sheet[f"{LAYOUT.name_column}{last_row + 1}"].value is None

    too_many = _order_df([("A社", f"品{i}", 1) for i in range(LAYOUT.max_rows + 1)])

    with pytest.raises(ValueError):
        orders.build_order_workbook(supplier_name="A社", order_date=ORDER_DATE, items=too_many)


def test_build_order_workbook_keeps_template_unchanged():
    """雛形ファイルは書き換わらない"""
    before = LAYOUT.template_path.read_bytes()

    orders.build_order_workbook(supplier_name="A社", order_date=ORDER_DATE, items=_order_df([("A社", "ペン", 1)]))

    assert LAYOUT.template_path.read_bytes() == before
