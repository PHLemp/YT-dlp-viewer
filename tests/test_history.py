import json

from src.history import HistoryStore


def test_roundtrip_and_max_entries(tmp_path):
    path = tmp_path / "history.json"
    store = HistoryStore(path, max_entries=3)
    for i in range(5):
        store.add({"id": str(i), "output": ""})
    assert [e["id"] for e in HistoryStore(path).all()] == ["2", "3", "4"]
    assert not (tmp_path / "history.json.tmp").exists()


def test_corrupted_file_is_backed_up_not_overwritten(tmp_path):
    path = tmp_path / "history.json"
    path.write_text("{not json", encoding="utf-8")
    store = HistoryStore(path)
    assert store.all() == []
    backups = list(tmp_path.glob("history.corrupt-*.json"))
    assert len(backups) == 1 and backups[0].read_text(encoding="utf-8") == "{not json"


def test_logs_are_truncated(tmp_path):
    path = tmp_path / "history.json"
    store = HistoryStore(path)
    store.add({"id": "a", "output": "x" * 50_000})
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert len(saved[0]["output"]) < 10_000


def test_delete_and_clear(tmp_path):
    store = HistoryStore(tmp_path / "history.json")
    store.add({"id": "a"})
    store.add({"id": "b"})
    store.delete("a")
    assert [e["id"] for e in store.all()] == ["b"]
    store.clear()
    assert HistoryStore(tmp_path / "history.json").all() == []
