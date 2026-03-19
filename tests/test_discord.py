"""Tests for discord_bot module: embeds, commands, and polling."""

import asyncio

import discord
from unittest.mock import MagicMock, AsyncMock, patch
from dataclasses import dataclass


# === Mock VintedItem (avoids dependency on vinted.models during testing) ===


@dataclass
class MockVintedItem:
    id: int = 12345
    title: str = "Nike Air Max 90"
    price_amount: float = 45.0
    price_currency: str = "EUR"
    url: str = "https://www.vinted.fr/items/12345"
    photo_url: str | None = "https://images.vinted.net/photo.jpg"
    size_title: str | None = "42"
    brand_title: str | None = "Nike"
    seller_name: str = "test_seller"
    seller_profile_url: str = "https://www.vinted.fr/member/6789"


# ============================================================
# Embed Tests
# ============================================================


class TestBuildItemEmbed:
    """Tests for build_item_embed() in discord_bot.embeds."""

    def test_build_embed_has_correct_title(self):
        from discord_bot.embeds import build_item_embed

        item = MockVintedItem(title="Nike Air Max 90")
        embed = build_item_embed(item, "nike")
        assert embed.title == "Nike Air Max 90"

    def test_build_embed_has_correct_url(self):
        from discord_bot.embeds import build_item_embed

        item = MockVintedItem(url="https://www.vinted.fr/items/12345")
        embed = build_item_embed(item, "nike")
        assert embed.url == "https://www.vinted.fr/items/12345"

    def test_build_embed_has_image_when_photo(self):
        from discord_bot.embeds import build_item_embed

        item = MockVintedItem(photo_url="https://images.vinted.net/photo.jpg")
        embed = build_item_embed(item, "nike")
        assert embed.image is not None
        assert embed.image.url == "https://images.vinted.net/photo.jpg"

    def test_build_embed_no_crash_when_no_photo(self):
        from discord_bot.embeds import build_item_embed

        item = MockVintedItem(photo_url=None)
        embed = build_item_embed(item, "nike")
        # In discord.py v2+, image is None when not set
        assert embed.image is None or embed.image.url is None

    def test_embed_color_green_for_cheap(self):
        from discord_bot.embeds import build_item_embed, COLOR_GREEN

        item = MockVintedItem(price_amount=20.0)
        embed = build_item_embed(item, "nike")
        assert embed.color.value == COLOR_GREEN

    def test_embed_color_orange_for_medium(self):
        from discord_bot.embeds import build_item_embed, COLOR_ORANGE

        item = MockVintedItem(price_amount=35.0)
        embed = build_item_embed(item, "nike")
        assert embed.color.value == COLOR_ORANGE

    def test_embed_color_red_for_expensive(self):
        from discord_bot.embeds import build_item_embed, COLOR_RED

        item = MockVintedItem(price_amount=60.0)
        embed = build_item_embed(item, "nike")
        assert embed.color.value == COLOR_RED

    def test_embed_has_price_field(self):
        from discord_bot.embeds import build_item_embed

        item = MockVintedItem(price_amount=45.0, price_currency="EUR")
        embed = build_item_embed(item, "nike")
        field_names = [f.name for f in embed.fields]
        assert any("Prix" in name for name in field_names)

    def test_embed_footer_contains_keyword(self):
        from discord_bot.embeds import build_item_embed

        item = MockVintedItem()
        embed = build_item_embed(item, "nike")
        assert "nike" in embed.footer.text

    def test_embed_title_truncated_at_256_chars(self):
        from discord_bot.embeds import build_item_embed

        long_title = "A" * 300
        item = MockVintedItem(title=long_title)
        embed = build_item_embed(item, "test")
        assert len(embed.title) <= 256


# ============================================================
# Poller Tests
# ============================================================


