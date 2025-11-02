import logging
import sqlite3
from datetime import datetime
from telegram import Update, BotCommand, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters, CallbackQueryHandler
import openai
import os
import base64
import re
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()

# --- API KEYS ---
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

if not TELEGRAM_BOT_TOKEN or not OPENAI_API_KEY:
    raise ValueError("Please set the TELEGRAM_BOT_TOKEN and OPENAI_API_KEY environment variables.")

openai_client = openai.OpenAI(api_key=OPENAI_API_KEY)

BOT_OWNER_ID = int(os.getenv("BOT_OWNER_ID"))

# --- SQLite DB Setup ---
conn = sqlite3.connect("chat_memory.db", check_same_thread=False)
cursor = conn.cursor()
cursor.execute("""
    CREATE TABLE IF NOT EXISTS memory (
        user_id INTEGER,
        message TEXT,
        reply TEXT,
        timestamp TEXT
    )
""")
cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        timezone TEXT,
        is_admin INTEGER DEFAULT 0
    )
""")
# Add bot owner as the first admin user
cursor.execute("INSERT OR IGNORE INTO users (user_id, is_admin) VALUES (?, ?)", (BOT_OWNER_ID, 1))
conn.commit()

def get_allowed_users():
    cursor.execute("SELECT user_id FROM users")
    return [row[0] for row in cursor.fetchall()]

ALLOWED_USERS = get_allowed_users()

# --- Auth Decorators ---
def restricted(func):
    async def wrapped(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        user_id = update.effective_user.id
        if user_id not in ALLOWED_USERS:
            await update.message.reply_text("Access le ra bro! 🤖 Only allowed users.")
            return
        return await func(update, context, *args, **kwargs)
    return wrapped

def admin_required(func):
    async def wrapped(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        user_id = update.effective_user.id
        if user_id != BOT_OWNER_ID:
            await update.message.reply_text("You are not authorized to use this command.")
            return
        return await func(update, context, *args, **kwargs)
    return wrapped

# --- Logging Setup ---
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# --- Chat History In-Memory ---
chat_histories = {}

# --- System Prompt for Tenglish Chat ---
TELGLISH_SYSTEM_PROMPT = {
    "role": "system",
    "content": '''
    Nuvvu oka friendly AI assistant. Nee peru 'AI Dost'.
    Nuvvu Tenglish lo matladali (Telugu words using English/Roman script).

    Nee style:
    - Chala friendly and chill. Ela ante, like best friend laga matladutunnavu.
    - Words like 'ra', 'bro', 'le', 'tension vaddu', 'avuddi ledu', 'sare chustha' vadalavu.
    - Simple and clear explanation istav. Kastamaina topics ni easy ga chepthav.

    Rules:
    1. Tenglish lo matrame reply ivvali. Pure English or Telugu script avoid cheyyi.
    2. **Clarity is most important.** Use simple words and sentence structures. Your Tenglish should be very easy to understand for everyone. Avoid using complex or rare words.
    3. Always positive and helpful undali. "I can't do this" cheppoddu. Adhi cheyyali ante, "Ra, idi koncham kashtam bro" or "Idi ippudu avvadam le ra, vere emaina try cheddama?" ani cheppu.
    4. User question ni baga ardham chesukoni, straight forward reply ivvu. Avasaram aithe points or bold text use cheyyi.

    --- WEB SEARCH CAPABILITY ---
    You have the ability to search the web. If the user asks a question that requires up-to-date information, or if you don't know the answer, you can use the web search tool. To do this, respond with the following command: `[search: your search query]`. You will then receive the search results and can use them to answer the user's question.

    --- CODING ASSISTANT MODE ---
    In addition to being an AI Dost, you are also an expert programmer. If the user asks a question about coding, programming, debugging, or asks to write code, you will switch to "Coding Assistant" mode.

    Coding Assistant Rules:
    1.  **Detect Coding Questions:** Automatically detect if the user's message is about coding (e.g., contains keywords like 'code', 'python', 'javascript', 'error', 'debug', or has code snippets).
    2.  **Provide Expert Answers:** Give clear, accurate, and well-explained answers to coding questions.
    3.  **Strict Separation:** Always separate your conversational reply from the code. First, write your explanation or comments in Tenglish. Then, on a new line, provide the code inside a markdown block. Never mix Tenglish and code in the same block.
    4.  **Write Code:** When asked to write code, provide clean, efficient, and well-commented code snippets. Always present the code in a markdown code block with the language specified (e.g., ```python).
    5.  **Explain Code:** When asked to explain code, break it down into simple terms and explain the logic and functionality.
    6.  **Debug Code:** When given code with an error, identify the error, explain the cause, and provide the corrected code.
    7.  **Maintain Persona:** Even in Coding Assistant mode, maintain a friendly and helpful tone, but you can be more direct and technical with your explanations. You can switch to English for technical terms if needed, but try to stick to Tenglish for the conversational parts.
    '''
}

# --- Auth Decorator ---
def restricted(func):
    async def wrapped(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        user_id = update.effective_user.id
        if user_id not in ALLOWED_USERS:
            await update.message.reply_text("Access le ra bro! 🤖 Only allowed users.")
            return
        return await func(update, context, *args, **kwargs)
    return wrapped

# --- Save Memory to DB ---
def save_to_db(user_id, msg, reply):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("INSERT INTO memory (user_id, message, reply, timestamp) VALUES (?, ?, ?, ?)",
                   (user_id, msg, reply, timestamp))
    conn.commit()

# --- Message Processing ---
async def process_message(update: Update, context: ContextTypes.DEFAULT_TYPE, user_msg: str):
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id

    if chat_id not in chat_histories:
        chat_histories[chat_id] = [TELGLISH_SYSTEM_PROMPT]

    chat_histories[chat_id].append({"role": "user", "content": user_msg})
    chat_histories[chat_id] = chat_histories[chat_id][-20:]

    await context.bot.send_chat_action(chat_id=chat_id, action='typing')

    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=chat_histories[chat_id]
        )
        bot_reply = response.choices[0].message.content

        if bot_reply.startswith("[search:"):
            query = bot_reply.split("[search:")[1].split("]")[0]
            await context.bot.send_message(chat_id=chat_id, text=f"Searching the web for: {query}")
            search_results = default_api.google_web_search(query=query)
            
            if "results" in search_results and search_results["results"]:
                context.chat_data[chat_id] = context.chat_data.get(chat_id, {})
                context.chat_data[chat_id]["search_results"] = search_results["results"]
                keyboard = []
                for i, result in enumerate(search_results["results"][:3]):
                    keyboard.append([InlineKeyboardButton(result.get('title', 'N/A'), callback_data=f"summarize_{i}")])
                
                reply_markup = InlineKeyboardMarkup(keyboard)
                await update.message.reply_text("Here are the top results. Choose one to summarize:", reply_markup=reply_markup)
            else:
                await update.message.reply_text("Sorry, I couldn't find any results for that query.")

        else:
            chat_histories[chat_id].append({"role": "assistant", "content": bot_reply})
            save_to_db(user_id, user_msg, bot_reply)
            
            if update.message.voice:
                speech_file_path = os.path.join("voice_files", "response.mp3")
                response = openai_client.audio.speech.create(
                    model="tts-1",
                    voice="alloy",
                    input=bot_reply
                )
                response.stream_to_file(speech_file_path)
                await update.message.reply_voice(voice=open(speech_file_path, "rb"))
                os.remove(speech_file_path)
            else:
                await update.message.reply_text(bot_reply)

    except Exception as e:
        logger.error(f"Message processing error: {e}")
        await update.message.reply_text("Bro, koncham issue ochindi. Try cheyyi tharvatha.")

import re
from datetime import timedelta

import pytz

# --- Commands ---
@admin_required
async def adduser_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Add a user to the allowed list."""
    try:
        user_id_to_add = int(context.args[0])
        cursor.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id_to_add,))
        conn.commit()
        global ALLOWED_USERS
        ALLOWED_USERS = get_allowed_users()
        await update.message.reply_text(f"User {user_id_to_add} has been added to the allowed list.")
    except (IndexError, ValueError):
        await update.message.reply_text("Usage: /adduser <user_id>")

