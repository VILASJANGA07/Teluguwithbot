# AI Dost - Telugu-English Telegram Bot

AI Dost is a friendly, multi-functional Telegram bot that communicates in "Tenglish" (a mix of Telugu and English). It's designed to be your helpful AI friend, capable of chatting, generating images, setting reminders, and even assisting with coding questions.

## Features

- **Conversational AI:** Chat with AI Dost in a natural, friendly Tenglish dialect.
- **Image Generation:** Create images from text prompts using DALL-E 3.
- **Voice Messages:** Send voice messages and get a transcribed response.
- **File Uploads:** Upload images for analysis or text files for summarization/explanation.
- **Web Search:** The bot can search the web for up-to-date information.
- **Coding Assistant:** Get help with programming questions, code explanations, and debugging.
- **Reminders:** Set reminders for yourself.
- **User Authentication:** The bot can be restricted to a list of allowed users.

## Installation

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/VILASJANGA07/Teluguwithbot.git
    cd Teluguwithbot
    ```

2.  **Create a virtual environment and activate it:**
    ```bash
    python -m venv venv
    source venv/bin/activate  # On Windows, use `venv\Scripts\activate`
    ```

3.  **Install the dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

4.  **Set up your environment variables:**
    Create a `.env` file in the root directory and add your API keys and bot owner ID:
    ```
    TELEGRAM_BOT_TOKEN="YOUR_TELEGRAM_BOT_TOKEN"
    OPENAI_API_KEY="YOUR_OPENAI_API_KEY"
    BOT_OWNER_ID="YOUR_TELEGRAM_USER_ID"
    ```

## Usage

Run the bot using the following command:

```bash
python main.py
```

The bot will start polling for updates. You can interact with it on Telegram.

## Commands

- `/start` or `/help`: Display the welcome message and list of commands.
- `/new`: Clear the current conversation history and start fresh.
- `/generate <prompt>`: Generate an image based on the provided text prompt.
- `/remind <time>(s/m/h) <message>`: Set a reminder.
- `/timezone <timezone>`: Set your timezone for reminders.
- `/adduser <user_id>` (Admin only): Add a user to the allowed list.
- `/removeuser <user_id>` (Admin only): Remove a user from the allowed list.

## Contributing

Contributions are welcome! Please feel free to submit a pull request or open an issue.

## License

This project is licensed under the MIT License.
