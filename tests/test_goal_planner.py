from goal_planner import build_purchase_goal_plan, is_purchase_goal_question


def test_three_month_car_request_gets_a_plan_without_invented_costs():
    question = "Give me plan for 3 months I want to buy a car"

    answer = build_purchase_goal_plan(question)

    assert is_purchase_goal_question(question)
    assert "Three-month action plan" in answer
    assert "Month 1" in answer
    assert "Month 2" in answer
    assert "Month 3" in answer
    assert "on-road budget" in answer
    assert "divide (on-road budget minus current car savings) by 3" in answer
    assert "INR 12" not in answer


def test_purchase_plan_calculates_only_from_user_supplied_budget_and_savings():
    answer = build_purchase_goal_plan(
        "I want to buy a car in 3 months. Budget INR 12 lakh, I have INR 2 lakh saved."
    )

    assert "Stated all-in purchase budget: **INR 1,200,000**" in answer
    assert "Savings already set aside: **INR 200,000**" in answer
    assert "For a cash purchase, amount still to save: **INR 1,000,000**" in answer
    assert "about **INR 333,333 per month**" in answer


def test_purchase_plan_can_include_selected_cashflow_with_a_caveat():
    answer = build_purchase_goal_plan(
        "Plan to buy a car in three months",
        monthly_cashflow_remainder=20_000,
        history_days=90,
    )

    assert "INR 20,000 per month" in answer
    assert "rough cash-flow signal" in answer


def test_non_purchase_question_does_not_get_a_purchase_plan():
    assert build_purchase_goal_plan("How much did I spend on groceries?") is None


def test_purchase_plan_rejects_invalid_month_range():
    answer = build_purchase_goal_plan("I want to buy a car in 0 months")

    assert "between 1 and 120 months" in answer
