import pytest

from finance_tools import calculate_loan_repayment


def test_zero_interest_loan_is_principal_divided_by_months():
    result = calculate_loan_repayment(120_000, 0, 12)

    assert result["monthly_emi"] == 10_000
    assert result["total_repayment"] == 120_000
    assert result["total_interest"] == 0


def test_fixed_rate_loan_calculates_monthly_emi_and_interest():
    result = calculate_loan_repayment(120_000, 12, 12)

    assert result["monthly_emi"] == pytest.approx(10_661.85, abs=0.01)
    assert result["total_repayment"] > 120_000
    assert result["total_interest"] == pytest.approx(
        result["total_repayment"] - 120_000
    )


@pytest.mark.parametrize(
    ("principal", "rate", "months"),
    [(-1, 5, 12), (100_000, -1, 12), (100_000, 5, 0), (100_000, 5, 1.5)],
)
def test_invalid_loan_inputs_are_rejected(principal, rate, months):
    with pytest.raises(ValueError):
        calculate_loan_repayment(principal, rate, months)
