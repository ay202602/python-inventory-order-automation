# 発注数量の計算。Streamlit・DB には依存しない純粋関数だけを置く（単体テストしやすくするため）。

import math
from dataclasses import dataclass
from datetime import date
from io import BytesIO
from pathlib import Path
from typing import cast

import pandas as pd
from openpyxl import load_workbook


@dataclass(frozen=True)
class OrderSheetLayout:
    """発注書雛形のセル位置。雛形を変えたらここを合わせる（値の根拠は docs/plan.md参照）。

    Attributes:
    template_path: 発注書ひな形Excelファイルパス
    supplier_cell: 宛名セル（A4:B4 結合のため左上セルに書く）
    date_cell: 発注日セル（B3:C3 結合。表示形式は雛形で設定済み）
    first_row: 明細の開始行
    max_rows: 明細の最大行数（9〜28行目）
    name_column: 品名列
    quantity_column: 数量列
    """

    template_path: Path = Path(__file__).parent / "templates" / "order_template.xlsx"
    supplier_cell: str = "A4"
    date_cell: str = "B3"
    first_row: int = 9
    max_rows: int = 20
    name_column: str = "B"
    quantity_column: str = "C"


def calc_order_quantity(shortage: int, order_unit: int) -> int:
    """不足数を発注単位の倍数に切り上げた発注数量を返す。不足数が0以下なら0（発注しない）。

    例: 不足12・発注単位10 → 20 または 不足10・発注単位10 → 10
    切り上げは ceil を使う。shortage / order_unit は float になるが、誤差は実用上出ない。

    根拠
    - 実測(Claude Codeにて検証): 不足数 9,007,199,254,740,992（約9千兆）以下では、整数だけの切り上げと全件一致した。
    - このアプリの数量はDBの整数（int4）で最大 2,147,483,647（約21億）。
    誤差が出始める数量の約400万分の1なので、float の誤差は起きない。
    """
    if order_unit < 1:
        raise ValueError(f"発注単位は1以上で指定してください: {order_unit}")

    if shortage <= 0:
        return 0

    return math.ceil(shortage / order_unit) * order_unit


def add_order_quantity(shortage_df: pd.DataFrame) -> pd.DataFrame:
    """不足一覧（extract_shortage の結果）に発注数量 order_quantity 列を付けて返す。

    元のDataFrameは変更しない。在庫 == 発注点の行（不足数0）は発注数量0で残す。
    """
    result = shortage_df.copy()

    result["order_quantity"] = [
        calc_order_quantity(shortage=shortage, order_unit=order_unit)
        # zipにて同じ行同士の値を組にして順に取り出す
        for shortage, order_unit in zip(result["shortage"], result["order_unit"])
    ]

    return result


def split_by_supplier(order_df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """発注数量が1以上の行だけを、発注先名ごとのDataFrameに分けて返す。対象がなければ空dict。"""
    target = cast(pd.DataFrame, order_df[order_df["order_quantity"] > 0])

    return {
        str(supplier_name): group.reset_index(drop=True)
        for supplier_name, group in target.groupby("supplier_name", sort=True)
    }


def build_order_workbook(supplier_name: str, order_date: date, items: pd.DataFrame) -> BytesIO:
    """雛形に宛名・発注日・明細（品名/数量）を書き込んだ発注書を、メモリ上のExcelとして返す。

    items は item_name と order_quantity 列を持つ。max_rows を超える場合は ValueError（複数ページ非対応）。
    No. は雛形の数式で自動採番されるので書かない。
    """
    layout = OrderSheetLayout()

    if len(items) > layout.max_rows:
        raise ValueError(f"明細が最大行数（{layout.max_rows}行）を超えています: {len(items)}行")

    workbook = load_workbook(layout.template_path)

    sheet = workbook.active

    if sheet is None:
        raise ValueError("雛形にシートがありません。")

    sheet[layout.supplier_cell] = supplier_name
    sheet[layout.date_cell] = order_date

    names: list[str] = items["item_name"].tolist()
    quantities: list[int] = items["order_quantity"].tolist()

    for offset, (name, quantity) in enumerate(zip(names, quantities)):
        row = layout.first_row + offset
        sheet[f"{layout.name_column}{row}"] = name
        sheet[f"{layout.quantity_column}{row}"] = int(quantity)

    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)

    return buffer