class TestPollingTask:
    """Tests for PollingTask in discord_bot.poller."""

    def _make_poller(self, store, bot):
        from discord_bot.poller import PollingTask

        session = MagicMock()
        return PollingTask(store=store, session=session, bot=bot)

    def _make_search_dict(self, search_id="s1", keyword="nike", price_max=50.0, channel_id=999):
        return {
            "id": search_id,
            "keyword": keyword,
            "price_max": price_max,
            "channel_id": channel_id,
        }

    async def test_silent_first_poll_no_notification(self):
        """First poll seeds seen IDs without sending notifications."""
        mock_store = MagicMock()
        mock_store.get_seen_ids.return_value = set()  # First poll: empty
        mock_store.mark_seen = MagicMock()

        mock_channel = MagicMock()
        mock_channel.send = AsyncMock()

        mock_bot = MagicMock()
        mock_bot.get_channel.return_value = mock_channel

        poller = self._make_poller(mock_store, mock_bot)

        items = [MockVintedItem(id=1), MockVintedItem(id=2)]
        search = self._make_search_dict()

        with patch("discord_bot.poller.search_items", new_callable=AsyncMock, return_value=items):
            await poller._poll_search(search)

        # Should NOT send any messages (silent first poll)
        mock_channel.send.assert_not_called()
        # Should mark both items as seen
        assert mock_store.mark_seen.call_count == 2

    async def test_second_poll_notifies_new_items(self):
        """Second poll notifies for items not yet seen."""
        mock_store = MagicMock()
        mock_store.get_seen_ids.return_value = {1}  # Item 1 already seen
        mock_store.is_seen.side_effect = lambda sid, iid: iid == 1
        mock_store.mark_seen = MagicMock()

        mock_channel = MagicMock()
        mock_channel.send = AsyncMock()

        mock_bot = MagicMock()
        mock_bot.get_channel.return_value = mock_channel

        poller = self._make_poller(mock_store, mock_bot)

        items = [MockVintedItem(id=1), MockVintedItem(id=2)]
        search = self._make_search_dict()

        with patch("discord_bot.poller.search_items", new_callable=AsyncMock, return_value=items):
            await poller._poll_search(search)

        # Should send exactly 1 message (for item 2)
        mock_channel.send.assert_called_once()
        # Should mark only item 2 as seen
        mock_store.mark_seen.assert_called_once_with("s1", 2)

    async def test_dedup_no_double_notification(self):
        """Items already seen are not notified again."""
        mock_store = MagicMock()
        mock_store.get_seen_ids.return_value = {123}  # Item 123 already seen
        mock_store.is_seen.return_value = True
        mock_store.mark_seen = MagicMock()

        mock_channel = MagicMock()
        mock_channel.send = AsyncMock()

        mock_bot = MagicMock()
        mock_bot.get_channel.return_value = mock_channel

        poller = self._make_poller(mock_store, mock_bot)

        items = [MockVintedItem(id=123)]
        search = self._make_search_dict()

        with patch("discord_bot.poller.search_items", new_callable=AsyncMock, return_value=items):
            await poller._poll_search(search)

        mock_channel.send.assert_not_called()
        mock_store.mark_seen.assert_not_called()

    async def test_poll_search_handles_api_error(self):
        """API errors during polling are caught and logged."""
        mock_store = MagicMock()
        mock_bot = MagicMock()
        poller = self._make_poller(mock_store, mock_bot)

        search = self._make_search_dict()

        with patch("discord_bot.poller.search_items", new_callable=AsyncMock, side_effect=Exception("API error")):
            # Should not raise
            await poller._poll_search(search)


# ============================================================
# Command Tests
# ============================================================


class TestBotCommands:
    """Tests for bot commands in discord_bot.bot."""

    def _make_bot(self):
        from discord_bot.bot import create_bot

        mock_store = MagicMock()
        mock_store.add_search.return_value = "uuid-123"
        mock_store.list_searches.return_value = []
        mock_store.remove_search.return_value = True
        return create_bot(mock_store), mock_store

    def _make_ctx(self, channel_id=999888):
        ctx = MagicMock()
        ctx.send = AsyncMock()
        ctx.channel.id = channel_id
        return ctx

    def test_search_command_adds_to_store(self):
        bot, mock_store = self._make_bot()
        search_cmd = bot.get_command("search")
        ctx = self._make_ctx()

        asyncio.run(search_cmd.callback(ctx, "nike", 50.0))

        mock_store.add_search.assert_called_once_with("nike", 50.0, 999888)
        ctx.send.assert_called_once()

    def test_list_command_empty_store(self):
        bot, mock_store = self._make_bot()
        mock_store.list_searches.return_value = []
        list_cmd = bot.get_command("list")
        ctx = self._make_ctx()

        asyncio.run(list_cmd.callback(ctx))

        ctx.send.assert_called_once()
        # Check the embed or message mentions "Aucune"
        call_kwargs = ctx.send.call_args
        sent_embed = call_kwargs.kwargs.get("embed") or (
            call_kwargs.args[0] if call_kwargs.args else None
        )
        if isinstance(sent_embed, discord.Embed):
            assert "Aucune" in (sent_embed.description or "")
        else:
            # Might be sent as string
            sent_str = str(call_kwargs)
            assert "Aucune" in sent_str or "aucune" in sent_str.lower()

    def test_list_command_with_searches(self):
        bot, mock_store = self._make_bot()
        mock_store.list_searches.return_value = [
            {"id": "abc", "keyword": "nike", "price_max": 50.0, "channel_id": 999},
            {"id": "def", "keyword": "adidas", "price_max": 30.0, "channel_id": 999},
        ]
        list_cmd = bot.get_command("list")
        ctx = self._make_ctx()

        asyncio.run(list_cmd.callback(ctx))

        ctx.send.assert_called_once()

    def test_remove_command_valid_id(self):
        bot, mock_store = self._make_bot()
        mock_store.remove_search.return_value = True
        remove_cmd = bot.get_command("remove")
        ctx = self._make_ctx()

        asyncio.run(remove_cmd.callback(ctx, "id-123"))

        mock_store.remove_search.assert_called_once_with("id-123")
        ctx.send.assert_called_once()

    def test_remove_command_invalid_id(self):
        bot, mock_store = self._make_bot()
        mock_store.remove_search.return_value = False
        remove_cmd = bot.get_command("remove")
        ctx = self._make_ctx()

        asyncio.run(remove_cmd.callback(ctx, "bad-id"))

        mock_store.remove_search.assert_called_once_with("bad-id")
        ctx.send.assert_called_once()

    def test_status_command(self):
        bot, mock_store = self._make_bot()
        mock_store.list_searches.return_value = [
            {"id": "a", "keyword": "nike", "price_max": 50.0, "channel_id": 999}
        ]
        status_cmd = bot.get_command("status")
        ctx = self._make_ctx()

        asyncio.run(status_cmd.callback(ctx))

        ctx.send.assert_called_once()
