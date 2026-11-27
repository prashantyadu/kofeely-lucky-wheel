# PROGRESS

Status: **12 / 12 checklist items pass.** Last full run: `python -m pytest` = **196 passed** (2 min 47 s, Python 3.12, Chromium 157 via Playwright) and `bash scripts/fresh_clone_check.sh` = **18 / 18 PASS**. The 127 non-browser tests also pass on **Python 3.9.25**.

## Plan (step 1)

Requirements, restated:

1. Private repo `kofeely-lucky-wheel`; the logo is `public/assets/logo.png`, shown as a circle (`border-radius: 50%; object-fit: cover`) at the top of every page.
2. Customer flow: QR opens `/` (Spin PIN) and a correct PIN opens `/wheel`. `/wheel` is unreachable without one.
3. Wheel page: 3x3 board, round wheel with upright "Spin" and a rounded SVG arrow in the centre, 8 "?" squares. The arrow slows down over about 5 s, stops on a square, that square flips to the offer and "Claimed", then the sentence and footer appear.
4. The server picks the offer from a shuffled bag of 100 tickets: atomic draws, reset when offers are saved. The square is chosen separately.
5. One spin only: a single-use, expiring ticket plus the result and a "round" number saved in the browser (round rises when the PIN changes).
6. Admin: login, menu, Change Spin PIN, Change Admin Password and Update Offers (8 rows), with the exact messages from the brief.
7. Server-side validation (PIN 4-8 digits, password >= 8, text 1-24, sentence 1-80, frequencies 0-100 summing to 100) and a live total on Page 7.
8. Security basics: secrets only checked and hashed on the server, admin session guards Pages 4-7 and their APIs, parameterised SQL, escaped output.
9. Seed data on first run; all settings survive restarts.
10. Mobile-first from 360 px, colours from the logo.
11. `make_qr.py <URL>` writes `qr.png` and `qr.svg` for Page 1 only.
12. Beginner README, this file, tests, `.gitignore`.

Stack: Python 3.9+, Flask, SQLite (stdlib), plain HTML/CSS/JS. Assumptions are listed in `README.md` section 9.

## Acceptance checklist (steps 4 and 5)

