"""JSON persistence for active searches and seen item IDs."""

import json
import os
import uuid
import logging
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger(__name__)

MAX_SEEN_IDS = 10_000


class SearchStore:
    """Manages persistent storage of searches and seen item IDs."""

    def __init__(self, filepath: str):
        """Initialize store with filepath.

        Args:
            filepath: Path to JSON file for persistence.
        """
        self._filepath = filepath
        self._searches: dict[str, dict] = {}
        self._seen_ids: dict[str, list[int]] = {}

    def load(self) -> None:
        """Load searches and seen IDs from JSON file.

        Handles missing or corrupt files gracefully.
        """
        if not os.path.exists(self._filepath):
            logger.debug(f"Store file {self._filepath} does not exist, starting fresh")
            return

        try:
            with open(self._filepath, "r", encoding="utf-8") as f:
                data = json.load(f)

            self._searches = data.get("searches", {})
            # Convert lists back to lists (they're stored as lists in JSON)
            self._seen_ids = {k: list(v) for k, v in data.get("seen_ids", {}).items()}
            logger.debug(f"Loaded {len(self._searches)} searches from {self._filepath}")
        except (json.JSONDecodeError, IOError) as e:
            logger.warning(f"Failed to load store from {self._filepath}: {e}. Starting fresh.")
            self._searches = {}
            self._seen_ids = {}

    def save(self) -> None:
        """Save searches and seen IDs to JSON file with atomic write.

        Uses atomic rename (os.replace) to prevent corruption.
        """
        tmp_path = self._filepath + ".tmp"
        data = {
            "searches": self._searches,
            "seen_ids": {k: list(v) for k, v in self._seen_ids.items()},
        }

        try:
            # Ensure directory exists
            Path(self._filepath).parent.mkdir(parents=True, exist_ok=True)

            # Write to temporary file
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)

            # Atomic rename
            os.replace(tmp_path, self._filepath)
            logger.debug(f"Saved store to {self._filepath}")
        except IOError as e:
            logger.error(f"Failed to save store to {self._filepath}: {e}")
            # Clean up temp file if it exists
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            raise

    def add_search(self, keyword: str, price_max: float, channel_id: int) -> str:
        """Add a new search.

        Args:
            keyword: Search keyword.
            price_max: Maximum price filter.
            channel_id: Discord channel ID.

        Returns:
            UUID string for the search.
        """
        search_id = str(uuid.uuid4())
        self._searches[search_id] = {
            "keyword": keyword,
            "price_max": price_max,
            "channel_id": channel_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        self._seen_ids[search_id] = []
        logger.debug(f"Added search {search_id}: {keyword}")
        return search_id

    def remove_search(self, search_id: str) -> bool:
        """Remove a search by ID.

        Args:
            search_id: UUID of the search to remove.

        Returns:
            True if search was found and removed, False otherwise.
        """
        if search_id in self._searches:
            del self._searches[search_id]
            if search_id in self._seen_ids:
                del self._seen_ids[search_id]
            logger.debug(f"Removed search {search_id}")
            return True
        return False

    def list_searches(self) -> list[dict]:
        """List all searches.

        Returns:
            List of search dicts with 'id' field included.
        """
        return [
            {**search, "id": search_id}
            for search_id, search in self._searches.items()
        ]

    def get_search(self, search_id: str) -> dict | None:
        """Get a search by ID.

        Args:
            search_id: UUID of the search.

        Returns:
            Search dict with 'id' field, or None if not found.
        """
        if search_id in self._searches:
            return {**self._searches[search_id], "id": search_id}
        return None

    def mark_seen(self, search_id: str, item_id: int) -> None:
        """Mark an item as seen for a search.

        Maintains FIFO order and evicts oldest IDs when exceeding MAX_SEEN_IDS.

        Args:
            search_id: UUID of the search.
            item_id: Item ID to mark as seen.
        """
        if search_id not in self._seen_ids:
            self._seen_ids[search_id] = []

        # Avoid duplicates
        if item_id not in self._seen_ids[search_id]:
            self._seen_ids[search_id].append(item_id)

            # FIFO eviction: remove oldest if exceeds limit
            if len(self._seen_ids[search_id]) > MAX_SEEN_IDS:
                self._seen_ids[search_id].pop(0)

    def is_seen(self, search_id: str, item_id: int) -> bool:
        """Check if an item has been seen for a search.

        Args:
            search_id: UUID of the search.
            item_id: Item ID to check.

        Returns:
            True if item has been seen, False otherwise.
        """
        if search_id not in self._seen_ids:
            return False
        return item_id in self._seen_ids[search_id]

    def get_seen_ids(self, search_id: str) -> set[int]:
        """Get all seen IDs for a search.

        Args:
            search_id: UUID of the search.

        Returns:
            Set of seen item IDs (empty set if search not found).
        """
        if search_id not in self._seen_ids:
            return set()
        return set(self._seen_ids[search_id])
