from dataclasses import dataclass

from vinted.constants import VINTED_BASE_URL


@dataclass
class VintedItem:
    id: int
    title: str
    price_amount: float
    price_currency: str
    url: str
    photo_url: str | None
    size_title: str | None
    brand_title: str | None
    seller_name: str
    seller_profile_url: str

    @classmethod
    def from_api_response(cls, data: dict) -> "VintedItem":
        price_data = data.get("price", {})
        user_data = data.get("user", {})

        raw_item_url = data.get("url", "")
        item_url = (
            f"{VINTED_BASE_URL}{raw_item_url}"
            if isinstance(raw_item_url, str) and raw_item_url.startswith("/")
            else raw_item_url
        )

        raw_profile_url = user_data.get("profile_url", "")
        profile_url = (
            f"{VINTED_BASE_URL}{raw_profile_url}"
            if isinstance(raw_profile_url, str) and raw_profile_url.startswith("/")
            else raw_profile_url
        )

        try:
            price_amount = float(price_data.get("amount", "0"))
        except (TypeError, ValueError):
            price_amount = 0.0

        photo_data = data.get("photo")
        photo_url = photo_data.get("url") if isinstance(photo_data, dict) else None

        return cls(
            id=int(data.get("id", 0) or 0),
            title=str(data.get("title", "")),
            price_amount=price_amount,
            price_currency=price_data.get("currency_code", "EUR"),
            url=item_url,
            photo_url=photo_url,
            size_title=data.get("size_title"),
            brand_title=data.get("brand_title"),
            seller_name=user_data.get("login", "Unknown"),
            seller_profile_url=profile_url,
        )
