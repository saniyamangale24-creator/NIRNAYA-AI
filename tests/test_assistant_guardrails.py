from assistant_guardrails import (
    GREETING_ANSWER,
    OUT_OF_SCOPE_ANSWER,
    add_grounding_rules,
    is_financial_question,
    is_greeting,
)


def test_recognizes_common_financial_questions():
    assert is_financial_question("How much did I spend on groceries?")
    assert is_financial_question("Can I apply for a housing scheme?")
    assert is_financial_question("Give me plan for 3 months I want to buy a car")


def test_unrelated_question_does_not_match_finance_scope():
    assert not is_financial_question("Who won the football match yesterday?")
    assert "will not guess" in OUT_OF_SCOPE_ANSWER


def test_greeting_is_handled_without_a_model_call():
    assert is_greeting("  Hello! ")
    assert "answer will appear" in GREETING_ANSWER


def test_grounding_rules_precede_the_existing_prompt():
    prompt = add_grounding_rules("User question: How much did I spend?")
    assert prompt.index("Never invent amounts") < prompt.index("User question:")