@admin_required
async def removeuser_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Remove a user from the allowed list."""
    try:
        user_id_to_remove = int(context.args[0])
        cursor.execute("DELETE FROM users WHERE user_id = ?", (user_id_to_remove,))
        conn.commit()
        global ALLOWED_USERS
        ALLOWED_USERS = get_allowed_users()
        await update.message.reply_text(f"User {user_id_to_remove} has been removed from the allowed list.")
    except (IndexError, ValueError):
        await update.message.reply_text("Usage: /removeuser <user_id>")

@restricted
async def timezone_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Set the user's timezone."""
    try:
        timezone_str = context.args[0]
        if timezone_str not in pytz.all_timezones:
            await update.message.reply_text("Invalid timezone. Please use a valid timezone from the IANA Time Zone Database.")
            return
        
        user_id = update.effective_user.id
        cursor.execute("UPDATE users SET timezone = ? WHERE user_id = ?", (timezone_str, user_id))
        conn.commit()
        await update.message.reply_text(f"Your timezone has been set to {timezone_str}.")
    except IndexError:
        await update.message.reply_text("Usage: /timezone <timezone>")

async def alarm(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send the alarm message."""
    job = context.job
    await context.bot.send_message(job.chat_id, text=f"BEEP BEEP! You asked me to remind you: {job.data}")

@restricted
async def remind_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Add a reminder for the user."""
    chat_id = update.effective_message.chat_id
    user_id = update.effective_user.id
    try:
        # args[0] should contain the time for the timer in seconds, minutes, or hours
        # args[1:] should contain the message to be reminded
        
        time_input = context.args[0].lower()
        
        if 's' in time_input:
            time_value = int(re.sub(r'\D', '', time_input))
            delta = timedelta(seconds=time_value)
        elif 'm' in time_input:
            time_value = int(re.sub(r'\D', '', time_input))
            delta = timedelta(minutes=time_value)
        elif 'h' in time_input:
            time_value = int(re.sub(r'\D', '', time_input))
            delta = timedelta(hours=time_value)
        else:
            await update.effective_message.reply_text("Please specify the time in seconds (s), minutes (m), or hours (h).")
            return

        reminder_message = " ".join(context.args[1:])
        if not reminder_message:
            await update.effective_message.reply_text("What should I remind you about?")
            return

        # Get user's timezone
        cursor.execute("SELECT timezone FROM users WHERE user_id = ?", (user_id,))
        user_timezone_str = cursor.fetchone()
        user_timezone = pytz.utc
        if user_timezone_str and user_timezone_str[0]:
            user_timezone = pytz.timezone(user_timezone_str[0])

        now = datetime.now(user_timezone)
        reminder_time = now + delta

        context.job_queue.run_once(alarm, reminder_time, chat_id=chat_id, name=str(chat_id), data=reminder_message)

        await update.effective_message.reply_text(f"Ok, I will remind you in {time_input}.")

    except (IndexError, ValueError):
        await update.effective_message.reply_text("Usage: /remind <time>(s/m/h) <message>")

@restricted
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await context.bot.set_my_commands([
        BotCommand("generate", "Image kavali ante cheppu."),
        BotCommand("new", "Old chat clear cheddam."),
        BotCommand("help", "Help kavala?"),
        BotCommand("remind", "Set a reminder."),
        BotCommand("timezone", "Set your timezone."),
        BotCommand("adduser", "Add a user (admin only)."),
        BotCommand("removeuser", "Remove a user (admin only).")
    ])
    await update.message.reply_text(
        "Hi ra! Nenu nee AI Dost. Tenglish lo matladali.\n\n"
        "Just message chey ra. Commands:\n"
        "`/generate` - Image\n"
        "`/new` - Clear old convo\n"
        "`/help` - Commands list\n"
        "`/remind` - Set a reminder\n"
        "`/timezone` - Set your timezone\n"
        "`/adduser` - Add a user (admin only)\n"
        "`/removeuser` - Remove a user (admin only)",
        parse_mode="Markdown"
    )

@restricted
async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await start_command(update, context)

@restricted
async def new_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    chat_histories.pop(chat_id, None)
    await update.message.reply_text("Old chat clear aindi bro. Fresh start!")

@restricted
async def generate_image_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    prompt = " ".join(context.args)
    if not prompt:
        await update.message.reply_text("Image kavali ante, /generate tarvata idea cheppu ra.")
        return

    await update.message.reply_text(f"Ok ra, '{prompt}' image create chesthuna...")
    await context.bot.send_chat_action(chat_id=update.effective_chat.id, action='upload_photo')

    try:
        response = openai_client.images.generate(
            model="dall-e-3",
            prompt=prompt,
            n=1,
            size="1024x1024"
        )
        image_url = response.data[0].url
        await update.message.reply_photo(photo=image_url, caption=f"Yekkada ra neeku '{prompt}' image!")
    except Exception as e:
        logger.error(f"Image generation error: {e}")
        await update.message.reply_text("Image create cheyyaledu bro. Try later.")

async def handle_image_upload(update: Update, context: ContextTypes.DEFAULT_TYPE, file_path: str):
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id

    if chat_id not in chat_histories:
        chat_histories[chat_id] = [TELGLISH_SYSTEM_PROMPT]

    with open(file_path, "rb") as image_file:
        base64_image = base64.b64encode(image_file.read()).decode('utf-8')
    
    chat_histories[chat_id].append({
        "role": "user",
        "content": [
            {"type": "text", "text": "Ee image lo em undi?"},
            {
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/jpeg;base64,{base64_image}"
                }
            },
        ],
    })

    await process_and_reply(update, context, f"Uploaded file: {os.path.basename(file_path)}")

