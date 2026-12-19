import asyncio
import json
import logging
import os
from pathlib import Path

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile

BASE_DIR = Path(__file__).parent
CATALOG_PATH = BASE_DIR / "catalog.json"
MUSIC_DIR = BASE_DIR / "music"
TOKEN = os.getenv("BOT_TOKEN")

logging.basicConfig(level=logging.INFO)
dp = Dispatcher()


def load_catalog():
    if not CATALOG_PATH.exists():
        return []
    with CATALOG_PATH.open("r", encoding="utf-8") as f:
        items = json.load(f)
    valid = []
    for item in items:
        path = (MUSIC_DIR / item["file"]).resolve()
        # Only allow files inside the music directory.
        if MUSIC_DIR.resolve() in path.parents and path.is_file() and path.suffix.lower() == ".mp3":
            valid.append({**item, "_path": path})
    return valid


def search_tracks(query: str):
    q = query.casefold().strip()
    if not q:
        return []
    tracks = load_catalog()
    matches = []
    for track in tracks:
        title = track.get("title", "")
        artist = track.get("artist", "")
        haystack = f"{title} {artist}".casefold()
        if q in haystack or all(word in haystack for word in q.split()):
            matches.append(track)
    return matches[:10]


@dp.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "Сәлем! 🎵 Маған әннің атауын немесе орындаушының атын жаз.\n"
        "Мен рұқсат етілген MP3 кітапханасынан іздеп беремін.\n\n"
        "Мысалы: Imagine Dragons немесе Believer"
    )


@dp.message(Command("help"))
async def help_cmd(message: Message):
    await message.answer("Ән атауын не орындаушыны жазыңыз. /start — бастау.")


@dp.message(F.text)
async def search(message: Message):
    query = message.text.strip()
    results = search_tracks(query)
    if not results:
        await message.answer("Бұл атаумен ән табылмады. Басқа атаумен іздеп көріңіз.")
        return

    rows = []
    for i, track in enumerate(results):
        label = f'{track.get("artist", "Белгісіз")} — {track.get("title", "Атаусыз")}'
        rows.append([InlineKeyboardButton(text=label[:60], callback_data=f"track:{i}:{query[:40]}")])

    # Store only a small result set in callback data is not reliable across users;
    # use stable catalog index for the current catalog.
    catalog = load_catalog()
    index_by_file = {str(t["_path"]): i for i, t in enumerate(catalog)}
    rows = []
    for track in results:
        idx = index_by_file[str(track["_path"])]
        label = f'{track.get("artist", "Белгісіз")} — {track.get("title", "Атаусыз")}'
        rows.append([InlineKeyboardButton(text=label[:60], callback_data=f"play:{idx}")])

    await message.answer("Табылған әндер:", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))


@dp.callback_query(F.data.startswith("play:"))
async def play(callback: CallbackQuery):
    try:
        index = int(callback.data.split(":", 1)[1])
        catalog = load_catalog()
        track = catalog[index]
    except (ValueError, IndexError, KeyError):
        await callback.answer("Ән қазір қолжетімсіз.", show_alert=True)
        return

    caption = f'{track.get("artist", "Белгісіз")} — {track.get("title", "Атаусыз")}'
    await callback.message.answer_audio(
        audio=FSInputFile(track["_path"]),
        title=track.get("title", "Атаусыз"),
        performer=track.get("artist", "Белгісіз"),
        caption=caption
    )
    await callback.answer()


async def main():
    if not TOKEN:
        raise RuntimeError("BOT_TOKEN орнатылмаған. .env файлын толтырыңыз.")
    MUSIC_DIR.mkdir(exist_ok=True)
    bot = Bot(TOKEN)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
