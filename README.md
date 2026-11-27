# SignalDeal

**Mute the noise. Only get pinged for what you actually need.**

SignalDeal is an open-source, self-hosted Telegram deal sniper & anti-FOMO bot. It quietly monitors your favorite deal channels via a Telegram userbot, evaluates incoming posts against your personal wishlist using your choice of AI model (OpenAI, Gemini, or local Ollama), and sends you a clean notification only when a real match is found.

## Features
- **Anti-FOMO Filtering:** Mute all noisy deal channels; get notified only for what you actually need.
- **Semantic AI Matching:** Add criteria like `Macbook Pro M5 Pro+` or `27 inch 4K OLED Monitor < 600$`. The AI filters out accessories, cases, and irrelevant posts.
- **BYO-AI (Bring Your Own AI):** Powered by `litellm` — use OpenAI, Google Gemini, Anthropic, or a local Ollama instance.
- **Self-Hosted & Private:** Runs in Docker with a local SQLite database.

## Quick Start
1. Copy `.env.example` to `.env` and fill in your Telegram & AI credentials.
2. Run with Docker Compose:
   ```bash
   docker compose up -d --build
   ```
3. Send `/start` to your bot on Telegram!
