"""Integration tests: wiring main.py + cross-module flows."""

import os
import sys
import tempfile
from dataclasses import dataclass
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from storage.store import SearchStore


# === Mock VintedItem (same shape as vinted.models.VintedItem) ===


@dataclass
class FakeItem:
    id: int = 100
    title: str = "Nike Air Max"
    price_amount: float = 35.0
    price_currency: str = "EUR"
    url: str = "https://www.vinted.fr/items/100"
    photo_url: str | None = "https://images.vinted.net/photo.jpg"
    size_title: str | None = "42"
    brand_title: str | None = "Nike"
    seller_name: str = "seller1"
    seller_profile_url: str = "https://www.vinted.fr/member/1"


# ============================================================
# 1. main.py importability
# ============================================================


class TestMainImportable:
    def test_main_importable(self):
        """main.main should be importable without side effects."""
        from main import main

        assert callable(main)


# ============================================================
# 2. Missing DISCORD_TOKEN → sys.exit(1)
# ============================================================


class TestEnvValidation:
    def test_env_missing_discord_token_exits(self, monkeypatch):
        """Without DISCORD_TOKEN, main() must exit with code 1."""
        monkeypatch.delenv("DISCORD_TOKEN", raising=False)
        monkeypatch.delenv("DISCORD_CHANNEL_ID", raising=False)

        from main import main

        with pytest.raises(SystemExit) as exc_info:
            main()
        assert exc_info.value.code == 1


# ============================================================
# 3. Full flow: first poll seeds seen IDs (silent), second poll no new
# ============================================================


class TestFullFlowSilentFirstPoll:
    async def test_full_flow_search_then_poll(self):
        """First poll seeds seen IDs silently; second poll with same items → no notifications."""
        with tempfile.TemporaryDirectory() as tmpdir:
            store = SearchStore(os.path.join(tmpdir, "test.json"))
            search_id = store.add_search("nike", 50.0, 99999)

            mock_session = MagicMock()
            mock_bot = MagicMock()
            mock_channel = MagicMock(send=AsyncMock())
            mock_bot.get_channel.return_value = mock_channel

            items = [FakeItem(id=1), FakeItem(id=2)]

            with patch("discord_bot.poller.search_items", new_callable=AsyncMock) as mock_search:
                mock_search.return_value = items

                from discord_bot.poller import PollingTask

                poller = PollingTask(store=store, session=mock_session, bot=mock_bot)

                search_dict = {
                    "id": search_id,
                    "keyword": "nike",
                    "price_max": 50.0,
                    "channel_id": 99999,
                }

                # First poll: silent seeding — no notifications
                await poller._poll_search(search_dict)
                mock_channel.send.assert_not_called()

                # Verify IDs were seeded
                assert store.is_seen(search_id, 1)
                assert store.is_seen(search_id, 2)

                # Second poll with same items → still no notifications (all already seen)
                await poller._poll_search(search_dict)
                mock_channel.send.assert_not_called()


# ============================================================
# 4. Full flow: new item after first poll → notification sent
# ============================================================


class TestFullFlowNewItemNotification:
    async def test_full_flow_new_item_notification(self):
        """After first poll seeds IDs, a new item triggers a notification embed."""
        with tempfile.TemporaryDirectory() as tmpdir:
            store = SearchStore(os.path.join(tmpdir, "test.json"))
            search_id = store.add_search("nike", 50.0, 99999)

            # Pre-seed seen IDs (simulate post-first-poll state)
            store.mark_seen(search_id, 1)
            store.mark_seen(search_id, 2)

            mock_session = MagicMock()
            mock_bot = MagicMock()
            mock_channel = MagicMock(send=AsyncMock())
            mock_bot.get_channel.return_value = mock_channel

            # Return 3 items: 2 already seen + 1 new
            items = [FakeItem(id=1), FakeItem(id=2), FakeItem(id=3, title="New Jordans")]

            with patch("discord_bot.poller.search_items", new_callable=AsyncMock) as mock_search:
                mock_search.return_value = items

                from discord_bot.poller import PollingTask

                poller = PollingTask(store=store, session=mock_session, bot=mock_bot)

                search_dict = {
                    "id": search_id,
                    "keyword": "nike",
                    "price_max": 50.0,
                    "channel_id": 99999,
                }

                await poller._poll_search(search_dict)

                # Only item 3 is new → exactly 1 send call
                mock_channel.send.assert_called_once()

                # Verify the embed was passed
                call_kwargs = mock_channel.send.call_args
                assert "embed" in call_kwargs.kwargs

                # Item 3 now marked as seen
                assert store.is_seen(search_id, 3)


# ============================================================
# 5. store.save() called after poll loop cycle
# ============================================================


class TestStoreSavedAfterPollCycle:
    async def test_store_saved_after_poll_cycle(self):
        """After _poll_loop() completes, store.save() must be called."""
        with tempfile.TemporaryDirectory() as tmpdir:
            store = SearchStore(os.path.join(tmpdir, "test.json"))
            search_id = store.add_search("nike", 50.0, 99999)

            mock_session = MagicMock()
            mock_bot = MagicMock()
            mock_channel = MagicMock(send=AsyncMock())
            mock_bot.get_channel.return_value = mock_channel

            with patch("discord_bot.poller.search_items", new_callable=AsyncMock) as mock_search:
                mock_search.return_value = [FakeItem(id=1)]

                from discord_bot.poller import PollingTask

                poller = PollingTask(store=store, session=mock_session, bot=mock_bot)

                # Patch store.save to track calls
                with patch.object(store, "save") as mock_save:
                    await poller._poll_loop()
                    mock_save.assert_called_once()


# ============================================================
# 6. Multiple searches polled in single loop cycle
# ============================================================


class TestMultipleSearchesPollCycle:
    async def test_multiple_searches_polled(self):
        """_poll_loop() iterates over all active searches."""
        with tempfile.TemporaryDirectory() as tmpdir:
            store = SearchStore(os.path.join(tmpdir, "test.json"))
            store.add_search("nike", 50.0, 11111)
            store.add_search("adidas", 30.0, 22222)

            mock_session = MagicMock()
            mock_bot = MagicMock()
            mock_channel = MagicMock(send=AsyncMock())
            mock_bot.get_channel.return_value = mock_channel

            with patch("discord_bot.poller.search_items", new_callable=AsyncMock) as mock_search:
                mock_search.return_value = [FakeItem(id=1)]

                from discord_bot.poller import PollingTask

                poller = PollingTask(store=store, session=mock_session, bot=mock_bot)

                with patch("asyncio.sleep", new_callable=AsyncMock):
                    await poller._poll_loop()

                # search_items called once per search
                assert mock_search.call_count == 2


# ============================================================
# 7. Bot creation wires store correctly
# ============================================================


class TestBotStoreWiring:
    def test_create_bot_returns_bot_with_commands(self):
        """create_bot(store) returns a bot with search/list/remove/status commands."""
        from discord_bot.bot import create_bot

        store = SearchStore("/tmp/dummy.json")
        bot = create_bot(store)

        command_names = [cmd.name for cmd in bot.commands]
        assert "search" in command_names
        assert "list" in command_names
        assert "remove" in command_names
        assert "status" in command_names
