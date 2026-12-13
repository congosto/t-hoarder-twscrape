<p align="center">
  <img src="logo_t-hoarder.png" alt="t-hoarder_twscraper" width="90">
</p>

<h1 align="center">t-hoarder-twscrape</h1>

<p align="center">
  A <a href="https://streamlit.io">Streamlit</a> app to collect, explore and
  analyze Twitter/X data with <a href="https://github.com/vladkens/twscrape">twscrape</a>.
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: GPL-3.0" src="https://img.shields.io/badge/License-GPLv3-blue.svg"></a>
</p>

<p align="center">
  <a href="README.md">Español</a> · <b>English</b>
</p>

---

## What it is

**t-hoarder-twscrape** is a graphical interface to download tweets and Twitter/X
profiles through [twscrape](https://github.com/vladkens/twscrape) and work with
that data without leaving the app: organize it into projects, explore it in an
interactive dashboard, generate activity charts and build retweet/mention graphs
with community detection.

It is the evolution of the **t-hoarder** family of tools, adapted to scraping
with twscrape.

## Features

The app is organized into sections (top bar):

✅ **Project** — create and select the working project; each project groups its datasets.  
✅ **Download** — downloads with twscrape: historical search (*Search*), user timeline (*User TL*), retweets and replies of a dataset, and the *About* page of profiles (country the account is based in, how it connects, username changes, identity verification) of its authors.  
✅ **Dashboard** — interactive dashboard (self-contained HTML) to explore a dataset: KPIs, posting rhythm, metrics heatmap and a filterable table.  
✅ **Tools** — *Merge datasets* (join and deduplicate), *Clean dataset* (cleanup by language/criteria), *Restore dataset* (go back to a previous version), *Compare datasets*, *Import dataset* (from other tools), *Location* (offline geocoding of profiles) and *About accounts* (add the *About* data to the dataset), with an append-only context log that preserves history.  
✅ **Graphs** — community detection, graph generation (GDF/GEXF) with node attributes (community, user metadata, language and location), tweet classification by community and an interactive viewer with ForceAtlas2 running in the browser.  
✅ **Charts** — analysis charts for tweets and for user profiles.  
✅ **Settings** — twscrape account management (add, active, delete).

## User guide

The full guide, section by section (app structure, projects, downloads,
dashboard, tools, graphs, charts and accounts), is in
**[docs/user-guide.en.md](docs/user-guide.en.md)** — and also inside the app
itself, under the **Help** button.

## Requirements

- **Python 3.11+** (developed on 3.13).
- One or more **Twitter/X accounts** so that twscrape can authenticate.

## Installation

This guide is written so that anyone can follow it, without assuming any
familiarity with the terminal. There are four steps: install Python, download the
app, install its dependencies and run it.

> 🎬 **Rather watch it?** These videos walk through the installation step by step (narrated in Spanish, with Spanish subtitles). Click an image to play it.

<table>
  <tr>
    <td align="center" width="50%">
      <a href="https://congosto.github.io/media/instalacion_windows.mp4"><img src="docs/img/videos/instalacion_windows.jpg" alt="Installing on Windows" width="400"></a><br>
      <sub><b>Installing on Windows</b> · 3:07</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://congosto.github.io/media/instalacion_mac.mp4"><img src="docs/img/videos/instalacion_mac.jpg" alt="Installing on macOS" width="400"></a><br>
      <sub><b>Installing on macOS</b> · 4:06</sub>
    </td>
  </tr>
</table>

### Step 1 · Install Python

The app works with **Python 3.11 or higher**.

1. Go to [python.org/downloads](https://www.python.org/downloads/) and download the installer for your system.
2. Run the installer.
3. **⚠️ Very important (Windows):** on the installer's first screen, tick the **"Add python.exe to PATH"** checkbox before clicking "Install Now". If you don't, the commands below won't work.
4. Finish the installation.
5. **macOS:** once installed, open the `/Applications/Python 3.13/` folder
   (or the one for the version you installed) and double-click
   **`Install Certificates.command`**. Without this step you may get SSL or
   certificate errors when installing the dependencies.

To check it was installed correctly, open a terminal (see Step 3) and type:

```bash
python --version
```

It should reply something like `Python 3.13.x`. (On macOS/Linux you may need to
type `python3` instead of `python`.)

> **⚠️ macOS:** on the Mac the command is `python3`, and there is no plain
> `pip` (or, if there is, it may belong to another Python). That is why the
> next steps always use `python3 -m ...`: this way pip and Streamlit run with
> the same Python you have just checked. That Python must be **3.10 or
> higher**; if `python3 --version` replies 3.9, it is the one that comes with
> the Mac, and you need to install a new one from python.org.

### Step 2 · Download the app

You have two options. If you don't use git, choose **Option A**.

**Option A · Download the ZIP (the easiest, no git)**

1. Open the [project page on GitHub](https://github.com/congosto/t-hoarder-twscrape).
2. Click the green **" Code "** button and then **" Download ZIP "**.
3. Unzip the `.zip` file wherever you want to keep it. A folder named something like `t-hoarder-twscrape-main` will be created.

> **⚠️ Important — where to place the folder:** choose a path whose folders
> **do not contain spaces, accents or special characters** (`ñ`, `á`, `#`,
> `&`…). Paths with those characters cause problems when running the app. For
> example, avoid `C:\Users\José Ramón\Desktop\...` and use something like
> `C:\apps\t-hoarder-twscrape`.

**Option B · Clone with git** (if you already use git)

```bash
git clone https://github.com/congosto/t-hoarder-twscrape.git
```

### Step 3 · Open a terminal inside the app folder

You need to open a terminal **located in the folder** you just downloaded (the
one containing the `app` and `scripts` folders).

- **Windows:** open that folder in File Explorer, click the address bar (at the top), type `powershell` and press Enter. A terminal will open already placed in that folder.
- **macOS:** open the **Terminal** app, type `cd ` (with a trailing space) and drag the folder onto the Terminal window; press Enter.
- **Linux:** right-click inside the folder and choose "Open a terminal here" (or use `cd` to reach the folder).

### Step 4 · Install the dependencies

In the same terminal from Step 3, copy and paste this command:

```bash
pip install -r requirements.txt
```

**On macOS**, use this instead:

```bash
python3 -m pip install -r requirements.txt
```

> If pip replies `No matching distribution found for twscrape`, the library
> does exist: you are installing with a Python older than 3.10 (see the note
> in Step 1). If it replies `externally-managed-environment` (Homebrew
> Python), first create a virtual environment with `python3 -m venv .venv`
> and activate it with `source .venv/bin/activate`; then repeat the install.

This downloads and installs the libraries the app needs (Streamlit, pandas,
matplotlib, twscrape…). It takes a while the first time; you only need to do it
once. They are common libraries, so they won't interfere with other programs.

> The NLTK stopwords (used in the word clouds) are downloaded automatically the
> first time those charts are generated.

## Running

In the terminal (located in the app folder, Step 3), start the app:

```bash
streamlit run app/app.py
```

**On macOS**, start it with the same Python you installed the dependencies
with:

```bash
python3 -m streamlit run app/app.py
```

(If you get `No module named 'twscrape'` on startup, the app is running with a
different Python from the one used for the install.)

It will open by itself in your browser (if not, go to `http://localhost:8501`).
To **stop** the app, go back to the terminal and press `Ctrl + C`.

Whenever you want to use it again, just repeat this last step: open the terminal
in the app folder (Step 3) and run `streamlit run app/app.py`.

> **Windows shortcut:** the repository includes `restart_app.ps1`, which closes
> any previous instance and starts the app. Right-click it → "Run with
> PowerShell".

### Create a shortcut with an icon (optional)

To avoid opening the terminal every time, you can create a shortcut with the
t-hoarder icon and start the app with a double click.

> 🎬 On video (narrated in Spanish, with Spanish subtitles):

<table>
  <tr>
    <td align="center" width="50%">
      <a href="https://congosto.github.io/media/icono_windows.mp4"><img src="docs/img/videos/icono_windows.jpg" alt="Shortcut on Windows" width="400"></a><br>
      <sub><b>Shortcut on Windows</b> · 1:45</sub>
    </td>
    <td align="center" width="50%">
      <a href="https://congosto.github.io/media/icono_mac.mp4"><img src="docs/img/videos/icono_mac.jpg" alt="Shortcut on macOS" width="400"></a><br>
      <sub><b>Shortcut on macOS</b> · 1:58</sub>
    </td>
  </tr>
</table>

**Windows**

1. Right-click on the Desktop (or wherever you want) → **New → Shortcut**.
2. In "Type the location of the item", paste the following, replacing `PATH` with the real path of your folder:
   ```
   powershell.exe -ExecutionPolicy Bypass -File "PATH\restart_app.ps1"
   ```
3. Give it a name (for example `t-hoarder-twscrape`) and click "Finish".
4. Right-click the shortcut → **Properties** → **"Change Icon…"** button → **"Browse…"** → select the **`t-hoarder.ico`** file from the app folder → OK.

**macOS**

1. Open Terminal in the app folder (installation Step 3) and paste these two
   lines. The first creates the `t-hoarder.command` file, which starts the
   app; the second makes it executable:
   ```bash
   printf '#!/bin/bash\ncd "$(dirname "$0")"\npython3 -m streamlit run app/app.py\n' > t-hoarder.command
   chmod +x t-hoarder.command
   ```
   You can now start the app by double-clicking `t-hoarder.command`: a
   Terminal window opens (keep it open while you use the app) and then the
   browser. (Better not to create it with TextEdit: it saves it as rich text
   or with a `.txt` extension, and then it does not work.)
2. For the icon: open `logo_t-hoarder.png` in Preview and copy it
   (**Cmd + C**). Select `t-hoarder.command` in the Finder, press **Cmd + I**
   (Get Info), click the small icon at the top-left of that window and paste
   (**Cmd + V**).
3. To have it on the Desktop: right-click `t-hoarder.command` → **Make Alias**
   and drag the alias to the Desktop. It keeps the icon.

**Linux**

1. In the app folder, create a file `t-hoarder.desktop` with this content, replacing `PATH` with the real path of your folder:
   ```ini
   [Desktop Entry]
   Type=Application
   Name=t-hoarder-twscrape
   Exec=bash -c "cd 'PATH' && streamlit run app/app.py"
   Icon=PATH/logo_t-hoarder.png
   Terminal=true
   ```
2. Mark it as executable (right-click → Properties → Permissions → "Allow executing file as program", or `chmod +x t-hoarder.desktop`). Depending on your desktop environment, you may have to confirm "Trust and Launch" the first time.

## Account setup

twscrape needs at least one **authenticated account with cookies** to be able to
download data. If you add more accounts, it will rotate between them to spread the
request quota. Recommendations:

- A **pool of 5 accounts or more**.
- **Don't use your personal account**, in case Twitter/X ever blocks it.
- It's better if the accounts have **some age and activity**.
- **Each account with its own session**: if two accounts are added with the same cookies, X sees them as one and they share the quota, so the pool yields less than it seems. After copying an account's cookies, **do not log out** in the browser (just close the window, ideally a private one): logging out invalidates those cookies.

The step-by-step instructions to get the cookies and register the accounts are
in the [user guide](docs/user-guide.en.md#settings), and also in this video (narrated in Spanish, with Spanish subtitles):

<p align="center">
  <a href="https://congosto.github.io/media/cookies_cuentas.mp4"><img src="docs/img/videos/cookies_cuentas.jpg" alt="Getting the cookies and registering an account" width="400"></a><br>
  <sub><b>Getting the cookies and registering an account</b> · 3:20</sub>
</p>

### If the app lives in Dropbox / OneDrive ("disk I/O error")

The accounts database is a SQLite file (`accounts.db`). If the app folder is
inside a **file sync service** (Dropbox, OneDrive, Google Drive…), it may lock
the file right as the app is writing to it. During downloads with many
consecutive writes —especially **Retweets**— this triggers:

```
sqlite3.OperationalError: disk I/O error
```

**Fix:** keep `accounts.db` in a folder that is **not** synced. Set the
environment variable **`THOARDER_ACCOUNTS_DB`** to the **folder** (not the file)
where the database should live; the app will create `accounts.db` inside it. If
the variable is not set, the database stays in the app's main folder
(`accounts.db`, next to `README.md`).

On **Windows** (PowerShell), once:

```powershell
setx THOARDER_ACCOUNTS_DB "C:\Users\YOUR_USER\t-hoarder_twscraper"
```

On **macOS / Linux**, add to `~/.bashrc` or `~/.zshrc`:

```bash
export THOARDER_ACCOUNTS_DB="$HOME/t-hoarder_twscraper"
```

Close and reopen the terminal (and the app) for the change to take effect. If
you already had accounts registered, copy your previous `accounts.db` into that
folder so you don't have to add them again.

> **If you used to start the app from the `app\` folder:** earlier versions then
> stored the accounts in `app\accounts.db`. The app now moves that file to the
> main folder by itself the first time it starts. If there was already an
> `accounts.db` in the main folder, the app uses that one and shows a warning with
> the path of the old file, in case any account is missing.

## Repository layout

```
app/          Streamlit app (app.py)
scripts/      Scraping and logic modules (accounts, download, scraping,
              projects, context, graphs, charts, dashboard, utils…)
docs/         User guide (Spanish and English)
requirements.txt   Python dependencies
logo_t-hoarder.png / t-hoarder.ico   App branding
```

The collected data (`data/`), the twscrape credentials (`accounts.db`) and the
internal development notes are not part of the repository.

## Acknowledgements

- [**vladkens**](https://github.com/vladkens) for the [twscrape](https://github.com/vladkens/twscrape) library.
- **Agustín Nieto** ([@agusnieto77](https://github.com/agusnieto77)) for the [twscraper](https://github.com/agusnieto77/twscraper) library, which served as a basis for using twscrape.
- **Marcelino Madrigal** ([@soymmadrigal](https://github.com/soymmadrigal)) and **Javier Barriuso** ([@barripdmx](https://github.com/barripdmx)) for the dashboard designs I based mine on and for all their help.

## License

Distributed under the **GNU General Public License v3.0**. See [LICENSE](LICENSE).

Copyright (C) 2026 María Luz Congosto ([@congosto](https://github.com/congosto)).

> **Responsible use:** this tool scrapes Twitter/X, which may go against the
> platform's terms of service. Use it responsibly, for research and analysis, and
> at your own risk.
