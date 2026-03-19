import base64
import json
import time
from unittest.mock import AsyncMock, MagicMock

import pytest

from vinted.api import search_items
from vinted.constants import API_CATALOG_ITEMS, SESSION_COOKIE_NAME, VINTED_BASE_URL
from vinted.models import VintedItem
from vinted.session import VintedSession


def _make_jwt(exp: int) -> str:
    header = base64.urlsafe_b64encode(json.dumps({"alg": "HS256", "typ": "JWT"}).encode()).decode().rstrip("=")
    payload = base64.urlsafe_b64encode(json.dumps({"exp": exp}).encode()).decode().rstrip("=")
    return f"{header}.{payload}.signature"


def _full_item(price_amount: str = "45.00", with_photo: bool = True) -> dict:
    item = {
        "id": 12345,
        "title": "Nike Air Max 90",
        "price": {"amount": price_amount, "currency_code": "EUR"},
        "url": "/items/12345-nike-air-max-90",
        "size_title": "42",
        "brand_title": "Nike",
        "user": {
            "id": 6789,
            "login": "seller_name",
            "profile_url": "/member/6789-seller",
        },
    }
    if with_photo:
        item["photo"] = {"url": "https://images1.vinted.net/test.jpg"}
    return item


def test_constants_defined() -> None:
    assert VINTED_BASE_URL == "https://www.vinted.fr"
    assert API_CATALOG_ITEMS == "/api/v2/catalog/items"
    assert SESSION_COOKIE_NAME == "access_token_web"


def test_vinted_item_from_api_response_full() -> None:
    item = VintedItem.from_api_response(_full_item())

    assert item.id == 12345
    assert item.title == "Nike Air Max 90"
    assert item.price_amount == 45.0
    assert item.url == "https://www.vinted.fr/items/12345-nike-air-max-90"
    assert item.seller_name == "seller_name"


def test_vinted_item_from_api_response_missing_photo() -> None:
    item = VintedItem.from_api_response(_full_item(with_photo=False))
    assert item.photo_url is None


def test_vinted_item_url_prefixed() -> None:
    item = VintedItem.from_api_response(_full_item())
    assert item.url.startswith("https://www.vinted.fr")


def test_jwt_not_expired() -> None:
    token = _make_jwt(int(time.time()) + 3600)
    session = VintedSession()
    session._cookie_value = token

    assert session.is_expired() is False


def test_jwt_expired() -> None:
    token = _make_jwt(int(time.time()) - 100)
    session = VintedSession()
    session._cookie_value = token

    assert session.is_expired() is True


@pytest.mark.asyncio
async def test_session_initialize_sets_cookie(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_response = MagicMock()
    fake_response.cookies.get.return_value = "jwt-token"

    fake_session = MagicMock()
    fake_session.head = AsyncMock(return_value=fake_response)

    monkeypatch.setattr("vinted.session.AsyncSession", MagicMock(return_value=fake_session))

    session = VintedSession()
    await session.initialize()

    assert session._cookie_value == "jwt-token"
    fake_session.head.assert_awaited_once()


@pytest.mark.asyncio
async def test_search_items_returns_items() -> None:
    mock_session = MagicMock()
    mock_session.get = AsyncMock(return_value={"items": [_full_item()]})

    items = await search_items(mock_session, "nike", 50.0)

    assert len(items) == 1
    assert isinstance(items[0], VintedItem)


@pytest.mark.asyncio
async def test_search_items_empty_results() -> None:
    mock_session = MagicMock()
    mock_session.get = AsyncMock(return_value={"items": []})

    items = await search_items(mock_session, "xyz", 50.0)
    assert items == []


@pytest.mark.asyncio
async def test_search_items_filters_by_price() -> None:
    mock_session = MagicMock()
    mock_session.get = AsyncMock(
        return_value={
            "items": [
                _full_item(price_amount="40.00"),
                _full_item(price_amount="60.00"),
            ]
        }
    )

    items = await search_items(mock_session, "nike", 50.0)

    assert len(items) == 1
    assert items[0].price_amount == 40.0


@pytest.mark.asyncio
async def test_search_items_handles_missing_photo() -> None:
    mock_session = MagicMock()
    mock_session.get = AsyncMock(return_value={"items": [_full_item(with_photo=False)]})

    items = await search_items(mock_session, "nike", 50.0)

    assert len(items) == 1
    assert items[0].photo_url is None
