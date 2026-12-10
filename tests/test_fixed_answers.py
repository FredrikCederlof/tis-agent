"""Identity fixed answers must not swallow real school questions."""

from tis_agent.agent_config import (
    DEFAULT_FIXED_ANSWERS,
    AgentConfig,
    _parse_fixed_answers,
    match_fixed_answer,
)


def _config() -> AgentConfig:
    return AgentConfig(
        system_prompt="test",
        fixed_answers=_parse_fixed_answers(DEFAULT_FIXED_ANSWERS),
    )


def test_identity_questions_still_match():
    config = _config()
    for question in (
        "Who are you?",
        "what is tina",
        "Hi, who are you?",
        "please who created you",
    ):
        matched = match_fixed_answer(question, config)
        assert matched is not None, question


def test_longer_questions_are_not_identity_replies():
    config = _config()
    for question in (
        "Who are you supposed to email to report an absence?",
        "What are you supposed to bring on the first day?",
        "What are you meant to do if your child is sick?",
        "Who is Tina Smith, the PYP teacher?",
    ):
        assert match_fixed_answer(question, config) is None, question


def test_punctuation_only_pattern_does_not_match_every_question():
    config = AgentConfig(
        system_prompt="test",
        fixed_answers=_parse_fixed_answers(
            [
                {
                    "key": "blank",
                    "enabled": True,
                    "patterns": ["???"],
                    "en": "This should never be the answer.",
                }
            ]
        ),
    )
    assert match_fixed_answer("What time does school start?", config) is None