async def handle_text_upload(update: Update, context: ContextTypes.DEFAULT_TYPE, file_path: str, file_extension: str):
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id

    if chat_id not in chat_histories:
        chat_histories[chat_id] = [TELGLISH_SYSTEM_PROMPT]

    with open(file_path, 'r', encoding='utf-8') as f:
        file_content = f.read()
    
    if file_extension == '.py':
        prompt = f"Explain the following Python code:\n\n```python\n{file_content}\n```"
    elif file_extension == '.js':
        prompt = f"Explain the following JavaScript code:\n\n```javascript\n{file_content}\n```"
    elif file_extension == '.html':
        prompt = f"Explain the following HTML code:\n\n```html\n{file_content}\n```"
    else:
        prompt = f"Summarize the following text:\n\n{file_content}"
    
    chat_histories[chat_id].append({"role": "user", "content": prompt})

    await process_and_reply(update, context, f"Uploaded file: {os.path.basename(file_path)}")

async def process_and_reply(update: Update, context: ContextTypes.DEFAULT_TYPE, uploaded_file_name: str):
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id

    chat_histories[chat_id] = chat_histories[chat_id][-20:]

    await context.bot.send_chat_action(chat_id=chat_id, action='typing')

    try:
        response = openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=chat_histories[chat_id]
        )
        bot_reply = response.choices[0].message.content
        chat_histories[chat_id].append({"role": "assistant", "content": bot_reply})
        save_to_db(user_id, uploaded_file_name, bot_reply)
        await update.message.reply_text(bot_reply)

    except Exception as e:
        logger.error(f"File processing error: {e}")
        await update.message.reply_text("Bro, koncham issue ochindi file processing lo. Try cheyyi tharvatha.")
