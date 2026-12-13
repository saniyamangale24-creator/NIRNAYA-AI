from scheme_guidance import build_scheme_recommendation, is_scheme_question


def test_detects_scheme_question_without_financial_terms():
    assert is_scheme_question("Which scheme I can apply?")


def test_scheme_answer_suggests_official_routes_and_uses_transaction_snapshot():
    answer = build_scheme_recommendation(
        "Which scheme can I apply for?",
        cashflow={"income": 427500, "expenses": 323299, "savings": 104201},
    )

    assert "myScheme" in answer
    assert "JanSamarth" in answer
    assert "PMAY-U 2.0" in answer
    assert "₹427,500.00" in answer
    assert "₹323,299.00" in answer
    assert "not annual household income or proof of scheme eligibility" in answer


def test_housing_question_gets_pmay_guidelines():
    answer = build_scheme_recommendation("Which housing scheme can I apply for?")

    assert "PMAY-U 2.0 Interest Subsidy Scheme" in answer
    assert "https://pmay-urban.gov.in/pmay-u-2.0-guidelines" in answer
