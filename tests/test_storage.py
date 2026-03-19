"""Tests for storage.store module — TDD RED phase."""

import json
import pytest
from pathlib import Path
from storage.store import SearchStore


class TestAddSearch:
    """Test adding searches to the store."""

    def test_add_search_returns_uuid_and_appears_in_list(self, tmp_path):
        """Add a search → returns UUID string → appears in list_searches()."""
        store = SearchStore(str(tmp_path / "store.json"))
        store.load()

        search_id = store.add_search(keyword="nike", price_max=50.0, channel_id=123456789)

        assert isinstance(search_id, str)
        assert len(search_id) > 0

        searches = store.list_searches()
        assert len(searches) == 1
        assert searches[0]["id"] == search_id
        assert searches[0]["keyword"] == "nike"
        assert searches[0]["price_max"] == 50.0
        assert searches[0]["channel_id"] == 123456789

    def test_add_multiple_searches_all_appear(self, tmp_path):
        """Add 2 searches → list_searches() returns 2 items."""
        store = SearchStore(str(tmp_path / "store.json"))
        store.load()

        id1 = store.add_search(keyword="nike", price_max=50.0, channel_id=111)
        id2 = store.add_search(keyword="adidas", price_max=75.0, channel_id=222)

        searches = store.list_searches()
        assert len(searches) == 2
        assert any(s["id"] == id1 and s["keyword"] == "nike" for s in searches)
        assert any(s["id"] == id2 and s["keyword"] == "adidas" for s in searches)


class TestRemoveSearch:
    """Test removing searches from the store."""

    def test_remove_search_by_id(self, tmp_path):
        """Add search → remove by ID → list is empty."""
        store = SearchStore(str(tmp_path / "store.json"))
        store.load()

        search_id = store.add_search(keyword="nike", price_max=50.0, channel_id=123)
        assert len(store.list_searches()) == 1

        result = store.remove_search(search_id)
        assert result is True
        assert len(store.list_searches()) == 0

    def test_remove_nonexistent_returns_false(self, tmp_path):
        """remove_search("nonexistent-id") → returns False."""
        store = SearchStore(str(tmp_path / "store.json"))
        store.load()

        result = store.remove_search("nonexistent-id-12345")
        assert result is False


class TestGetSearch:
    """Test retrieving individual searches."""

    def test_get_search_returns_correct(self, tmp_path):
        """Add search → get by ID → correct keyword/price_max."""
        store = SearchStore(str(tmp_path / "store.json"))
        store.load()

        search_id = store.add_search(keyword="nike", price_max=50.0, channel_id=123)
        search = store.get_search(search_id)

        assert search is not None
        assert search["keyword"] == "nike"
        assert search["price_max"] == 50.0
        assert search["channel_id"] == 123

    def test_get_nonexistent_returns_none(self, tmp_path):
        """get_search("nonexistent-id") → returns None."""
        store = SearchStore(str(tmp_path / "store.json"))
        store.load()

        result = store.get_search("nonexistent-id-12345")
        assert result is None


class TestSeenIds:
    """Test marking and checking seen item IDs."""

    def test_mark_seen_and_is_seen(self, tmp_path):
        """mark_seen(search_id, item_id=123) → is_seen(search_id, 123) returns True."""
        store = SearchStore(str(tmp_path / "store.json"))
        store.load()

        search_id = store.add_search(keyword="nike", price_max=50.0, channel_id=123)

        store.mark_seen(search_id, item_id=123)
        assert store.is_seen(search_id, 123) is True
        assert store.is_seen(search_id, 999) is False

    def test_get_seen_ids_returns_set(self, tmp_path):
        """get_seen_ids(search_id) → returns set of seen IDs."""
        store = SearchStore(str(tmp_path / "store.json"))
        store.load()

        search_id = store.add_search(keyword="nike", price_max=50.0, channel_id=123)
        store.mark_seen(search_id, item_id=111)
        store.mark_seen(search_id, item_id=222)

        seen = store.get_seen_ids(search_id)
        assert isinstance(seen, set)
        assert seen == {111, 222}

    def test_get_seen_ids_nonexistent_search_returns_empty_set(self, tmp_path):
        """get_seen_ids("nonexistent-id") → returns empty set."""
        store = SearchStore(str(tmp_path / "store.json"))
        store.load()

        seen = store.get_seen_ids("nonexistent-id-12345")
        assert isinstance(seen, set)
        assert len(seen) == 0


class TestFifoEviction:
    """Test FIFO eviction when seen IDs exceed MAX_SEEN_IDS."""

    def test_fifo_eviction_at_limit(self, tmp_path):
        """Add 10_001 seen IDs → oldest is gone, newest is present, len == 10_000."""
        store = SearchStore(str(tmp_path / "store.json"))
        store.load()

        search_id = store.add_search(keyword="nike", price_max=50.0, channel_id=123)

        # Add 10_001 items
        for i in range(10_001):
            store.mark_seen(search_id, item_id=i)

        seen = store.get_seen_ids(search_id)
        assert len(seen) == 10_000
        assert 0 not in seen  # oldest should be evicted
        assert 10_000 in seen  # newest should be present


class TestRobustness:
    """Test robustness: first run, corrupt files, round-trip persistence."""

    def test_first_run_no_crash(self, tmp_path):
        """SearchStore("/nonexistent/path/store.json").load() → doesn't crash."""
        store = SearchStore(str(tmp_path / "nonexistent" / "store.json"))
        store.load()  # should not raise

        assert len(store.list_searches()) == 0

    def test_corrupt_file_graceful(self, tmp_path):
        """Write "not json" to file → SearchStore(path).load() → doesn't raise, empty store."""
        store_path = tmp_path / "store.json"
        store_path.write_text("not json at all {{{")

        store = SearchStore(str(store_path))
        store.load()  # should not raise

        assert len(store.list_searches()) == 0

    def test_round_trip_persistence(self, tmp_path):
        """Add searches + seen IDs → save() → new SearchStore(same path) → load() → data intact."""
        store_path = str(tmp_path / "store.json")

        # First store: add data
        store1 = SearchStore(store_path)
        store1.load()
        id1 = store1.add_search(keyword="nike", price_max=50.0, channel_id=111)
        id2 = store1.add_search(keyword="adidas", price_max=75.0, channel_id=222)
        store1.mark_seen(id1, item_id=1001)
        store1.mark_seen(id1, item_id=1002)
        store1.mark_seen(id2, item_id=2001)
        store1.save()

        # Second store: load same file
        store2 = SearchStore(store_path)
        store2.load()

        searches = store2.list_searches()
        assert len(searches) == 2

        search1 = store2.get_search(id1)
        assert search1["keyword"] == "nike"
        assert store2.get_seen_ids(id1) == {1001, 1002}

        search2 = store2.get_search(id2)
        assert search2["keyword"] == "adidas"
        assert store2.get_seen_ids(id2) == {2001}

    def test_atomic_write_no_tmp_file_left(self, tmp_path):
        """After save(), file is valid JSON and no .tmp file left behind."""
        store_path = str(tmp_path / "store.json")

        store = SearchStore(store_path)
        store.load()
        store.add_search(keyword="nike", price_max=50.0, channel_id=123)
        store.save()

        # Check .tmp file doesn't exist
        assert not Path(store_path + ".tmp").exists()

        # Check main file is valid JSON
        with open(store_path, "r") as f:
            data = json.load(f)
        assert "searches" in data
        assert "seen_ids" in data
