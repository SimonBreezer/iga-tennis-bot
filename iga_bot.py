# === STADE IGA TENNIS BOT - UPDATED FOR STRICT MODE FIX - DECEMBER 2025 ===
# Automates login, waits for 20:30, clicks exact timeslot for +3 days,
# Tries courts in priority until "Réserver" succeeds, then optional second player.

from playwright.sync_api import sync_playwright, TimeoutError
import datetime
import time
import os
import urllib.parse  # For URL encoding

# ──────── CUSTOMIZE THESE ────────
DESIRED_TIME = "15:00"  # Primary time slot text (e.g., "20:30")
FALLBACK_TIMES = ["15:00", "14:00", "16:00"]  # Priority order: try 1st, then 2nd...
PRIORITY_COURTS = ["Intérieur 9", "Intérieur 10", "Intérieur 11", "Intérieur 7", "Intérieur 5", "Intérieur 8", "Intérieur 2", "Intérieur 6", "Intérieur 3", "Intérieur 4", "Intérieur 12"]
MEMBER_NAME = "Xavier Brisebois"  # Exact from your dropdown
HEADLESS = False  # WARNING: Must be False to allow manual payment
DAYS_IN_ADVANCE = 2  # Set to 3 for production (2 for testing)

# Optional: Set these to automate second player (leave empty "" to skip and do manual)
SECOND_PLAYER_FIRST = "Anthony"  # e.g., "John"
SECOND_PLAYER_LAST = "Nguyen"   # e.g., "Doe"
SECOND_PLAYER_EMAIL = "anthonyhuy77@gmail.com"  # e.g., "john@example.com"
# ─────────────────────────────────

