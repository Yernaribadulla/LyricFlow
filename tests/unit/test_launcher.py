from backend.app.version import VERSION
from desktop.launcher import server_conflict


def test_old_server_is_not_silently_reused():
    assert "Завершите старый" in server_conflict({"version": "0.2.0"}, False)
    assert server_conflict({}, True)
    assert not server_conflict({"version": VERSION, "desktop_available": True}, False)


def test_headless_server_cannot_supply_desktop_window():
    assert "без настольного окна" in server_conflict({"version": VERSION}, False)
    assert not server_conflict({"version": VERSION}, True)
