# IGA Tennis Bot

Automates booking indoor tennis courts at Stade IGA (Montreal) through the Activity Messenger platform using Playwright browser automation.

## Features

- 🎾 Auto-login with saved session cookies
- ⏰ Wait for exact booking window (20:30)
- 📅 Book courts 2-3 days in advance
- 🏟️ Try multiple courts in priority order
- 👥 Optional second player automation
- 🛒 Navigate to checkout for manual payment

## Setup

1. Install dependencies:
   ```bash
   pip install playwright
   playwright install chromium
   ```

2. Configure settings in `iga_bot.py`:
   - `DESIRED_TIME` - Target timeslot (e.g., "15:00")
   - `PRIORITY_COURTS` - Court preference order
   - `MEMBER_NAME` - Your member name
   - `SECOND_PLAYER_*` - Optional second player details

3. First run: Log in manually when prompted (session saved for future runs)

## Usage

```bash
python iga_bot.py
```

## Notes

- Session cookies are stored locally in `iga_cookies.json` (excluded from git)
- Set `HEADLESS = True` for production (hidden browser)
- Change `days=2` to `days=3` in code for production booking window

## License

MIT
