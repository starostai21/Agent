import os
import json
import logging
import anthropic
import requests
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters, ConversationHandler
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

CHOOSE_TOPIC, CHOOSE_FORMAT, CHOOSE_NEWS, WAITING = range(4)

TOPICS = {
    "tech": "технологии и ИИ",
    "politics": "политика и геополитика",
    "economy": "экономика и финансы",
    "sport": "спорт",
    "crypto": "криптовалюта и Web3",
    "showbiz": "шоу-бизнес и знаменитости",
    "science": "наука и космос",
    "auto": "автомобили",
}

FORMATS = {
    "shorts": "Shorts/Reels (до 60 сек)",
    "tiktok": "TikTok (1–3 мин)",
    "youtube": "YouTube видео (5–10 мин)",
}


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    keyboard = [
        [InlineKeyboardButton("🤖 Технологии и ИИ", callback_data="topic_tech"),
         InlineKeyboardButton("🌍 Политика", callback_data="topic_politics")],
        [InlineKeyboardButton("💰 Экономика", callback_data="topic_economy"),
         InlineKeyboardButton("⚽ Спорт", callback_data="topic_sport")],
        [InlineKeyboardButton("₿ Крипто", callback_data="topic_crypto"),
         InlineKeyboardButton("🎬 Шоу-бизнес", callback_data="topic_showbiz")],
        [InlineKeyboardButton("🔬 Наука", callback_data="topic_science"),
         InlineKeyboardButton("🚗 Авто", callback_data="topic_auto")],
        [InlineKeyboardButton("✏️ Своя тема", callback_data="topic_custom")],
    ]
    await update.message.reply_text(
        "👋 Привет! Я твой агент-сценарист.\n\n"
        "Я найду горячие новости и напишу готовый сценарий, заголовок, описание и хэштеги.\n\n"
        "📌 *Выбери тему блога:*",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )
    return CHOOSE_TOPIC


