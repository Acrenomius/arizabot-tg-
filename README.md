# AI FAQ & Lead Bot (Telegram)

A ready-to-use Telegram bot for small businesses and education centers built with **aiogram 3**, **Gemini API**, and **SQLite**.

## Features
- **24/7 AI FAQ Assistant:** Answers customer questions using Google Gemini (`gemini-2.5-flash`) with custom business context.
- **Lead Collection Form (FSM):** Collects customer name, phone number, and inquiry.
- **Admin Notification:** Instantly forwards every new lead to the admin on Telegram.
- **SQLite Storage:** Saves leads locally; admins can view recent requests with `/leads`.

## Setup
1. Clone the repository:
   ```bash
   git clone [https://github.com/acrenomius/ai-faq-lead-bot.git](https://github.com/acrenomius/ai-faq-lead-bot.git)
   cd ai-faq-lead-bot