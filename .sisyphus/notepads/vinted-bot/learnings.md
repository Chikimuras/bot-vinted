# Learnings — vinted-bot

## [2026-03-19] Session Start
- Python 3.13, uv package manager
- Working dir: /Users/alexandrevelia/Dev/vinted-bot
- Worktree: same as repo root (single worktree, unborn main branch)
- No commits yet — greenfield project

## [2026-03-19] Task 1: Project Setup Complete

### Dependencies Verified on Python 3.13
- ✅ curl-cffi 0.14.0 — imports successfully, no compatibility issues
- ✅ discord.py 2.7.1 — imports successfully, no compatibility issues
- ✅ python-dotenv 1.2.2 — imports successfully
- ✅ pytest 9.0.2 — imports successfully
- ✅ pytest-asyncio 1.3.0 — imports successfully

### Project Structure
- Created package directories: vinted/, discord_bot/, storage/, tests/
- All __init__.py files created (empty, as expected for namespace packages)
- tests/conftest.py created with minimal pytest config
- .env.example created with DISCORD_TOKEN and DISCORD_CHANNEL_ID placeholders
- .gitignore updated to include .env and data/ directories

### uv Package Manager
- uv sync completed successfully in 19ms
- All 22 packages installed (including transitive dependencies)
- uv.lock file generated and committed

### Git Workflow
- First commit created on unborn main branch
- Commit hash: 2edb6046ffae14ab8f6b7c28ea51210d81dab3db
- Message: "chore: project setup with dependencies and test infrastructure"
- Sisyphus attribution included in commit body and co-author trailer

### Key Findings
- curl-cffi and discord.py are fully compatible with Python 3.13 (no fallback needed)
- pytest collection works: `uv run pytest --co -q` returns exit code 5 (no tests found, expected)
- All imports verified individually with uv run

## [2026-03-19] Task 3: Vinted Scraping Module (TDD)

### TDD Execution
- RED confirmed with `ModuleNotFoundError: No module named 'vinted.api'` during first test run
- GREEN completed after implementing `vinted/constants.py`, `vinted/models.py`, `vinted/session.py`, and `vinted/api.py`
- REFACTOR pass kept logic minimal and defensive (`.get()` parsing, JWT fallback handling)

### Implementation Notes
- `VintedSession` uses `AsyncSession(impersonate="chrome")` and HEAD call to capture `access_token_web`
- JWT expiration check is decoded manually from payload with base64 padding and `exp` claim validation
- `search_items` performs API request, model parsing, and extra client-side price filter

### Test Outcomes
- `tests/test_vinted.py` includes 11 tests (constants, model parsing, JWT expiry, session init, search behavior)
- `uv run pytest tests/test_vinted.py -v` passes with 11/11 tests
- Evidence files saved:
  - `.sisyphus/evidence/task-3-session-tests.txt`
  - `.sisyphus/evidence/task-3-search-tests.txt`
  - `.sisyphus/evidence/task-3-error-handling-tests.txt`

## [2026-03-19] Task 2: Storage Module (TDD) Complete

### TDD Process Executed
- **RED phase**: 14 tests written in `tests/test_storage.py` — all failed initially (ModuleNotFoundError)
- **GREEN phase**: `storage/store.py` implemented with `SearchStore` class — all 14 tests passed
- **REFACTOR phase**: Code verified clean (no LSP errors), all tests still passing

### SearchStore Implementation
- **CRUD operations**: add_search(), remove_search(), list_searches(), get_search()
- **Seen ID tracking**: mark_seen(), is_seen(), get_seen_ids()
- **FIFO eviction**: Maintains ordered list of seen IDs, evicts oldest when exceeding 10,000 limit
- **Atomic persistence**: Uses os.replace() for atomic writes, graceful handling of corrupt/missing files
- **JSON structure**: Stores searches dict and seen_ids dict with proper serialization

### Test Coverage (14 tests, 100% pass rate)
1. test_add_search_returns_uuid_and_appears_in_list — UUID generation and list retrieval
2. test_add_multiple_searches_all_appear — Multiple search handling
3. test_remove_search_by_id — Removal by ID returns True
4. test_remove_nonexistent_returns_false — Removal of non-existent returns False
5. test_get_search_returns_correct — Retrieval of correct search data
6. test_get_nonexistent_returns_none — Non-existent search returns None
7. test_mark_seen_and_is_seen — Marking and checking seen items
8. test_get_seen_ids_returns_set — Seen IDs returned as set
9. test_get_seen_ids_nonexistent_search_returns_empty_set — Empty set for non-existent search
10. test_fifo_eviction_at_limit — FIFO eviction at 10,001 items (oldest removed, newest kept)
11. test_first_run_no_crash — Graceful handling of non-existent file
12. test_corrupt_file_graceful — Graceful handling of corrupt JSON
13. test_round_trip_persistence — Data integrity across save/load cycle
14. test_atomic_write_no_tmp_file_left — Atomic write verification, no .tmp file left

