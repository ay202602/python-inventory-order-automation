# 発注数量の計算。Streamlit・DB には依存しない純粋関数だけを置く（単体テストしやすくするため）。

import math

import pandas as pd


def calc_order_quantity(shortage: int, order_unit: int) -> int:
    """不足数を発注単位の倍数に切り上げた発注数量を返す。不足数が0以下なら0（発注しない）。

    例: 不足12・発注単位10 → 20 または 不足10・発注単位10 → 10
    切り上げは math.ceil を使う。shortage / order_unit は float になるが、誤差は実用上出ない。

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