- [x] **1. Page 1.** `test_ac01_*` (browser, 360 and 1280 px): all elements and exact texts, top-to-bottom order, numeric keypad input; wrong PIN shows "Please ask the cart owner for the correct PIN." and the input stays enabled and focused, junk PINs get the same message; PIN `7236` opens Page 2; `/wheel` without a PIN lands on `/` (also a 302 in the API tests).
- [x] **2. Page 2.** `test_ac02_*`: 8 squares at N, NE, E, SE, S, SW, W, NW all showing "?" and no offer before the spin. Sampled every frame: 5.62 turns, moving for 4.83 s, speed 1022 -> 575 -> 267 -> 65 deg/s, final angle 225.00 deg = the server's square 5, "Spin" label never rotated. Then exactly one square shows the offer and "Claimed", the other 7 stay "?", then the sentence and the footer text appear. Negative control: with linear easing the test fails.
- [x] **3. One spin only.** `test_ac03_*` + API tests: a second tap on "Spin" goes to Page 1; reload shows the same square, offer, sentence and arrow direction; typing the PIN again shows the saved result and hands out no new ticket (DB: 1 ticket, 1 used); a double or triple tap sends 1 request; clearing cookies or clearing saved data alone does not allow a second spin; changing the PIN starts a new round with a fresh spin; an expired ticket goes back to Page 1; 12 simultaneous taps on one ticket give exactly one 200 and eleven 409.
- [x] **4. Random draw.** `test_draw.py`: 1,000 spins through the real API (new customer each time) match 20/20/15/15/10/10/7/3 in **every one of the 10 blocks**; after a half-used bag is replaced on Page 7, the next 300 spins give three exact blocks with the new numbers; 100 simultaneous spins (threads) and 4 processes each draw every ticket exactly once; squares are uniform and a client cannot choose its prize or square.
- [x] **5. Page 3 and login protection.** `test_ac05_*`: wrong password shows "Incorrect password, try again", correct goes to `/admin`; `/admin`, `/admin/pin`, `/admin/password` and `/admin/offers` redirect to `/admin/login` in the browser and API, and the admin APIs return 401; forged, expired and logged-out sessions are refused.
- [x] **6. Page 4.** `test_ac06_*`: "Admin" sits at the top-right edge (all admin pages, 360 and 1280 px), logo then "Kofeely Coffee" below it, three stacked buttons with the exact labels that open Pages 5-7, Log out works.
- [x] **7. Page 5.** `test_ac07_*`: a wrong admin password shows "Enter the correct admin password" below the form and the PIN is unchanged (checked from a second browser); a correct one shows a success message, the new PIN works on Page 1 and the old one stops.
- [x] **8. Page 6.** `test_ac08_*`: wrong current password gives the exact message and changes nothing; a correct one saves, the new password logs in and the old one stops (other devices are logged out, the Spin PIN is untouched).
- [x] **9. Page 7.** `test_ac09_*`: the 8 seed offers are shown and the page scrolls; live total and "Frequencies must add up to 100 (now 105)" with no save request sent; text, sentence and frequency validation on the client and again on the server; "Change" saves all 8 rows and Page 2 then shows the new offer and sentence ("Flat 40% Off" / "You are the luckiest customer!"). HTML typed into an offer is shown as plain text and never run (negative control with `innerHTML` fails).
- [x] **10. Restart.** `test_restart.py` starts the real `python app.py`, changes PIN, password and offers, stops and starts it again: all values and a customer's used ticket survive; plus database re-open tests.
- [x] **11. Layout and console.** `test_ac11_*`: 7 pages x 360 px and 1280 px: no sideways scroll, no element outside the viewport, no console errors, no HTTP 4xx/5xx, logo loaded and circular, 44 px tap targets on phones, inputs at 16 px or more (no iPhone zoom), centred card on desktop. Screenshots were also reviewed by eye.
- [x] **12. Fresh clone and QR.** `scripts/fresh_clone_check.sh`: clone, venv, `pip install -r requirements.txt`, `python app.py`, pages, spin, restart and the README's password-reset command, all PASS. `test_qr.py` decodes `qr.png` (about 2,000 x 2,000 px) and the rendered `qr.svg` back to the Page 1 address only, and refuses `?pin=` and other paths.

## Loop log (what failed and how it was fixed)

1. API test: Werkzeug's test client drops a hand-written `Cookie` header, so the double-tap test saw 401s. Test fixed (`use_cookies=False`); the app was right.
2. Visual bug found in a screenshot: Page 7's total chip read "Total:105/ 100" because flex layout ate the spaces. Fixed with a normal block.
3. Browser tests: `wait_for_function("...")` uses `eval`, which the strict Content-Security-Policy blocks. The CSP was working; the waits were changed to locators.
4. QR tests: compared the barcode format to the wrong string; the SVG was written 2000 px wide so only a corner fit the test window. Now the format enum is compared and the vector uses a normal nominal size.
5. Wheel feel: the first easing was too front-loaded (most of the rotation in the first second). Changed to a cubic ease-out and measured the slowdown (see item 2).
6. Wheel look: added a plate behind the wheel and centred the Page 1 note after reviewing screenshots.
7. The first version of `scripts/fresh_clone_check.sh` silently skipped failing checks and printed "ALL PASSED" (failures inside `&&` lists, `grep -q` plus `pipefail`, and the server started on a different port than the one tested). It was rewritten so every check prints PASS or FAIL and the script exits non-zero on any failure; the whole list was then re-run.

No checklist item failed three times in a row. After the last code change the whole suite and the fresh-clone check were re-run.

## Known limits (honest list)

- Browsers tested: Chromium (desktop and mobile emulation at 360 px). iOS Safari and Android Chrome were not available here; the code avoids newer-only features and uses 16 px inputs and numeric keypads for them.
- No lock-out for repeated wrong PIN or password guesses (not requested). See README section 9.
- The GitHub repository itself could not be created from the build environment (no GitHub access); the README and the delivery message give the exact commands.

## Re-run everything

```
pip install -r requirements-dev.txt && python -m playwright install chromium
python -m pytest                          # 196 tests
bash scripts/fresh_clone_check.sh         # clean-clone run-through
```