### Evidence Saved
- `.sisyphus/evidence/task-2-crud-tests.txt` — All 14 tests passing
- `.sisyphus/evidence/task-2-seen-ids-tests.txt` — Seen ID and FIFO tests
- `.sisyphus/evidence/task-2-robustness-tests.txt` — Robustness tests (first run, corrupt, round-trip)

### Git Commit
- Hash: ac6b390
- Message: "feat(storage): JSON persistence with CRUD and seen ID tracking"
- Files: storage/store.py (177 lines), tests/test_storage.py (227 lines)

### Key Implementation Details
- Uses stdlib only: json, os, uuid, datetime, logging, pathlib
- MAX_SEEN_IDS = 10,000 (FIFO limit)
- Seen IDs stored as ordered list in JSON for FIFO eviction
- Timestamps stored in ISO format with UTC timezone
- Logging integrated for debugging
- No external dependencies beyond stdlib

## [2026-03-19] Task 4: Discord Bot Module (TDD) Complete

### TDD Process Executed
- **RED phase**: 20 tests written in `tests/test_discord.py` — all failed with `ModuleNotFoundError`
- **GREEN phase**: 3 files implemented (`discord_bot/embeds.py`, `discord_bot/bot.py`, `discord_bot/poller.py`) — 20/20 passed
- **REFACTOR phase**: Removed unused imports, verified LSP diagnostics clean on implementation files

### Implementation Details

#### discord_bot/embeds.py
- `build_item_embed()` creates rich Discord embeds with price-based color coding
- Color thresholds: GREEN (<25€), ORANGE (25-49.99€), RED (≥50€)
- Fields: Prix, Taille, Vendeur (all inline)
- Title truncated to 256 chars (Discord limit)
- Image set only when `photo_url` is not None

#### discord_bot/bot.py
- `create_bot(store)` returns configured `commands.Bot` with `!` prefix
- 4 commands: `!search`, `!list`, `!remove`, `!status`
- `intents.message_content = True` required for discord.py v2+ prefix commands
- All commands use embeds for responses
- `store.save()` called on write operations (`!search`, `!remove`)

#### discord_bot/poller.py
- `PollingTask` class wraps `discord.ext.tasks.loop` for periodic polling
- **Silent first poll**: when `get_seen_ids()` returns empty set, seeds IDs without notifying
- **Dedup**: checks `is_seen()` before sending notifications
- Rate limiting: 10s delay between search polls
- Error handling: catches API exceptions per-search, logs and continues

### Test Coverage (20 tests, 100% pass rate)
- 10 embed tests: title, URL, image, no-photo, 3 color thresholds, price field, footer, truncation
- 4 poller tests: silent first poll, second poll notifications, dedup, API error handling
- 6 command tests: search adds to store, list empty/populated, remove valid/invalid, status

### Key Findings
- `discord.Embed.Empty` was removed in discord.py v2+ — use `None` checks instead
- `asyncio_mode = "auto"` added to pyproject.toml for pytest-asyncio
- Command callbacks can be tested directly via `bot.get_command("name").callback(ctx, ...)`
- `asyncio.run()` works for testing sync test methods calling async command callbacks

## [2026-03-19] Task 5: Integration Layer (main.py + tests + README)

### Implementation
- `main.py` wires all modules: SearchStore → VintedSession → create_bot → PollingTask
- Graceful shutdown via signal handlers (SIGINT, SIGTERM) saves store state
- `on_ready` event initializes VintedSession and starts PollingTask
- Token passed to `bot.run(token)`, NOT to `create_bot(store)`
- Imports inside `main()` to avoid circular imports at module level

### Integration Tests (7 tests)
1. `test_main_importable` — main.main is callable
2. `test_env_missing_discord_token_exits` — exits with code 1 when no token
3. `test_full_flow_search_then_poll` — silent first poll seeds IDs, second poll no notifications
4. `test_full_flow_new_item_notification` — new item after seeding triggers embed send
5. `test_store_saved_after_poll_cycle` — store.save() called after _poll_loop()
6. `test_multiple_searches_polled` — all active searches polled in one cycle
7. `test_create_bot_returns_bot_with_commands` — bot has all 4 commands wired

### Project Config
- `[project.scripts]` added: `vinted-bot = "main:main"` (enables `uv run vinted-bot`)
- `.gitignore` changed from `data/` to `data/*.json` so `data/.gitkeep` is tracked
- Full test suite: 52 tests (14 storage + 11 vinted + 20 discord + 7 integration), all pass
