# 🎬 Telegram Бот-Сценарист

Бот ищет горячие новости через интернет и генерирует готовый сценарий, заголовок, описание и хэштеги.

---

## ⚡ Быстрый запуск (5 шагов)

### Шаг 1 — Создай Telegram бота
1. Открой @BotFather в Telegram
2. Отправь команду `/newbot`
3. Придумай имя и username для бота
4. Скопируй полученный **токен** (выглядит как `1234567890:AAHdqTcvCH1vGWJxfSeofSs4tErbzDCUtA5x`)

### Шаг 2 — Получи API ключ Anthropic
1. Зайди на https://console.anthropic.com
2. API Keys → Create Key
3. Скопируй ключ (начинается с `sk-ant-...`)

### Шаг 3 — Задеплой на Railway (бесплатно)
1. Зайди на https://railway.app и зарегистрируйся (через GitHub)
2. New Project → Deploy from GitHub repo
3. Загрузи файлы `bot.py` и `requirements.txt` в GitHub репозиторий
4. В Railway перейди в Settings → Variables и добавь:
   - `TELEGRAM_BOT_TOKEN` = твой токен от BotFather
   - `ANTHROPIC_API_KEY` = твой ключ от Anthropic
5. Deploy — готово!

### Альтернатива: запуск локально (для теста)
```bash
# Установи зависимости
pip install -r requirements.txt

# Задай переменные окружения
export TELEGRAM_BOT_TOKEN="твой_токен"
export ANTHROPIC_API_KEY="твой_ключ"

# Запусти
python bot.py
```

---

## 🤖 Как пользоваться ботом

1. Напиши `/start`
2. Выбери тему блога (или введи свою)
3. Выбери формат видео (Shorts, TikTok, YouTube)
4. Выбери одну из 4 найденных горячих новостей
5. Получи готовый сценарий!

---

## 📁 Структура файлов

```
telegram_scriptwriter_bot/
├── bot.py           # Основной код бота
├── requirements.txt # Зависимости Python
└── README.md        # Эта инструкция
```

---

## 💡 Советы

- Бот использует веб-поиск Anthropic для поиска актуальных новостей
- Каждый запрос стоит ~0.01-0.03$ (очень дёшево)
- Railway бесплатный план даёт 500 часов/месяц — хватит на постоянную работу
- Можно запускать бота несколько раз в день для разных тем
