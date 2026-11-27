import pytest

import orders
import stock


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