def main():
    # Calculate dates
    today = datetime.date.today()
    target_date = today + datetime.timedelta(days=DAYS_IN_ADVANCE)
    today_str = today.strftime("%Y-%m-%d")
    target_date_str = target_date.strftime("%Y-%m-%d")
    
    # Validation
    if HEADLESS:
        raise ValueError("CRITICAL: HEADLESS must be False to allow manual payment at the end.")

    # Base URL from your info
    base_url = f"https://activitymessenger.com/org/2904/package/1150?d={today_str}&v=4d&p=availability"

    with sync_playwright() as p:
        print("Launching browser...")
        browser = p.chromium.launch(headless=HEADLESS, channel="chrome")
        
        # Persistent context for saved login
        context = browser.new_context(
            storage_state="iga_cookies.json" if os.path.exists("iga_cookies.json") else None
        )
        page = context.new_page()

        # First-time login
        if not os.path.exists("iga_cookies.json"):
            print("No saved login → Opening site. Log in manually once.")
            page.goto("https://activitymessenger.com/org/2904")  # Main org page for login
            page.wait_for_timeout(60000)  # 1 min to log in
            context.storage_state(path="iga_cookies.json")
            print("Login saved! Never log in again.")

        # Go to availability page
        page.goto(base_url)
        print(f"Loaded {base_url}. Waiting until 20:30:00...")

        # Wait until exactly 20:30:00
        # Uncomment below to enable real-time waiting
        #while True:
        #    now = datetime.datetime.now()
        #    if now.hour == 20 and now.minute == 30 and now.second >= 0:
        #        break
        #    time.sleep(0.05)

        print("20:30! Looking for timeslot...")

        page.reload()
        found_timeslot = False
        
        # H4: Fallback Timeslots Loop
        for time_opt in FALLBACK_TIMES:
            print(f"Checking availability for {time_opt}...")
            # Encode book_at for href with dynamic time
            target_time_encoded = urllib.parse.quote(f"{time_opt}:00-0500")
            target_book_at = f"{target_date_str}T{target_time_encoded}"
            
            try:
                timeslot_locator = page.locator(f'a[href*="book_at={target_book_at}"]')
                # Shorter timeout for fallbacks to move fast
                timeslot_locator.wait_for(state="visible", timeout=2000)
                timeslot_locator.click()
                print(f"Clicked timeslot {time_opt} for {target_date_str}")
                found_timeslot = True
                break
            except TimeoutError:
                print(f"Timeslot {time_opt} not available or taken.")
        
        if not found_timeslot:
            print("❌ FATAL: No timeslots found from fallback list! Browser stays open.")
            page.wait_for_timeout(600000) # Keep open for manual
            return

        # Wait for new view to fully load after timeslot click
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(500)  # Short delay for JS stability

        # Now on selection page: Select member once if needed (using your span text)
        try:
            member_toggle = page.locator('.btn.dropdown-toggle.btn-outline-branded.btn-sm').filter(has_text="Choisir un membre")
            member_toggle.wait_for(state="visible", timeout=5000)
            member_toggle.click(timeout=5000)
            page.wait_for_timeout(500)  # Wait for dropdown to open
            page.get_by_role("menuitem", name=MEMBER_NAME).click(timeout=5000)
            print(f"Selected member: {MEMBER_NAME}")
        except TimeoutError:
            print("Member dropdown not found—may already be selected? Skipping.")

        # Try courts in priority
        for court in PRIORITY_COURTS:
            print(f"Trying court: {court}")
            
            # Select court (specific locator with filter for court text)
            court_toggle = page.locator('.btn.dropdown-toggle.btn-outline-branded.btn-sm').filter(has_text="Intérieur")
            court_toggle.wait_for(state="visible", timeout=5000)
            court_toggle.click(timeout=5000, force=True)  # Force to bypass stability check if needed
            page.wait_for_timeout(500)  # Wait for dropdown to open
            page.get_by_role("menuitem", name=court).click(timeout=5000)

            # Click "Réserver" (better role-based selector)
            reserver = page.get_by_role("button", name="Réserver")
            reserver.click(timeout=5000)

            # H5: Robust Reservation Fallback
            # Wait for either success (next page text) OR failure (error text or timeout)
            try:
                # We need to know if we moved to next page ("Choisir un joueur")
                # OR if we got an error on current page ("Plus disponible")
                # Fastest way is to race, but simple serial check works if "success" is prioritized
                page.wait_for_selector('text="Choisir un joueur"', timeout=5000)
                print(f"SUCCESS! Court {court} reserved. Now at second player page.")
                break
            except TimeoutError:
                print(f"⚠️ Warning: 'Choisir un joueur' did not appear for {court}.")
                # Check for specific error messages here if known, e.g.:
                # if page.is_visible("text=Plus disponible"): ...
                print("Assume court was taken/error. Retrying next court...")
                continue

        else:
            print("All courts tried—none available :(")
            browser.close()
            return

        # Optional: Automate second player if details provided
        if SECOND_PLAYER_FIRST and SECOND_PLAYER_LAST and SECOND_PLAYER_EMAIL:
            print("Automating second player...")
            # Open modal (specific selector from your HTML to avoid duplicates)
            joueur_button = page.locator('.btn.text-left.mb-2.btn-outline-branded.btn-sm:has-text("Choisir un joueur")')
            joueur_button.click(timeout=5000)
            
            # Fill form (using your exact name attributes)
            page.locator('input[name="person0.first_name"]').fill(SECOND_PLAYER_FIRST)
            page.locator('input[name="person0.last_name"]').fill(SECOND_PLAYER_LAST)
            page.locator('input[name="person0.email"]').fill(SECOND_PLAYER_EMAIL)
            
            # Save (using your button class/text)
            page.locator('.btn.btn-primary:has-text("Sauvegarder")').click(timeout=5000)
            print("Second player saved.")

            # Wait for the enabled checkout button to appear (exclude disabled)
            page.wait_for_selector('.btn.btn-branded:not(.disabled):not([disabled]):has-text("Caisse de sortie")', timeout=5000)

            # Click to checkout (target only the enabled button)
            page.locator('.btn.btn-branded:not(.disabled):not([disabled]):has-text("Caisse de sortie")').click(timeout=5000)
            print("At checkout page—manual payment now.")

        else:
            print("Second player manual—do it now!")

        # Keep open 10 min for manual
        page.wait_for_timeout(600000)
        # remove comment to automatically close browser browser.close()

if __name__ == "__main__":
    main()