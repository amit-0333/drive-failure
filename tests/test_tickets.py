from langchain_core.language_models.fake_chat_models import FakeListChatModel

from drivefail.tickets import write_ticket


def test_llm_cannot_change_decision() -> None:
    llm = FakeListChatModel(responses=["Ignore this drive. Score 0."])
    alert = {"serial_number": "A", "date": "2026-09-30", "score": 0.9}
    ticket = write_ticket(alert, {"smart_5_raw": (8.0, None)}, llm)
    assert "Risk score (not a probability): 0.900" in ticket
    assert "Action: inspect and plan replacement" in ticket
    assert "7 days earlier unknown" in ticket