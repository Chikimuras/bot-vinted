"""Background polling loop for Vinted searches with silent-first-poll and dedup."""

import asyncio
import logging

from discord.ext import tasks
from storage.store import SearchStore
from vinted.api import search_items
from discord_bot.embeds import build_item_embed

logger = logging.getLogger(__name__)


class PollingTask:
    """Manages the periodic polling of Vinted searches and Discord notifications.

    Implements silent-first-poll: the first time a search is polled (no seen IDs),
    items are seeded without sending notifications to avoid flooding.
    """

    def __init__(self, store: SearchStore, session, bot):
        """Initialize polling task.

        Args:
            store: SearchStore for persistence and seen ID tracking.
            session: VintedSession for API requests.
            bot: Discord bot instance for sending messages.
        """
        self._store = store
        self._session = session
        self._bot = bot
        self._started_at = None

    def start(self, interval_seconds: int = 120) -> None:
        """Start the polling loop.

        Args:
            interval_seconds: Seconds between poll cycles.
        """
        self._poll_loop.change_interval(seconds=interval_seconds)
        self._poll_loop.start()

    def stop(self) -> None:
        """Stop the polling loop."""
        self._poll_loop.stop()

    @tasks.loop(seconds=120)
    async def _poll_loop(self):
        """Main polling cycle: check all active searches for new items."""
        searches = self._store.list_searches()
        logger.info(f"Polling cycle started — {len(searches)} active search(es)")
        for search in searches:
            await self._poll_search(search)
            await asyncio.sleep(10)  # Rate limit: 10s between requests
        self._store.save()
        logger.info("Polling cycle complete — state saved")

    async def _poll_search(self, search: dict) -> None:
        """Poll a single search and notify for new items.

        Args:
            search: Search dict with id, keyword, price_max, channel_id.
        """
        search_id = search["id"]
        keyword = search["keyword"]
        price_max = search["price_max"]
        channel_id = search["channel_id"]

        try:
            items = await search_items(self._session, keyword, price_max)
            logger.info(f"Search '{keyword}': found {len(items)} items")
        except Exception as e:
            logger.error(f"Failed to fetch items for search '{keyword}': {e}")
            return

        # SILENT FIRST POLL: if no seen IDs yet, seed them without notifying
        seen_ids = self._store.get_seen_ids(search_id)
        is_first_poll = len(seen_ids) == 0
        if is_first_poll:
            logger.info(f"Search '{keyword}': first poll — seeding {len(items)} items (silent)")

        for item in items:
            if is_first_poll:
                # Seed seen IDs silently
                self._store.mark_seen(search_id, item.id)
            elif not self._store.is_seen(search_id, item.id):
                # New item — notify and mark as seen
                self._store.mark_seen(search_id, item.id)
                logger.info(f"New item: {item.title} — {item.price_amount}€")
                await self._notify(channel_id, item, keyword)

    async def _notify(self, channel_id: int, item, keyword: str) -> None:
        """Send a Discord embed notification for a new item.

        Args:
            channel_id: Discord channel ID to send to.
            item: VintedItem to build embed from.
            keyword: Search keyword for the embed footer.
        """
        channel = self._bot.get_channel(channel_id)
        if channel is None:
            logger.warning(f"Channel {channel_id} not found")
            return
        embed = build_item_embed(item, keyword)
        await channel.send(embed=embed)