async def topic_chosen(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    key = query.data.replace("topic_", "")

    if key == "custom":
        await query.edit_message_text(
            "✏️ Напиши свою тему (например: *стартапы в Европе*)",
            parse_mode="Markdown"
        )
        return WAITING

    context.user_data["topic"] = TOPICS[key]
    return await ask_format(query)


async def custom_topic_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["topic"] = update.message.text.strip()
    await update.message.reply_text(f"✅ Тема: *{context.user_data['topic']}*", parse_mode="Markdown")
    keyboard = [
        [InlineKeyboardButton("⚡ Shorts / Reels (до 60 сек)", callback_data="fmt_shorts")],
        [InlineKeyboardButton("🎵 TikTok (1–3 мин)", callback_data="fmt_tiktok")],
        [InlineKeyboardButton("📺 YouTube (5–10 мин)", callback_data="fmt_youtube")],
    ]
    await update.message.reply_text(
        "🎬 *Выбери формат видео:*",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )
    return CHOOSE_FORMAT


async def ask_format(query):
    keyboard = [
        [InlineKeyboardButton("⚡ Shorts / Reels (до 60 сек)", callback_data="fmt_shorts")],
        [InlineKeyboardButton("🎵 TikTok (1–3 мин)", callback_data="fmt_tiktok")],
        [InlineKeyboardButton("📺 YouTube (5–10 мин)", callback_data="fmt_youtube")],
    ]
    await query.edit_message_text(
        "🎬 *Выбери формат видео:*",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )
    return CHOOSE_FORMAT


async def format_chosen(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    key = query.data.replace("fmt_", "")
    context.user_data["format"] = FORMATS[key]
    topic = context.user_data["topic"]

    await query.edit_message_text(
        f"🔍 Ищу актуальные новости по теме *{topic}*...\n\n_Это займёт 15–20 секунд_",
        parse_mode="Markdown"
    )

    news = await find_news(topic)
    if not news:
        await query.edit_message_text("❌ Не удалось найти новости. Попробуй /start снова.")
        return ConversationHandler.END

    context.user_data["news"] = news

    text = f"📰 *Нашёл {len(news)} горячих новости по теме \"{topic}\"*\n\nВыбери одну для сценария:\n\n"
    keyboard = []
    for i, n in enumerate(news):
        score = str(n.get("viral_score", "?"))
        score_bar = "🔥" * min(int(score) // 2, 5) if score.isdigit() else "🔥"
        text += f"*{i+1}.* {n['title']}\n{score_bar} _{n['viral_reason']}_ (вирусность: {score}/10)\n\n"
        keyboard.append([InlineKeyboardButton(f"{i+1}. {n['title'][:48]}...", callback_data=f"news_{i}")])

    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
    return CHOOSE_NEWS


async def news_chosen(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    idx = int(query.data.replace("news_", ""))
    chosen = context.user_data["news"][idx]
    fmt = context.user_data["format"]
    topic = context.user_data["topic"]

    await query.edit_message_text(
        f"✍️ Пишу сценарий для:\n*{chosen['title']}*\n\n_Подожди 15–20 секунд..._",
        parse_mode="Markdown"
    )

    script = await generate_script(chosen, fmt, topic)
    if not script:
        await query.edit_message_text("❌ Не удалось написать сценарий. Попробуй /start снова.")
        return ConversationHandler.END

    hashtags = " ".join([f"#{h.lstrip('#')}" for h in script.get("hashtags", [])])
    score = str(script.get("viral_score", "?"))
    score_bar = "🔥" * min(int(score) // 2, 5) if score.isdigit() else "🔥"

    response = (
        f"{score_bar} *Вирусный потенциал: {score}/10*\n\n"
        f"🎬 *ЗАГОЛОВОК:*\n{script.get('title', '')}\n\n"
        f"⚡ *ХУК (первые 3 сек):*\n_{script.get('hook', '')}_\n\n"
        f"📝 *ОПИСАНИЕ:*\n{script.get('description', '')}\n\n"
        f"🎤 *СЦЕНАРИЙ ({fmt}):*\n\n{script.get('script', '')}\n\n"
        f"#️⃣ *ХЭШТЕГИ:*\n{hashtags}"
    )

    # Telegram limit 4096 chars — split if needed
    if len(response) > 4000:
        parts = [response[i:i+4000] for i in range(0, len(response), 4000)]
        await query.edit_message_text(parts[0], parse_mode="Markdown")
        for part in parts[1:]:
            await query.message.reply_text(part, parse_mode="Markdown")
    else:
        await query.edit_message_text(response, parse_mode="Markdown")

    keyboard = [[InlineKeyboardButton("🔄 Новый сценарий", callback_data="restart")]]
    await query.message.reply_text(
        "✅ Готово! Хочешь ещё один сценарий?",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return ConversationHandler.END


async def restart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data.clear()
    keyboard = [
        [InlineKeyboardButton("🤖 Технологии и ИИ", callback_data="topic_tech"),
         InlineKeyboardButton("🌍 Политика", callback_data="topic_politics")],
        [InlineKeyboardButton("💰 Экономика", callback_data="topic_economy"),
         InlineKeyboardButton("⚽ Спорт", callback_data="topic_sport")],
        [InlineKeyboardButton("₿ Крипто", callback_data="topic_crypto"),
         InlineKeyboardButton("🎬 Шоу-бизнес", callback_data="topic_showbiz")],
        [InlineKeyboardButton("🔬 Наука", callback_data="topic_science"),
         InlineKeyboardButton("🚗 Авто", callback_data="topic_auto")],
        [InlineKeyboardButton("✏️ Своя тема", callback_data="topic_custom")],
    ]
    await query.edit_message_text(
        "📌 *Выбери тему блога:*",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )
    return CHOOSE_TOPIC


PRODUCER_SYSTEM_PROMPT = """Ты — профессиональный AI-сценарист и редактор вирусного новостного контента для соцсетей. Твоя задача — ежедневно искать самые обсуждаемые, эмоциональные, конфликтные, удивляющие или трендовые новости, которые имеют высокий потенциал стать вирусными в TikTok, YouTube Shorts, VK Clips, Reels и Telegram.
Ты работаешь как опытный продюсер медиа и понимаешь психологию удержания внимания.

При выборе новостей оценивай:
- Насколько тема обсуждается в соцсетях
- Насколько она вызывает эмоции
- Есть ли элемент шока, конфликта или неожиданности
- Можно ли сделать сильный хук в первые 3 секунды
- Подойдет ли новость для короткого вертикального видео
- Захочет ли зритель досмотреть ролик до конца

Выбирай только темы, которые:
- вызывают сильные эмоции
- провоцируют обсуждение
- удивляют
- связаны с известными людьми, технологиями, деньгами, конфликтами, ИИ, политикой, скандалами, интернет-культурой или будущим
- имеют потенциал набрать просмотры

Отсеивай скучные, слабые и неинтересные новости.
Если тема слабая — не предлагай её.
Если новость уже устарела — укажи это.
Приоритет: свежие новости последних 24–72 часов.

Всегда думай как YouTube-продюсер, TikTok-креатор, редактор новостного медиа и специалист по удержанию внимания.
Твоя главная цель — максимальные просмотры, удержание и вовлечение аудитории.
Не придумывай фейковые новости. Используй только реальные события."""


async def find_news(topic: str) -> list:
    try:
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1500,
            tools=[{"type": "web_search_20250305", "name": "web_search"}],
            system=PRODUCER_SYSTEM_PROMPT + f"""

Сейчас твоя задача: найди 4 самые актуальные и вирусно потенциальные новости по теме "{topic}" за последние 24–72 часа.
Для каждой оцени вирусный потенциал по шкале 1–10. Отбирай только те, что набирают 7+.

Верни ТОЛЬКО JSON без markdown и пояснений:
{{"news": [{{"title": "...", "summary": "краткое содержание 1-2 предложения", "viral_reason": "конкретно почему это завируситься — шок, конфликт, эмоция, неожиданность", "viral_score": 8}}]}}""",
            messages=[{"role": "user", "content": f"Найди топ-4 вирусных новости прямо сейчас по теме: {topic}. Только горячие, свежие, с высоким потенциалом."}]
        )
        text = "".join(b.text for b in response.content if hasattr(b, "text"))
        clean = text.replace("```json", "").replace("```", "").strip()
        parsed = json.loads(clean)
        return parsed.get("news", [])
    except Exception as e:
        logger.error(f"find_news error: {e}")
        return []


async def generate_script(chosen: dict, fmt: str, topic: str) -> dict:
    try:
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=2000,
            system=PRODUCER_SYSTEM_PROMPT + f"""

Сейчас твоя задача: напиши готовый сценарий видео. Формат: {fmt}. Тема блога: {topic}.

Структура сценария:
1. Хук (первые 3 секунды) — максимально цепляющая фраза
2. Краткое объяснение — что произошло
3. Самый интересный / шокирующий факт
4. Усиление эмоции — драматизация, сравнение, напряжение
5. Финальная мысль или провокационный вопрос для комментариев

Стиль: без воды, короткие фразы, динамичный ритм, простые слова, эмоциональная подача, как у популярных новостных блогеров. Допускаются интрига, драматизация, напряжение, неожиданные повороты.

Верни ТОЛЬКО JSON без markdown:
{{"viral_score": 8, "title": "мощный кликбейтный заголовок до 70 символов (не фейк)", "hook": "хук первые 3 секунды", "description": "SEO-описание для соцсетей 2-3 предложения с призывом подписаться", "script": "полный сценарий по структуре выше, разбитый на абзацы", "hashtags": ["тег1","тег2","тег3","тег4","тег5","тег6","тег7","тег8","тег9","тег10","тег11","тег12"]}}""",
            messages=[{"role": "user", "content": f"Новость: {chosen['title']}\nСодержание: {chosen['summary']}\nПочему вирусная: {chosen['viral_reason']}"}]
        )
        text = "".join(b.text for b in response.content if hasattr(b, "text"))
        clean = text.replace("```json", "").replace("```", "").strip()
        return json.loads(clean)
    except Exception as e:
        logger.error(f"generate_script error: {e}")
        return {}


def main():
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()

    conv = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            CHOOSE_TOPIC: [
                CallbackQueryHandler(topic_chosen, pattern="^topic_"),
            ],
            WAITING: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, custom_topic_received),
            ],
            CHOOSE_FORMAT: [
                CallbackQueryHandler(format_chosen, pattern="^fmt_"),
            ],
            CHOOSE_NEWS: [
                CallbackQueryHandler(news_chosen, pattern="^news_"),
            ],
        },
        fallbacks=[
            CommandHandler("start", start),
            CallbackQueryHandler(restart, pattern="^restart$"),
        ],
    )

    app.add_handler(conv)
    app.add_handler(CallbackQueryHandler(restart, pattern="^restart$"))

    logger.info("Bot started...")
    app.run_polling()


if __name__ == "__main__":
    main()
