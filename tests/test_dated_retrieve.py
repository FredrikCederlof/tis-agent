"""Tests for dated retrieval across calendar + handbook/bulletin/web."""

from datetime import date
from unittest.mock import MagicMock, patch

from tis_agent.ask import (
    Evidence,
    format_no_school_days_reply,
    format_schedule_reply,
    has_non_calendar_context,
    is_rotation_day,
    is_school_start_question,
    retrieve,
    select_dated_evidence,
)
from tis_agent.temporal import parse_temporal


TODAY = date(2026, 8, 28)


def _q(text: str):
    return parse_temporal(text, today=TODAY)


def _ev(**kwargs) -> Evidence:
    defaults = dict(
        content="",
        section_title=None,
        page_start=1,
        page_end=1,
        document_title="Community Handbook 2026-2027",
        similarity=0.5,
        source_type="handbook",
        start_date=None,
        end_date=None,
    )
    defaults.update(kwargs)
    return Evidence(**defaults)


def test_rotation_day_is_not_a_special_event():
    item = _ev(
        content="Event: Day 3\nStarts: 2026-08-28 (all day)",
        section_title="Day 3",
        document_title="TIS Parent Calendar",
        source_type="calendar",
        start_date=TODAY,
        end_date=TODAY,
        similarity=0.99,
    )
    assert is_rotation_day(item)
    reply = format_schedule_reply([item], _q("What's happening today?"), "en")
    assert "Nothing special on the parent calendar" in reply
    assert "Day 3" not in reply


def test_select_dated_evidence_keeps_bulletin_about_todays_event():
    temporal = _q("Hi. Is there anything special happening at school today?")
    calendar = _ev(
        content="Event: Hope and Dreams\nStarts: 2026-08-28 (all day)",
        section_title="Hope and Dreams",
        document_title="TIS Parent Calendar",
        source_type="calendar",
        start_date=TODAY,
        end_date=TODAY,
        similarity=0.4,
    )
    bulletin = _ev(
        content=(
            "Hopes and Dreams conferences take place on Friday 28 August. "
            "There is no school for students that day."
        ),
        section_title=None,
        document_title="TIS Weekly Bulletin 2026-08-28",
        source_type="bulletin",
        similarity=0.55,
        start_date=TODAY,
        end_date=TODAY,
    )
    handbook = _ev(
        content="If your child is going to be absent, submit an attendance excusal on Toddle.",
        document_title="Community Handbook 2026-2027",
        source_type="handbook",
        similarity=0.7,
    )
    selected = select_dated_evidence([handbook, bulletin, calendar], temporal)
    titles = {item.document_title for item in selected}
    assert "TIS Parent Calendar" in titles
    assert "TIS Weekly Bulletin 2026-08-28" in titles
    assert "Community Handbook 2026-2027" not in titles
    assert has_non_calendar_context(selected)


def test_undated_handbook_included_when_it_names_todays_event():
    temporal = _q("What's happening today?")
    calendar = _ev(
        content="Event: Hope and Dreams\nStarts: 2026-08-28 (all day)",
        section_title="Hope and Dreams",
        document_title="TIS Parent Calendar",
        source_type="calendar",
        start_date=TODAY,
        end_date=TODAY,
        similarity=0.99,
    )
    handbook = _ev(
        content=(
            "Hope & Dreams is a conference between parents and homeroom teachers. "
            "Students do not attend school on Hopes and Dreams day."
        ),
        document_title="Community Handbook 2026-2027",
        source_type="handbook",
        similarity=0.45,
    )
    selected = select_dated_evidence([calendar, handbook], temporal)
    assert any(item.source_type == "handbook" for item in selected)
    assert has_non_calendar_context(selected)


def test_bulletin_with_todays_date_is_kept_without_calendar() -> None:
    temporal = _q("What's happening today?")
    bulletin = _ev(
        content="Hopes and Dreams conferences are Friday 28 August in homeroom.",
        document_title="TIS Weekly Bulletin 2026-08-28",
        source_type="bulletin",
        similarity=0.6,
        start_date=TODAY,
        end_date=TODAY,
    )
    selected = select_dated_evidence([bulletin], temporal)
    assert selected
    assert selected[0].source_type == "bulletin"
    assert has_non_calendar_context(selected)


def test_school_start_question_is_detected() -> None:
    assert is_school_start_question("What time does school start?")
    assert not is_school_start_question("What time is Hope and Dreams?")


def _calendar_event(title: str, day: date, *, event_type: str, off: bool) -> Evidence:
    session = "no" if off else "yes"
    return Evidence(
        content=(
            f"Event: {title}\nStarts: {day.isoformat()} (all day)\n"
            f"Day kind: {event_type}\nStudents in session: {session}"
        ),
        section_title=title,
        page_start=1,
        page_end=1,
        document_title="TIS Parent Calendar",
        similarity=0.99,
        source_type="calendar",
        start_date=day,
        end_date=day,
        event_type=event_type,
    )


def test_january_days_off_keeps_holiday_after_many_calendar_events() -> None:
    """A busy month must not drop Winter Break just because retrieve used to keep 12 rows."""
    today = date(2026, 12, 19)
    question = "Student free days in January"
    temporal = parse_temporal(question, today=today)
    assert temporal.schedule_intent == "list_no_school_days"
    assert temporal.date_range is not None
    assert temporal.date_range.start == date(2027, 1, 1)

    sports = [
        _calendar_event(
            f"HS Boys Basketball {index}",
            date(2027, 1, 13 + (index % 10)),
            event_type="special_event",
            off=False,
        )
        for index in range(16)
    ]
    winter_break = Evidence(
        content=(
            "Event: Winter Break\nStarts: 2026-12-19 (all day)\n"
            "Ends: 2027-01-10 (all day)\nDay kind: holiday\nStudents in session: no"
        ),
        section_title="Winter Break",
        page_start=1,
        page_end=1,
        document_title="TIS Parent Calendar",
        similarity=0.99,
        source_type="calendar",
        start_date=date(2026, 12, 19),
        end_date=date(2027, 1, 10),
        event_type="holiday",
    )
    pd_day = _calendar_event(
        "Professional Development Day (No Student Day)",
        date(2027, 1, 11),
        event_type="no_student_day",
        off=True,
    )
    # Holidays last: the old 12-row cap kept the sports events and dropped these.
    calendar_hits = [*sports, winter_break, pd_day]

    settings = MagicMock()
    settings.handbook_title = "Community Handbook 2026-2027"

    with (
        patch("tis_agent.ask._calendar_retrieve", return_value=(calendar_hits, True)),
        patch("tis_agent.ask._date_retrieve", return_value=([], True)),
        patch("tis_agent.ask._attach_source_types", side_effect=lambda _settings, items: items),
        patch(
            "tis_agent.ask.filter_eligible_knowledge_evidence",
            side_effect=lambda items, **_kwargs: items,
        ),
    ):
        result = retrieve(settings, question, temporal=temporal, today=today)

    titles = {item.section_title for item in result.evidence}
    assert "Winter Break" in titles
    assert "Professional Development Day (No Student Day)" in titles
    reply = format_no_school_days_reply(result.evidence, temporal, "en")
    assert "Winter Break" in reply
    assert "Professional Development Day" in reply
    assert "No student-free days or holidays marked" not in reply