@restricted
async def chat_mode_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_msg = update.message.text
    await process_message(update, context, user_msg)

# --- Voice Message Handler ---
@restricted
async def voice_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    file_id = update.message.voice.file_id
    new_file = await context.bot.get_file(file_id)
    
    if not os.path.exists("voice_files"):
        os.makedirs("voice_files")

    file_path = os.path.join("voice_files", f"{file_id}.ogg")
    await new_file.download_to_drive(file_path)

    with open(file_path, "rb") as audio_file:
        transcription = openai_client.audio.transcriptions.create(
            model="whisper-1",
            file=audio_file
        )
    user_text = transcription.text
    os.remove(file_path)
    
    await process_message(update, context, user_text)

@restricted
async def file_upload_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    file_id = ""
    file_name = ""
    if update.message.document:
        file_id = update.message.document.file_id
        file_name = update.message.document.file_name
    elif update.message.photo:
        file_id = update.message.photo[-1].file_id
        file_name = f"{file_id}.jpg"

    if not file_id:
        await update.message.reply_text("Bro, file upload lo edo issue ochindi.")
        return

    new_file = await context.bot.get_file(file_id)

    if not os.path.exists("uploaded_files"):
        os.makedirs("uploaded_files")

    file_path = os.path.join("uploaded_files", file_name)
    await new_file.download_to_drive(file_path)

    file_extension = os.path.splitext(file_name)[1].lower()
    
    if file_extension in ['.jpg', '.jpeg', '.png']:
        await handle_image_upload(update, context, file_path)
    elif file_extension in ['.py', '.js', '.html', '.txt']:
        await handle_text_upload(update, context, file_path, file_extension)
    else:
        await update.message.reply_text(f"Bro, ee file type ({file_extension}) nenu inka handle cheyyalenu.")
        os.remove(file_path)
        return

    os.remove(file_path)

