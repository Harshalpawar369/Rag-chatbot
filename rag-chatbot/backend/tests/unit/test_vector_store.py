from app.services import vector_store


class FakeIndex:
    def __init__(self):
        self.calls = []

    def delete(self, ids, namespace):
        assert all(isinstance(i, str) for i in ids)
        self.calls.append((list(ids), namespace))


def test_delete_uses_deterministic_string_ids_in_batches(monkeypatch):
    fake = FakeIndex()
    monkeypatch.setattr(vector_store, "_index", lambda: fake)
    vector_store._delete_doc_sync("user-1", "doc-9", 1200)
    assert [len(ids) for ids, _ in fake.calls] == [500, 500, 200]
    assert fake.calls[0][0][0] == "doc-9#0" and fake.calls[2][0][-1] == "doc-9#1199"
    assert {ns for _, ns in fake.calls} == {"user-1"}
