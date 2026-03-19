"""Entry point for the Vinted Discord bot."""

import logging
import os
import signal
import sys

from dotenv import load_dotenv

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> None:
    """Start the Vinted Discord bot."""
    load_dotenv()

    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        logger.error("DISCORD_TOKEN not set. Copy .env.example to .env and fill in your token.")
        sys.exit(1)

    from storage.store import SearchStore
    from vinted.session import VintedSession
    from discord_bot.bot import create_bot
    from discord_bot.poller import PollingTask

    store = SearchStore("data/searches.json")
    store.load()

    session = VintedSession()
    bot = create_bot(store)
    poller = PollingTask(store=store, session=session, bot=bot)

    # Graceful shutdown
    def shutdown(signum, frame):
        logger.info("Shutting down, saving state...")
        store.save()
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    # Start polling when bot is ready
    @bot.event
    async def on_ready():
        logger.info(f"Bot ready as {bot.user}")
        await session.initialize()
        poller.start()

    logger.info("Starting Vinted bot...")
    bot.run(token)


if __name__ == "__main__":
    main()
