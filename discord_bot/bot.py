"""Discord bot creation with prefix commands for Vinted search management."""

import discord
from discord.ext import commands
from storage.store import SearchStore


def create_bot(store: SearchStore) -> commands.Bot:
    """Create and configure the Discord bot with all commands.

    Args:
        store: SearchStore instance for persistence.

    Returns:
        Configured commands.Bot (not yet running).
    """
    intents = discord.Intents.default()
    intents.message_content = True  # Required for prefix commands in discord.py v2+

    bot = commands.Bot(command_prefix="!", intents=intents)

    @bot.command(name="search")
    async def search_cmd(ctx: commands.Context, keyword: str, price_max: float):
        """Add a new Vinted search: !search <keyword> <price_max>"""
        search_id = store.add_search(keyword, price_max, ctx.channel.id)
        store.save()

        embed = discord.Embed(
            title="✅ Recherche ajoutée",
            color=discord.Color.green(),
        )
        embed.add_field(name="Mot-clé", value=keyword, inline=True)
        embed.add_field(name="Prix max", value=f"{price_max:.2f} €", inline=True)
        embed.add_field(name="ID", value=search_id, inline=False)
        await ctx.send(embed=embed)

    @bot.command(name="list")
    async def list_cmd(ctx: commands.Context):
        """List all active searches."""
        searches = store.list_searches()

        if not searches:
            embed = discord.Embed(
                title="📋 Recherches actives",
                description="Aucune recherche active",
                color=discord.Color.light_grey(),
            )
            await ctx.send(embed=embed)
            return

        embed = discord.Embed(
            title="📋 Recherches actives",
            color=discord.Color.blue(),
        )
        for s in searches:
            embed.add_field(
                name=f"🔍 {s['keyword']}",
                value=f"Prix max: {s['price_max']:.2f} €\nID: `{s['id']}`",
                inline=False,
            )
        await ctx.send(embed=embed)

    @bot.command(name="remove")
    async def remove_cmd(ctx: commands.Context, search_id: str):
        """Remove a search by ID: !remove <id>"""
        removed = store.remove_search(search_id)

        if removed:
            store.save()
            embed = discord.Embed(
                title="🗑️ Recherche supprimée",
                description=f"ID: `{search_id}`",
                color=discord.Color.green(),
            )
        else:
            embed = discord.Embed(
                title="❌ Recherche introuvable",
                description=f"Aucune recherche avec l'ID: `{search_id}`",
                color=discord.Color.red(),
            )
        await ctx.send(embed=embed)

    @bot.command(name="status")
    async def status_cmd(ctx: commands.Context):
        """Show bot status."""
        searches = store.list_searches()
        count = len(searches)

        embed = discord.Embed(
            title="📊 Statut du bot",
            color=discord.Color.blue(),
        )
        embed.add_field(
            name="Recherches actives",
            value=str(count),
            inline=True,
        )
        embed.add_field(
            name="Statut",
            value="🟢 En ligne",
            inline=True,
        )
        await ctx.send(embed=embed)

    return bot
