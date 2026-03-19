"""Rich Discord embed formatting for Vinted item notifications."""

import discord

# Color constants based on price ranges
COLOR_GREEN = 0x2ECC71  # price < 25€
COLOR_ORANGE = 0xF39C12  # price 25€–49.99€
COLOR_RED = 0xE74C3C  # price >= 50€


def _price_color(price: float) -> int:
    """Return embed color based on price threshold."""
    if price < 25:
        return COLOR_GREEN
    if price < 50:
        return COLOR_ORANGE
    return COLOR_RED


def build_item_embed(item, search_keyword: str) -> discord.Embed:
    """Build a rich Discord embed for a Vinted item notification.

    Args:
        item: VintedItem (or any object with the same attributes).
        search_keyword: The keyword that triggered this match.

    Returns:
        discord.Embed ready to send.
    """
    color = _price_color(item.price_amount)

    embed = discord.Embed(
        title=item.title[:256],
        url=item.url,
        color=discord.Color(color),
    )

    embed.add_field(
        name="💰 Prix",
        value=f"{item.price_amount:.2f} {item.price_currency}",
        inline=True,
    )
    embed.add_field(
        name="📏 Taille",
        value=item.size_title or "N/A",
        inline=True,
    )
    embed.add_field(
        name="👤 Vendeur",
        value=f"[{item.seller_name}]({item.seller_profile_url})",
        inline=True,
    )

    if item.photo_url is not None:
        embed.set_image(url=item.photo_url)

    embed.set_footer(text=f"Recherche: {search_keyword}")

    return embed
