import asyncio
import os
import logging
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, FSInputFile, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
from aiogram.filters import CommandStart
from aiohttp import web
from converter import convert_to_circle

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

if not TOKEN:
    raise ValueError("Токен бота не найден! Проверь файл .env")

bot = Bot(token=TOKEN)
dp = Dispatcher()

logging.basicConfig(level=logging.INFO)

pending_videos = {}

# --- Микро веб-сервер для бесплатного плана Render ---
async def health_check(request):
    return web.Response(text="Bot is alive and running!")

async def start_web_server():
    app = web.Application()
    app.router.add_get("/", health_check)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", 8080))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    print(f"🌐 Веб-сервер запущен на порту {port}")
# ----------------------------------------------------

@dp.message(CommandStart())
async def start_handler(message: Message):
    await message.answer(
        "👋 Привет! Отправь мне любое видео, и я сделаю из него аккуратный кружок!"
    )

@dp.message(F.video | F.document)
async def video_handler(message: Message):
    video = message.video
    if not video and message.document:
        if message.document.mime_type and message.document.mime_type.startswith("video/"):
            video = message.document

    if not video:
        await message.answer("⚠️ Это не видео! Пожалуйста, отправь видеофайлом или обычным видео.")
        return

    if video.file_size and video.file_size > 20 * 1024 * 1024:
        await message.answer("❌ Файл слишком большой! Telegram разрешает ботам скачивать файлы только до 20 МБ.")
        return

    duration = getattr(video, 'duration', 0) or 0
    if duration > 60:
        pending_videos[message.from_user.id] = video.file_id
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(text="✂️ Да, обрезать до 1 мин", callback_data="crop_confirm"),
                InlineKeyboardButton(text="❌ Отмена", callback_data="crop_cancel")
            ]
        ])
        await message.answer(
            f"⚠️ Ваше видео длится **{duration} сек** (кружки могут быть не дольше 60 секунд).\n\n"
            "Обрезать первые 60 секунд и сделать кружок?",
            reply_markup=kb,
            parse_mode="Markdown"
        )
        return

    await process_video(message, video.file_id)

@dp.callback_query(F.data.in_({"crop_confirm", "crop_cancel"}))
async def callback_handler(callback: CallbackQuery):
    user_id = callback.from_user.id
    
    if callback.data == "crop_cancel":
        pending_videos.pop(user_id, None)
        await callback.message.edit_text("❌ Обработка отменена.")
        await callback.answer()
        return

    file_id = pending_videos.pop(user_id, None)
    if not file_id:
        await callback.message.edit_text("⚠️ Ошибка: видео не найдено. Попробуй отправить его заново.")
        await callback.answer()
        return

    await callback.message.edit_text("⏳ Начинаю обработку...")
    await process_video(callback.message, file_id)
    await callback.answer()

@dp.message()
async def non_video_handler(message: Message):
    await message.answer("🤖 Это не видео, а другой формат! Пожалуйста, отправь мне именно видео ролик.")

async def process_video(message: Message, file_id: str):
    status_msg = await message.answer("⏳ Скачиваю видео...") if not message.text or "Начинаю" not in message.text else message

    user_id = message.chat.id
    input_file = f"temp_in_{user_id}.mp4"
    output_file = f"temp_out_{user_id}.mp4"

    try:
        file_info = await bot.get_file(file_id)
        await bot.download_file(file_info.file_path, destination=input_file)

        await status_msg.edit_text("✂️ Обрезаю и делаю кружочек...")
        await convert_to_circle(input_file, output_file)

        await status_msg.edit_text("🚀 Отправляю кружок...")
        video_note = FSInputFile(output_file)
        await message.answer_video_note(video_note)
        await status_msg.delete()

    except Exception as e:
        logging.error(f"Ошибка при обработке: {e}")
        await status_msg.edit_text("❌ Не удалось обработать видео. Попробуй другой файл.")
    finally:
        if os.path.exists(input_file):
            os.remove(input_file)
        if os.path.exists(output_file):
            os.remove(output_file)

async def main():
    print("🤖 Запускаем веб-сервер и бота...")
    await start_web_server()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())