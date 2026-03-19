import logging
import time

from vinted.constants import API_CATALOG_ITEMS, DEFAULT_ORDER, DEFAULT_PER_PAGE, VINTED_BASE_URL
from vinted.models import VintedItem
from vinted.session import VintedSession

logger = logging.getLogger(__name__)


async def search_items(
    session: VintedSession,
    keyword: str,
    price_max: float,
) -> list[VintedItem]:
    params = {
        "search_text": keyword,
        "price_to": price_max,
        "order": DEFAULT_ORDER,
        "per_page": DEFAULT_PER_PAGE,
        "time": int(time.time()),
    }
    url = VINTED_BASE_URL + API_CATALOG_ITEMS

    try:
        logger.info(f"Searching Vinted: '{keyword}' (max {price_max}€)")
        data = await session.get(url, params=params)
        items_data = data.get("items", [])
        items: list[VintedItem] = []
        for item_data in items_data:
            try:
                item = VintedItem.from_api_response(item_data)
                if item.price_amount <= price_max:
                    items.append(item)
            except Exception as exc:
                logger.warning("Failed to parse item: %s", exc)
        return items
    except Exception as exc:
        logger.error("Failed to search Vinted: %s", exc)
        raise
