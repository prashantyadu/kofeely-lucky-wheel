# Kofeely Lucky Wheel

A lucky wheel for the Kofeely Coffee cart. A customer scans a QR code, types the **Spin PIN** you give them, spins the wheel **once** and wins a random discount to show the cashier. You (the owner) can change the Spin PIN, the admin password and the 8 offers from an admin area on your phone.

> **Stack:** plain HTML/CSS/JavaScript pages + a small **Python Flask** server + one **SQLite** file.
> **Why:** the server keeps the PIN and password secret and does the random draw (a website with no server can't); SQLite is a single file that survives restarts and redeploys, and Flask is short enough to read in an afternoon.
> It runs with one command and has a free host that keeps your data (PythonAnywhere, see [Deploy](#6-put-it-online-for-free-pythonanywhere)).

**Contents:** [1. Run it on your computer](#1-run-it-on-your-computer) · [2. Day-to-day use](#2-day-to-day-use) · [3. Change the PIN, password and offers](#3-change-the-spin-pin-the-admin-password-and-the-offers) · [4. Print the QR code](#4-print-the-qr-code) · [5. One spin per device](#5-the-one-spin-limit-is-per-device) · [6. Put it online for free](#6-put-it-online-for-free-pythonanywhere) · [7. Tests](#7-run-the-tests) · [8. How it works](#8-how-it-works) · [9. Assumptions](#9-assumptions) · [10. Troubleshooting](#10-troubleshooting)

---

## 1. Run it on your computer

You need **Python 3.9 or newer** (get it from [python.org](https://www.python.org/downloads/); on Windows tick **"Add python.exe to PATH"** in the installer).

**Step 1 - get the code.** Download the project folder (or `git clone` it) and open a terminal *inside* the `kofeely-lucky-wheel` folder. (In VS Code: *File > Open Folder*, then *Terminal > New Terminal*.)

**Step 2 - create a private Python environment and install the two packages we need.**

| | Windows (PowerShell) | macOS / Linux |
|---|---|---|
| create | `py -m venv .venv` | `python3 -m venv .venv` |
| activate | `.venv\Scripts\Activate.ps1` | `source .venv/bin/activate` |
| install | `pip install -r requirements.txt` | `pip install -r requirements.txt` |

(If PowerShell refuses to activate, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, then try again.)

**Step 3 - start the server.**

```
python app.py
```

**Step 4 - open <http://127.0.0.1:8000>.** That is Page 1, the page customers see. The very first run creates the database file `data/kofeely.db` with the starting data:

| | Starting value |
|---|---|
| Spin PIN | `7236` |
| Admin password | `11OctKofeelyCoffee` |
| Offers | 10% Off (20), 15% Off (20), 20% Off (15), 30% Off (15), 40% Off (10), 50% Off (10), 65% Off (7), 80% Off (3) |

> **Change the PIN and the admin password right after your first login** (see section 3). They are written in this README, so treat them as temporary.

Stop the server with `Ctrl+C`. To test on your phone, connect it to the same Wi-Fi and start the server with `HOST=0.0.0.0 python app.py` (PowerShell: `$env:HOST="0.0.0.0"; python app.py`), then open `http://YOUR-COMPUTER-IP:8000` on the phone. Only do this at home: this built-in server is for testing; section 6 shows the real hosting.

### Save it on GitHub (private repository)

The project folder already contains its git history. On <https://github.com/new> create a repository named `kofeely-lucky-wheel`, set it to **Private** and do **not** add a README or licence (it must be empty). Then, in the project folder:

```
git remote add origin https://github.com/YOUR-GITHUB-USERNAME/kofeely-lucky-wheel.git
git branch -M main
git push -u origin main
```

(With the GitHub CLI you can do it in one go: `gh repo create kofeely-lucky-wheel --private --source=. --remote=origin --push`.) The database file `data/kofeely.db` and the QR images are in `.gitignore`, so your PIN hash and password hash never go to GitHub.

---

## 2. Day-to-day use

**Customer:** scan the QR code, type the Spin PIN you tell them, tap **Spin** and show the result to the cashier. Each phone gets one spin (see section 5).

**You (owner):** open `/admin/login` on your site (the **Admin Login** link at the bottom of Page 1 goes there), enter the admin password and you land on the admin menu:

| Button | What it does |
|---|---|
| **Change Spin PIN** | Type the admin password and a new 4-8 digit PIN. The old PIN stops working at once. |
| **Change Admin Password** | Type the current password and a new one (at least 8 characters). The old one stops working. |
| **Update Offers** | Edit the 8 offers. Press **Change** to save them all at once. |

Use **Log out** when you are done on a shared phone.

---

## 3. Change the Spin PIN, the admin password and the offers

**Spin PIN:** Admin menu > *Change Spin PIN* > admin password + new PIN > *Update*. Pressing *Update* also starts a **new round**: everyone may spin once more with the new PIN. Change the PIN every day or every event to let regular customers spin again.

**Admin password:** Admin menu > *Change Admin Password* > current password + new password > *Update*. Other phones that were logged in as admin are logged out.

**Offers:** Admin menu > *Update Offers*. Each of the 8 numbered cards has:

1. **Offer text** (1-24 characters), shown in the winning square, e.g. `Flat 40% Off`.
2. **Frequency per 100 spins** (a whole number from 0 to 100).
3. **Sentence** (1-80 characters) shown under the wheel when that offer is won, e.g. `You are the luckiest customer!`.

The 8 frequencies **must add up to exactly 100**. A live total at the top turns red and shows *"Frequencies must add up to 100 (now X)"* until it is right; you cannot save before that. A frequency of 0 means "never". New settings apply from the next spin.

**How "frequency per 100" works:** the server keeps a bag of 100 tickets (20 of "10% Off", 20 of "15% Off", and so on), shuffles it and draws one ticket per spin **without putting it back**. When the bag is empty it is refilled and reshuffled. So in every block of 100 spins the numbers match yours **exactly**. (It is still random *which* customer gets which prize.) Saving offers starts a fresh bag.

---

## 4. Print the QR code

You need your site's public address first (section 6 gives you one, for example `https://yourname.pythonanywhere.com`). Then, in the project folder with the environment active:

```
python make_qr.py https://yourname.pythonanywhere.com
```

This writes **`qr.png`** (about 2000 x 2000 pixels, good for printing) and **`qr.svg`** (sharp at any size) in the project folder. Print one, laminate it, and **scan it with your own phone before you stick it on the cart**.

The QR code holds **only the address of Page 1**. It never contains the Spin PIN (the script refuses addresses with `?pin=...` or other paths), so you can change the PIN whenever you like without printing a new code.

---

## 5. The one-spin limit is per device

A shared PIN cannot tell two people apart, so the limit is enforced **per device (per browser)**:

- When a correct PIN is typed, the server hands the browser a **single-use spin ticket** (it expires after 15 minutes if unused). The first spin uses it up. Double-taps give only one result.
- The browser also saves the **result and a round number** (the round goes up whenever you change the Spin PIN). While the round is current, reloading the page, or typing the PIN again, shows the same result instead of a new spin.

What this means in practice: someone who clears their browser data, uses a private tab or borrows a friend's phone **can** spin again. That is the price of using one shared PIN. **Tip:** change the PIN regularly (daily is a good habit) and keep an eye on who is at the cart.

---

## 6. Put it online for free (PythonAnywhere)

**Why PythonAnywhere:** your data lives in the `data/kofeely.db` file, so the host must keep files between restarts. PythonAnywhere's free "Beginner" plan gives you one Python web app at `yourname.pythonanywhere.com`, keeps your files, needs no credit card, and the free CPU-seconds quota applies to consoles and tasks, not to the web app. Render's free web service, on the other hand, [wipes local files on every restart and deploy and goes to sleep after 15 minutes without visitors](https://render.com/docs/disks) (persistent disks are paid), which would silently reset your PIN, password and offers. Free-plan rules change, so glance at <https://www.pythonanywhere.com/pricing/> before you start.

**Step 1 - make an account.** Sign up for a free *Beginner* account at <https://www.pythonanywhere.com>. Your username becomes your address: `https://USERNAME.pythonanywhere.com`. (Below, replace `USERNAME` with it.)

**Step 2 - put the code on PythonAnywhere.** Choose A or B.

- **A. Upload a ZIP (easiest).** On your computer, zip the project folder (or on GitHub press *Code > Download ZIP*). In PythonAnywhere open **Files**, press *Upload a file* and choose the ZIP. Then open **Consoles > Bash** and run:
  ```
  unzip kofeely-lucky-wheel.zip
  ```
  If the folder came out as `kofeely-lucky-wheel-main`, rename it: `mv kofeely-lucky-wheel-main kofeely-lucky-wheel`.
- **B. Git clone (easier to update).** Because your repository is **private**, create a GitHub *fine-grained personal access token* with read-only *Contents* access to this one repository (GitHub > Settings > Developer settings), then in a Bash console:
  ```
  git clone https://YOUR-GITHUB-USERNAME:YOUR-TOKEN@github.com/YOUR-GITHUB-USERNAME/kofeely-lucky-wheel.git
  ```

**Step 3 - install the packages.** In the Bash console:

```
mkvirtualenv kofeely --python=python3.10
pip install -r ~/kofeely-lucky-wheel/requirements.txt
```
(Use any Python 3.10+ version that PythonAnywhere offers; the same version must be chosen in step 4.)

**Step 4 - create the web app.** Open the **Web** tab > *Add a new web app* > *Next* > **Manual configuration** > pick the same Python version.

**Step 5 - point it at your project.** On the Web tab:

1. **Virtualenv:** type `/home/USERNAME/.virtualenvs/kofeely`
2. **WSGI configuration file:** click its link, delete everything in it and paste this (change `USERNAME`):
   ```python
   import sys

   project_home = '/home/USERNAME/kofeely-lucky-wheel'
   if project_home not in sys.path:
       sys.path.insert(0, project_home)

   from wsgi import application
   ```
   Save it.
3. **Force HTTPS:** switch it to *Enabled*.

**Step 6 - start it.** Press the big green **Reload** button. Open `https://USERNAME.pythonanywhere.com`. You should see Page 1.

**Step 7 - secure it.** Go to `https://USERNAME.pythonanywhere.com/admin/login`, log in with the starting password and **change the admin password and the Spin PIN**.

**Step 8 - make the QR code** (section 4) with your real address.

**Keep it alive:** free PythonAnywhere web apps are switched off after about 3 months unless you press **"Run until 3 months from today"** on the Web tab. They send you an email reminder first; put a repeating reminder in your calendar.

**Updating later:** upload the new files (or `git pull` in the project folder) and press **Reload**. Your offers, PIN and password are in `kofeely-lucky-wheel/data/kofeely.db`, which is not part of the code, so updates do not touch them.

**Back up your settings:** in the **Files** tab, open `kofeely-lucky-wheel/data/` and download `kofeely.db` now and then.

**Other hosts:** any host that runs Python and keeps a normal file between restarts works: run `gunicorn wsgi:application` (add `gunicorn` to `requirements.txt`) and, if its disk is somewhere special, set the environment variable `KOFEELY_DB` to the full path of the database file. If a host wipes local files you need a database outside the server; all the database code is in `database.py`, which is the only file you would have to change.

---

## 7. Run the tests

```
pip install -r requirements-dev.txt
python -m playwright install chromium
python -m pytest
```

The suite has about 200 tests: database and draw logic (including 1,000 simulated spins and simultaneous spins), the web API, the QR code (it is decoded again to check it), a real server restart, and a real Chromium browser opening every page at phone (360 px) and desktop (1280 px) width. Without Playwright the browser tests are skipped automatically. `PROGRESS.md` shows the acceptance checklist and the evidence.

---

## 8. How it works

```
app.py          the web server: which page may be opened by whom, plus the small JSON APIs
database.py     ALL the SQL: tables, seed data, the shuffled bag, spin tickets, admin sessions
security.py     hashing of PIN/password, random tokens
validators.py   the rules for everything an admin can type (checked again on the server)
make_qr.py      makes qr.png and qr.svg
wsgi.py         entry point for web hosts
public/         index.html (Page 1)  wheel.html (Page 2)  admin-login.html (Page 3)
                admin.html (4)  admin-pin.html (5)  admin-password.html (6)  admin-offers.html (7)
                css/style.css   js/*.js (one small script per page)   assets/logo.png
tests/          the automated tests
data/           the database file (created on first run, never committed)
```

| Page | Address | Notes |
|---|---|---|
| 1 | `/` | customer enters the Spin PIN (the QR code opens this) |
| 2 | `/wheel` | only reachable after a correct PIN |
| 3 | `/admin/login` | admin password |
| 4 | `/admin` | menu |
| 5 | `/admin/pin` | change Spin PIN |
| 6 | `/admin/password` | change admin password |
| 7 | `/admin/offers` | update the 8 offers |

**Security basics.** The Spin PIN and admin password are only checked on the server and stored as salted PBKDF2 hashes (nobody can read them from the database, and they are never sent to the browser). Pages 4-7 and their APIs need an admin login (a random token in an HTTP-only cookie, stored hashed in the database); without it you are sent to Page 3. All SQL uses `?` placeholders. Text from the admin is shown with `textContent`, never as HTML, and a strict Content-Security-Policy blocks inline scripts. Changes are accepted only as JSON requests with `SameSite=Lax` cookies, which blocks cross-site form attacks. The server picks the prize **and** the square the arrow stops on; the browser only animates what it is told, and the square is random and independent of the prize so its position never hints at the offer.

---

## 9. Assumptions

Decisions I made where the brief was silent (all easy to change):

1. **Stack:** Python 3.9+, Flask, SQLite, no front-end framework. Tested on Python 3.12 (see `PROGRESS.md` for other versions).
2. **Button labels** the brief did not give: Page 1 **"Open the wheel"**, Page 3 **"Log in"**. Page 5/6 say **"Update"**, Page 7 says **"Change"**, as in the brief.
3. Pressing **Update on Page 5 always starts a new round**, even if you type the same PIN. That is also a handy "let everybody spin again" button.
4. A spin ticket lives **15 minutes** if unused. A result stays on screen for as long as the round is current (the browser keeps the ticket cookie for a day). If you change the PIN, tickets from the old round stop working.
5. The Spin PIN and admin password are stored **hashed**, so they cannot be shown again. Forgot them? Set new ones (see Troubleshooting).
6. An admin login lasts **12 hours**. Changing the admin password logs out the other devices. The admin password may be 8-128 characters. Offer text and sentences are trimmed of spaces at the ends.
7. **No lock-out for wrong guesses** (it was not requested): someone could try PINs one after another. Use a 6-8 digit PIN for busy places and a long admin password.
8. The **"Admin"** label in the admin header is a plain label, not a link. **Back** links are on Pages 3 and 5-7, **Log out** on Page 4.
9. If a visitor's phone is set to **"reduce motion"**, the wheel still spins for the same time but with one turn instead of five to seven.
10. Your logo was converted from JPEG to a 512 x 512 PNG (`public/assets/logo.png`); the colours of the site come from it.
11. The local server uses port **8000** (port 5000 is taken by AirPlay on newer Macs).
12. Two offers may share the same text; a frequency of 0 is allowed.

---

## 10. Troubleshooting

- **"python is not recognized" (Windows):** reinstall Python and tick *Add python.exe to PATH*, or use `py` instead of `python`.
- **`ModuleNotFoundError: No module named 'flask'`:** the environment is not active, or `pip install -r requirements.txt` was not run. On PythonAnywhere check the *Virtualenv* path on the Web tab.
- **The website shows an error on PythonAnywhere:** open the *Error log* link on the Web tab; the last lines tell you what is wrong (usually a wrong path in the WSGI file).
- **I forgot the Spin PIN:** log in as admin and set a new one on Page 5.
- **I forgot the admin password:** in a terminal in the project folder (environment active; on PythonAnywhere use a Bash console with the virtualenv) run:
  ```
  python -c "import database, security; c = database.connect(); database.set_setting(c, 'admin_hash', security.hash_secret('NewPassword123')); print('done')"
  ```
  then log in with `NewPassword123` and change it.
- **Start again from scratch:** stop the server and delete `data/kofeely.db`. The next start recreates it with the starting PIN, password and offers.
- **The QR code opens a page that cannot be reached:** you used a `localhost` address. Make the QR code with your public `https://...` address.
