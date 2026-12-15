"""TEST-025：金额计算全程为整数分，禁止浮点参与（BR-001）。"""

from decimal import Decimal

import pytest

from app.core.money import multiply_cents, sum_cents


@pytest.mark.unit
def test_multiply_cents_returns_exact_integer() -> None:
    # 单价 199.00 元 × 3 件 = 597.00 元（59700 分），结果必须是纯 int。
    result = multiply_cents(19900, 3)
    assert result == 59700
    assert type(result) is int

    # 大额整数乘法不产生浮点精度误差。
    large = multiply_cents(9_999_999_999, 99)
    assert large == 989_999_999_901
    assert type(large) is int


@pytest.mark.unit
def test_sum_cents_returns_exact_integer_total() -> None:
    # 0.1 + 0.2 的浮点陷阱在整数分口径下不存在。
    subtotals = [100, 200, 59700]
    total = sum_cents(subtotals)
    assert total == 60000
    assert type(total) is int


@pytest.mark.unit
def test_sum_cents_empty_is_zero() -> None:
    assert sum_cents([]) == 0


@pytest.mark.unit
@pytest.mark.parametrize("bad_value", [19.9, 1.0, Decimal("10.5"), "100", True])
def test_multiply_cents_rejects_non_integer_amounts(bad_value: object) -> None:
    # 浮点、Decimal、字符串、bool 都不能被隐式当作金额参与计算。
    with pytest.raises(TypeError):
        multiply_cents(bad_value, 2)  # type: ignore[arg-type]

    with pytest.raises(TypeError):
        multiply_cents(100, bad_value)  # type: ignore[arg-type]


@pytest.mark.unit
def test_multiply_cents_rejects_negative_values() -> None:
    with pytest.raises(ValueError):
        multiply_cents(-100, 1)
    with pytest.raises(ValueError):
        multiply_cents(100, -1)


@pytest.mark.unit
@pytest.mark.parametrize("bad_value", [19.9, Decimal("1.1"), True])
def test_sum_cents_rejects_non_integer_amounts(bad_value: object) -> None:
    with pytest.raises(TypeError):
        sum_cents([100, bad_value])  # type: ignore[list-item]
