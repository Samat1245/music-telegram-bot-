import os
import asyncio
import aiohttp

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton
)

TOKEN = "9015923486:AAHnyYqOfuITecmoIPet9Y1Hnmbfi2rN92g"
JAMENDO_ID = os.getenv("JAMENDO_CLIENT_ID")

if not TOKEN:
    raise RuntimeError("BOT_TOKEN табылмады!")

if not JAMENDO_ID:
    raise RuntimeError("JAMENDO_CLIENT_ID табылмады!")

bot = Bot(token=TOKEN)
dp = Dispatcher()

user_results = {}
PAGE_SIZE = 5


async def search_songs(query):
    url = "https://api.jamendo.com/v3.0/tracks/"

    params = {
        "client_id": JAMENDO_ID,
        "format": "json",
        "search": query,
        "limit": 50,
        "type": "single albumtrack",
        "audioformat": "mp32",
        "audiodlformat": "mp32",
        "include": "licenses"
    }

    timeout = aiohttp.ClientTimeout(total=30)

    async with aiohttp.ClientSession(
        timeout=timeout
    ) as session:

        async with session.get(
            url, params=params
        ) as response:

            if response.status != 200:
                print("Jamendo error:", response.status)
                return []

            data = await response.json()

    if data.get("headers", {}).get("status") != "success":
        print("API error:", data.get("headers"))
        return []

    songs = []

    for item in data.get("results", []):
        # Тек жүктеуге рұқсат берілген әндер
        if not item.get("audiodownload_allowed"):
            continue

        audio_url = item.get("audiodownload")

        if not audio_url:
            continue

        songs.append({
            "name": item.get("name", "Белгісіз ән"),
            "artist": item.get(
                "artist_name", "Белгісіз орындаушы"
            ),
            "album": item.get("album_name", ""),
            "audio": audio_url,
            "license": item.get("license_ccurl", ""),
            "link": item.get("shareurl", "")
        })

    return songs


def make_keyboard(page):
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🎵 Тағы 5 ән",
                    callback_data=f"page:{page + 1}"
                )
            ]
        ]
    )


@dp.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "🎵 MUSIC BOT\n\n"
        "Сәлем! Әншінің атын немесе ән атауын жаз.\n\n"
        "Мен толық аудио нұсқасы қолжетімді "
        "әндерді іздеймін!"
    )


async def show_songs(message, user_id, page=0):
    songs = user_results.get(user_id, [])

    start = page * PAGE_SIZE
    selected = songs[start:start + PAGE_SIZE]

    if not selected:
        await message.answer("❌ Басқа ән табылмады.")
        return

    await message.answer(
        f"🎶 Табылған әндер: {len(songs)}\n"
        f"📃 {page + 1}-бет"
    )

    for song in selected:
        caption = (
            f"🎵 {song['name']}\n"
            f"👤 {song['artist']}\n"
            f"💿 {song['album']}\n"
            f"📜 Лицензия: {song['license']}"
        )

        try:
            await message.answer_audio(
                audio=song["audio"],
                title=song["name"],
                performer=song["artist"],
                caption=caption[:1000]
            )

        except Exception as error:
            print("Audio sending error:", error)

            await message.answer(
                "Бұл аудионы жіберу мүмкін болмады.\n"
                + caption
            )

    if len(songs) > start + PAGE_SIZE:
        await message.answer(
            "Келесі әндерді тыңдау:",
            reply_markup=make_keyboard(page)
        )


@dp.message(F.text)
async def find_song(message: Message):
    query = message.text.strip()

    if not query or query.startswith("/"):
        return

    waiting = await message.answer(
        f"🔎 «{query}» ізделіп жатыр..."
    )

    try:
        songs = await search_songs(query)

        if not songs:
            await waiting.edit_text(
                "😔 Толық аудиосы қолжетімді ән табылмады.\n\n"
                "Басқа атаумен іздеп көр."
            )
            return

        user_results[message.from_user.id] = songs

        await waiting.delete()

        await show_songs(
            message,
            message.from_user.id,
            0
        )

    except Exception as error:
        print("Search error:", error)

        await waiting.edit_text(
            "⚠️ Қате шықты. Кейін қайталап көр."
        )


@dp.callback_query(F.data.startswith("page:"))
async def next_page(callback: CallbackQuery):
    user_id = callback.from_user.id

    try:
        page = int(callback.data.split(":")[1])
    except (ValueError, IndexError):
        await callback.answer("Қате батырма!")
        return

    songs = user_results.get(user_id, [])

    if not songs:
        await callback.answer(
            "Алдымен ән ізде!",
            show_alert=True
        )
        return

    if page * PAGE_SIZE >= len(songs):
        await callback.answer("Басқа ән жоқ!")
        return

    await callback.answer("🎵 Келесі әндер")

    await show_songs(
        callback.message,
        user_id,
        page
    )


async def main():
    print("🎵 MUSIC BOT STARTED!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
