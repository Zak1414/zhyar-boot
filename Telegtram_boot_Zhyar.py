import json
import os
import re
from telegram import Update
from telegram.ext import Application, MessageHandler, ContextTypes, filters

# --- Configuration ---
BOT_TOKEN = '8153716384:AAFN_B7oX9On69TuLSymhRpyxZ451wIqmhE'
ADMIN_IDS = [1815221931, 1405786410, 931827057, 1348843485, 1432478267]
USER_DATA_FILE = 'user_data.json'

user_lookup = {}

# --- Persistence ---
def load_user_data():
    global user_lookup
    if os.path.exists(USER_DATA_FILE):
        try:
            with open(USER_DATA_FILE, 'r') as f:
                user_lookup = json.load(f)
            print(f"Loaded user data from {USER_DATA_FILE}")
        except json.JSONDecodeError:
            print("Error decoding JSON, starting with empty user data.")
            user_lookup = {}
    else:
        print("User data file not found, starting fresh.")
        user_lookup = {}

def save_user_data():
    try:
        with open(USER_DATA_FILE, 'w') as f:
            json.dump(user_lookup, f, indent=4)
        print("Saved user data.")
    except Exception as e:
        print(f"Error saving user data: {e}")

# --- Forward from user to admins ---
async def forward_to_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user
    user_id = user.id
    username = user.username or user.first_name or str(user_id)

    user_lookup[str(user_id)] = {
        "username": username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "is_bot": user.is_bot
    }
    save_user_data()

    header = f"📥 Message from @{username} (ID: {user_id}):\n------------------------------------"
    caption = update.message.caption or ""

    for admin_id in ADMIN_IDS:
        try:
            if update.message.text:
                await context.bot.send_message(chat_id=admin_id, text=f"{header}\n{update.message.text}")
            elif update.message.photo:
                await context.bot.send_photo(chat_id=admin_id, photo=update.message.photo[-1].file_id, caption=f"{header}\n{caption}")
            elif update.message.voice:
                await context.bot.send_voice(chat_id=admin_id, voice=update.message.voice.file_id, caption=f"{header}\n{caption}")
            elif update.message.document:
                await context.bot.send_document(chat_id=admin_id, document=update.message.document.file_id, caption=f"{header}\n{caption}")
            else:
                print(f"Unsupported message type from {user_id}")
        except Exception as e:
            print(f"Error sending message to admin {admin_id}: {e}")

# --- Admin reply to user (with media support) ---
async def admin_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.from_user.id not in ADMIN_IDS:
        return
    if not update.message.reply_to_message or update.message.reply_to_message.from_user.id != context.bot.id:
        return

    admin = update.message.from_user
    admin_username = admin.username or admin.first_name or str(admin.id)

    original_forwarded = update.message.reply_to_message.text or update.message.reply_to_message.caption
    match = re.search(r"\(ID: (\d+)\):", original_forwarded)

    if not match:
        await update.message.reply_text("❗ Could not find user ID in the message.")
        return

    target_user_id = int(match.group(1))
    target_user = user_lookup.get(str(target_user_id), {})
    target_username = target_user.get("username", str(target_user_id))

    try:
        # Send to the user
        if update.message.text:
            await context.bot.send_message(chat_id=target_user_id, text=update.message.text)
        elif update.message.photo:
            await context.bot.send_photo(chat_id=target_user_id, photo=update.message.photo[-1].file_id, caption=update.message.caption or "")
        elif update.message.voice:
            await context.bot.send_voice(chat_id=target_user_id, voice=update.message.voice.file_id, caption=update.message.caption or "")
        elif update.message.document:
            await context.bot.send_document(chat_id=target_user_id, document=update.message.document.file_id, caption=update.message.caption or "")
        else:
            await update.message.reply_text("⚠️ Unsupported reply type.")
            return

        await update.message.reply_text("✅ Reply sent to user.")

        # Notify other admins with the full reply
        header = f"📤 Admin @{admin_username} (ID: {admin.id}) replied to @{target_username} (ID: {target_user_id}):"

        for admin_id in ADMIN_IDS:
            if admin_id == admin.id:
                continue

            try:
                if update.message.text:
                    await context.bot.send_message(chat_id=admin_id, text=f"{header}\n------------------------------------\n{update.message.text}")
                elif update.message.photo:
                    await context.bot.send_photo(chat_id=admin_id, photo=update.message.photo[-1].file_id, caption=f"{header}\n------------------------------------\n{update.message.caption or ''}")
                elif update.message.voice:
                    await context.bot.send_voice(chat_id=admin_id, voice=update.message.voice.file_id, caption=f"{header}\n------------------------------------\n{update.message.caption or ''}")
                elif update.message.document:
                    await context.bot.send_document(chat_id=admin_id, document=update.message.document.file_id, caption=f"{header}\n------------------------------------\n{update.message.caption or ''}")
            except Exception as e:
                print(f"Error notifying admin {admin_id}: {e}")

    except Exception as e:
        await update.message.reply_text(f"❌ Failed to send reply: {e}")
        print(f"Error sending admin reply: {e}")


# --- Run Bot ---
if __name__ == '__main__':
    load_user_data()
    app = Application.builder().token(BOT_TOKEN).build()

    # Handle user messages
    app.add_handler(MessageHandler(
        filters.ChatType.PRIVATE & ~filters.User(ADMIN_IDS),
        forward_to_admin
    ))

    # Handle admin replies (text, media)
    app.add_handler(MessageHandler(
        filters.User(ADMIN_IDS) & filters.REPLY,
        admin_reply
    ))

    print("🤖 Bot is running... Press Ctrl+C to stop.")
    app.run_polling(poll_interval=1.0, timeout=30)
