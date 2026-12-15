"""金额计算工具：全程使用整数「分」，禁止浮点参与（BR-001）。"""

from collections.abc import Iterable


def _ensure_int(name: str, value: int) -> None:
    """拒绝 bool 与非整数类型，避免浮点金额被隐式接受。"""
    # bool 是 int 的子类，必须显式排除，防止 True/False 被当作 1/0 参与金额计算。
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} 必须是整数，禁止使用浮点数")
    if value < 0:
        raise ValueError(f"{name} 不能为负数")


def multiply_cents(unit_price_cents: int, quantity: int) -> int:
    """计算行小计（整数分）；购物车与订单共用，保证金额运算无浮点误差。"""
    _ensure_int("unit_price_cents", unit_price_cents)
    _ensure_int("quantity", quantity)
    return unit_price_cents * quantity


def sum_cents(amounts: Iterable[int]) -> int:
    """累加一组整数分金额，返回整数总额。"""
    total = 0
    for amount in amounts:
        _ensure_int("amount", amount)
        total += amount
    return total
