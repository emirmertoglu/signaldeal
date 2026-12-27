<p align="center">
  <strong>🇬🇧 English</strong> | <a href="README.tr.md">🇹🇷 Türkçe</a>
</p>

# 🎯 SignalDeal

[![CI](https://github.com/emirmertoglu/signaldeal/actions/workflows/ci.yml/badge.svg)](https://github.com/emirmertoglu/signaldeal/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12+-blue.svg)](https://www.python.org/)
[![Docker Ready](https://img.shields.io/badge/Docker-Ready-2496ED.svg)](docker-compose.yml)

**Mute the noise. Only get pinged for what you actually need.**

SignalDeal is an open-source, self-hosted **anti-FOMO Telegram deal sniper**. Instead of getting distracted by hundreds of daily notifications from deal channels — or muting them all and missing the one thing you actually need — SignalDeal quietly reads those channels for you and uses your chosen AI model to alert you **only** when a genuine match appears.

---

## ✨ Features

- **Semantic AI Matching & Deterministic Target Prices:** Add needs like `Macbook Pro M5 Pro+` (always notify) or `27 inch 4K OLED Monitor < 600$` / `PS5 Pro <= 35.000 TL` (notify only when checkout price reaches your target). AI handles semantic matching and final checkout price extraction, while deterministic code enforces `price <= target_price` reliably — failing open with a `⚠️` warning badge if a deal omits its price or uses a different currency.
- **Bring Your Own AI (BYO-AI):** Powered by `litellm` — use Google Gemini, OpenAI, Anthropic, or a free local **Ollama** model.
- **Bilingual (`LANGUAGE=en` / `LANGUAGE=tr`):** Switch the entire bot interface, Telegram `/` command menu, and AI notes between English and Turkish with a single `.env` setting.
- **Public & Private Channels:** Monitor public channels (`@channelname`) and private channels (`-100...` ID).
- **Smart Cost Protection:** Cross-posted deals across multiple channels are deduplicated automatically so you don't waste AI tokens.
- **Interactive UX:** One-tap inline delete buttons, `/mute 2h`, `/history`, and `/test` to dry-run any sample deal text immediately.

---

## 🏗️ How It Works

```mermaid
flowchart LR
    CH["Telegram Deal Channels\n(@public & private)"] --> L["Telethon Listener\n(Dedup + Mute Check)"]
    L --> AI["Your AI Model\n(Gemini / OpenAI / Ollama)"]
    AI -->|Genuine Match| BOT["Your Telegram Bot"]
    BOT -->|Instant Alert + Button| YOU((You))
```

---

## 🚀 Step-by-Step Setup Guide (No Coding Experience Needed)

You don't need to be a programmer to run SignalDeal. Follow these 6 simple steps:

### Step 1: Install Docker
Docker lets you run SignalDeal in one command without installing Python or libraries manually.
- **Windows / macOS:** Download and install [Docker Desktop](https://www.docker.com/products/docker-desktop/) and open it.
- **Ubuntu / Debian Linux:** Open your terminal and run:
  ```bash
  sudo apt-get update && sudo apt-get install -y docker.io docker-compose-v2 && sudo usermod -aG docker $USER
  newgrp docker
  ```

### Step 2: Download SignalDeal
Open your terminal (Command Prompt / PowerShell on Windows, Terminal on Mac/Linux) and run:
```bash
git clone https://github.com/emirmertoglu/signaldeal.git
cd signaldeal
cp .env.example .env
```

### Step 3: Gather Your 4 Keys
Open the `.env` file with any text editor (Notepad, VS Code, Nano) and fill in these values:

1. **`BOT_TOKEN` (Your Notification Bot):**
   - Open Telegram, search for **`@BotFather`**, send `/newbot`, and follow the prompts.
   - Copy the token it gives you and paste it into `BOT_TOKEN=...`.
2. **`TG_API_ID` & `TG_API_HASH` (Channel Reader):**
   - Go to [https://my.telegram.org](https://my.telegram.org) and log in with your phone number.
   - Click **API development tools**, create an app (any name works), and copy `App api_id` and `App api_hash`.
3. **`ALLOWED_USER_ID` (Security — Only You Can Control the Bot):**
   - On Telegram, message **`@userinfobot`** with `/start` and copy your numeric `Id`.
4. **`AI_MODEL` & `AI_API_KEY` (Your AI Brain):**
   - **Free / Recommended (Google Gemini):** Go to [Google AI Studio](https://aistudio.google.com/apikey), create an API key, set `AI_MODEL=gemini/gemini-3.5-flash-lite` and paste your key into `AI_API_KEY=...`.
   - **OpenAI:** Set `AI_MODEL=openai/gpt-4o-mini` and paste your OpenAI key.
   - **Local Ollama (100% Free & Offline):** Set `AI_MODEL=ollama/llama3.2` and uncomment `AI_API_BASE=http://host.docker.internal:11434`.
5. **`LANGUAGE` & `DEFAULT_CURRENCY`:** Set `LANGUAGE=en` (or `tr`), and optionally set `DEFAULT_CURRENCY=TL` (default `TL`, supports `TL`, `USD`, `EUR`) for target prices entered without a currency.

### Step 4: First-Time Telegram Login (One Time Only)
Run SignalDeal in the foreground once so it can sign in to read your channels:
```bash
docker compose run --rm signaldeal
```
- Enter your phone number (e.g. `+1...` or `+90...`) and the login code Telegram sends you.
- Once you see `Run polling for bot ...`, press **`Ctrl + C`**. Your login session is now safely saved in `data/`.

### Step 5: Run 24/7 in the Background
```bash
docker compose up -d
```

### Step 6: Start Using Your Bot!
Open your bot on Telegram, send `/start`, add a channel with `/addchannel @channelname`, add what you need with `/add Macbook Pro M5 Pro+`, and test it anytime with `/test`!

---

## 📋 Bot Commands

| English | Turkish (`LANGUAGE=tr`) | Description |
| :--- | :--- | :--- |
| `/start` | `/baslat` | Show help and command list |
| `/add <item>` | `/ekle <ürün>` | Add a product with optional inline target (e.g. `/add PS5 Pro < 35000 TL`) |
| `/list` | `/liste` | Show active wishlist and configured target prices |
| `/edit <id> <text>` | `/duzenle <id> <metin>` | Update an item (preserves target price if omitted) |
| `/target <id> <price\|clear>` | `/hedef <id> <fiyat\|kaldir>` | Set, update, or clear an item's target price |
| `/remove <id>` | `/sil <id>` | Remove an item by ID |
| `/addchannel <@ch>` | `/kanalekle <@kanal>` | Monitor a public (`@name`) or private (`-100id`) channel |
| `/channels` | `/kanallar` | List monitored channels |
| `/removechannel <@ch>` | `/kanalsil <@kanal>` | Stop monitoring a channel |
| `/test <text>` | `/test <metin>` | Dry-run AI matching and deterministic target price filtering on a sample deal |
| `/history` | `/gecmis` | Show the last 10 matched deals |
| `/summary` | `/ozet` | Summarize deals missed while muted |
| `/mute <2h>` | `/sustur <2s>` | Temporarily mute notifications (`30m`, `2h`, `1d`) |
| `/pause` / `/resume` | `/duraklat` / `/devam` | Pause or resume notifications |

> **Tip:** Both English and Turkish commands work regardless of your `LANGUAGE` setting — `LANGUAGE` controls the `/` menu, bot replies, and AI note language.

---

## 🛠️ Updating & Logs

```bash
# View live logs
docker compose logs -f

# Update after pulling new changes
git pull && docker compose up -d --build
```

---

## 📄 License
MIT License — see [LICENSE](LICENSE).
