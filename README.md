# Vinted Discord Bot

Bot Python qui surveille Vinted.fr pour des articles correspondant à vos critères de recherche et envoie des notifications Discord riches (embed avec photo, prix, lien) quand de nouveaux articles apparaissent.

## Fonctionnalités

- 🔍 Surveillance de Vinted.fr via scraping (sans compte pro)
- 📣 Notifications Discord riches (embed avec photo, prix, vendeur, taille)
- 🤖 Commandes Discord : `!search`, `!list`, `!remove`, `!status`
- 💾 Persistance JSON locale (survit au redémarrage)
- 🔕 Anti-doublons (ne notifie qu'une fois par article)

## Prérequis

- Python 3.13+
- [uv](https://docs.astral.sh/uv/) — gestionnaire de paquets
- Un bot Discord avec son token

## Setup

### 1. Installer les dépendances

```bash
uv sync
```

### 2. Créer le bot Discord

1. Aller sur https://discord.com/developers/applications
2. Cliquer "New Application" → donner un nom
3. Aller dans "Bot" → cliquer "Add Bot"
4. Copier le **Token** (bouton "Reset Token")
5. Sous "Privileged Gateway Intents", activer **Message Content Intent**
6. Aller dans "OAuth2" → "URL Generator"
7. Sélectionner scopes: `bot` → permissions: `Send Messages`, `Read Message History`
8. Copier l'URL et inviter le bot dans ton serveur

### 3. Configurer le .env

```bash
cp .env.example .env
```

Éditer `.env` :
```
DISCORD_TOKEN=votre_token_ici
DISCORD_CHANNEL_ID=id_du_canal_de_notifs  # Optionnel
```

**Pour obtenir un Channel ID**: Activer le "Developer Mode" dans Discord (Paramètres → Avancé), puis clic droit sur un canal → "Copy Channel ID".

### 4. Lancer le bot

```bash
uv run vinted-bot
# ou
uv run python main.py
```

## Commandes Discord

| Commande | Description | Exemple |
|----------|-------------|---------|
| `!search <mot-clé> <prix-max>` | Ajouter une recherche | `!search "Nike Air Max" 50` |
| `!list` | Voir les recherches actives | `!list` |
| `!remove <id>` | Supprimer une recherche | `!remove uuid-ici` |
| `!status` | Statut du bot | `!status` |

## Architecture

```
vinted-bot/
├── main.py              # Entry point
├── vinted/
│   ├── session.py       # Gestion session (curl-cffi, cookies JWT)
│   ├── api.py           # API catalog Vinted
│   ├── models.py        # VintedItem dataclass
│   └── constants.py     # URLs, headers, limites
├── discord_bot/
│   ├── bot.py           # Commandes Discord
│   ├── embeds.py        # Formatage embeds
│   └── poller.py        # Boucle de polling
├── storage/
│   └── store.py         # Persistance JSON
└── data/
    └── searches.json    # Données (gitignored)
```

## Notes techniques

- **Anti-Cloudflare**: `curl-cffi` avec `impersonate="chrome"` bypass le TLS fingerprinting
- **Rate limiting**: 10s entre chaque requête, polling toutes les 2 minutes
- **Silent first poll**: Au démarrage, les articles existants ne déclenchent pas de notification
