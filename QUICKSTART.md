# Hermes Quick Start (non-technical users)

This is the only guide you need. Five steps, about five minutes.

## Before you start

You'll need:

- A Windows 10 or Windows 11 laptop.
- An internet connection (only during install and when the agent talks to the
  LLM — Tally itself stays on your PC).
- Tally Prime (or Tally ERP 9) already installed and running on the same PC.
- One API key from **one** of: Anthropic (Claude), OpenAI, or Google (Gemini).
  If you don't have one, pick a provider, sign up on their website, create an
  API key, copy it to a notepad.

## Step 1 — Download

Download `HermesSetup.exe` from the link your administrator sent you. Save it
to your **Desktop** or **Downloads** folder. Don't rename it.

## Step 2 — Run it

Double-click `HermesSetup.exe`. Windows may show a blue "Windows protected your
PC" warning — click **More info**, then **Run anyway**. This is normal for new
software that hasn't yet been code-signed.

If you're asked "Do you want to allow this app to make changes?", click **Yes**.

## Step 3 — Watch the progress bar

A small window appears with a green progress bar. Leave it alone — it's doing
the work for you:

- Installing Python (a programming runtime Hermes uses internally)
- Installing Git
- Downloading the Hermes Agent
- Installing all required libraries

This takes 2–5 minutes on a typical broadband connection. If the progress bar
pauses on "Installing packages", that's fine — it's downloading.

## Step 4 — Enter your settings

When the progress finishes, a configuration screen opens:

- **LLM provider** — pick Anthropic, OpenAI, or Gemini from the dropdown.
- **API key** — paste the key you prepared earlier.
- **Tally port** — leave at `9000` unless your IT team told you otherwise.
- **Start Hermes when I log in** — tick this to have the agent ready every
  morning automatically.

Click **Finish**. Hermes tests the Tally connection and saves your settings
encrypted on disk.

## Step 5 — You're done

Look in the bottom-right of your taskbar for the Hermes tray icon (a small
winged-helmet). Right-click it for:

- **Open chat** — ask Hermes to post a voucher, pull a trial balance, reconcile
  a ledger, etc.
- **View logs** — see what the agent did today.
- **Pause / Resume**
- **Quit**

## Daily use

Just open Tally as usual. Hermes finds it automatically on port 9000 and waits
in the background. When you want to use it, click the tray icon → **Open chat**
and type in plain English — for example:

> "Create a sales voucher for Invoice 124 to Acme Ltd for ₹45,000 with 18% GST."

> "Show me this month's outstanding receivables."

> "Reconcile HDFC bank statement from my Downloads folder."

## If something goes wrong

- **Installer won't start** — right-click `HermesSetup.exe` →
  **Run as administrator**.
- **"Cannot connect to Tally"** — make sure Tally Prime is open. In Tally go to
  **F1 (Help) → Settings → Connectivity → Client/Server configuration** and set
  it to **Both** on port 9000.
- **Any other error** — see `TROUBLESHOOTING.md` or email the log file at
  `%LOCALAPPDATA%\Hermes\logs\hermes.log` to your administrator.
