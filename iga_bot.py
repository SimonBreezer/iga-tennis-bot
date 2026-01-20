# === STADE IGA TENNIS BOT - UPDATED FOR STRICT MODE FIX - DECEMBER 2025 ===
# Automates login, waits for 20:30, clicks exact timeslot for +3 days,
# Tries courts in priority until "Réserver" succeeds, then optional second player.

from playwright.sync_api import sync_playwright, TimeoutError
import datetime
import time
import os
import urllib.parse  # For URL encoding

# ──────── CUSTOMIZE THESE ────────
DESIRED_TIME = "15:00"  # Exact time slot text (e.g., "20:30")
PRIORITY_COURTS = ["Intérieur 9", "Intérieur 10", "Intérieur 11", "Intérieur 7", "Intérieur 5", "Intérieur 8", "Intérieur 2", "Intérieur 6", "Intérieur 3", "Intérieur 4", "Intérieur 12"]  # Your order
MEMBER_NAME = "Simon Brisebois"  # Exact from your dropdown
HEADLESS = False  # False = see browser (for testing), True = hidden

# Optional: Set these to automate second player (leave empty "" to skip and do manual)
SECOND_PLAYER_FIRST = "Anthony"  # e.g., "John"
SECOND_PLAYER_LAST = "Nguyen"   # e.g., "Doe"
SECOND_PLAYER_EMAIL = "anthonyhuy77@gmail.com"  # e.g., "john@example.com"
# ─────────────────────────────────

def main():
    # Calculate dates
    today = datetime.date.today()
    target_date = today + datetime.timedelta(days=2)
    today_str = today.strftime("%Y-%m-%d")
    target_date_str = target_date.strftime("%Y-%m-%d")

    # Encode book_at for href (e.g., "2025-12-16T22:00:00-0500" with %3A for :)
    target_time_encoded = urllib.parse.quote(f"{DESIRED_TIME}:00-0500")
    target_book_at = f"{target_date_str}T{target_time_encoded}"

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

        # Refresh if needed, then wait for exact timeslot (using your href pattern)
        page.reload()
        try:
            timeslot_locator = page.locator(f'a[href*="book_at={target_book_at}"]')
            timeslot_locator.wait_for(state="visible", timeout=5000)
            timeslot_locator.click()
            print(f"Clicked timeslot {DESIRED_TIME} for {target_date_str}")
        except TimeoutError:
            print("Timeslot not found! Check if date/time is available or adjust selector.")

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

            # Check for success: Wait for "Choisir un joueur" (next view)
            try:
                page.wait_for_selector('text="Choisir un joueur"', timeout=5000)
                print(f"SUCCESS! Court {court} reserved. Now at second player page.")
                break
            except TimeoutError:
                print(f"Error (likely taken)—trying next court...")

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