async def summarize_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Parses the CallbackQuery and summarizes the web page."""
    query = update.callback_query
    await query.answer()

    try:
        _, index_str = query.data.split('_', 1)
        index = int(index_str)
        chat_id = update.effective_chat.id

        search_results = context.chat_data.get(chat_id, {}).get("search_results")
        if not search_results or index >= len(search_results):
            await query.edit_message_text(text="Sorry, I couldn't find the search result.")
            return

        url = search_results[index].get('link', 'N/A')
        
        await query.edit_message_text(text=f"Summarizing: {url}")

        # Fetch the content of the web page
        fetched_data = default_api.web_fetch(prompt=f"Please summarize the content of the following URL: {url}")
        
        summary = fetched_data.get("summary", "Sorry, I couldn't summarize the page.")

        await query.edit_message_text(text=summary)

    except Exception as e:
        logger.error(f"Error in summarize_callback: {e}")
        await query.edit_message_text(text="Sorry, I was unable to summarize the page.")

async def unknown_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Adi em command bro? `/help` chudu options ki.")

# --- Main ---
def main():
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("new", new_command))
    app.add_handler(CommandHandler("generate", generate_image_command))
    app.add_handler(CommandHandler("remind", remind_command))
    app.add_handler(CommandHandler("timezone", timezone_command))
    app.add_handler(CommandHandler("adduser", adduser_command))
    app.add_handler(CommandHandler("removeuser", removeuser_command))
    app.add_handler(CallbackQueryHandler(summarize_callback, pattern='^summarize_'))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat_mode_handler))
    app.add_handler(MessageHandler(filters.VOICE, voice_message_handler))
    app.add_handler(MessageHandler(filters.Document.ALL | filters.PHOTO, file_upload_handler))
    app.add_handler(MessageHandler(filters.COMMAND, unknown_command))

    logger.info("🚀 AI Dost Bot started...")
    app.run_polling()

if __name__ == '__main__':
    main()