#!/usr/bin/env python3
"""Batch-create Trello cards for NewsParser full implementation."""

import json
import os
import sys
import urllib.parse
import urllib.request

# Load credentials
env_path = os.path.expanduser("~/.trello/.env")
with open(env_path) as f:
    for line in f:
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            os.environ[k.strip()] = v.strip()

API_KEY = os.environ["TRELLO_KEY"]
TOKEN = os.environ["TRELLO_TOKEN"]
BOARD_ID = "6a5dee793df5d5e2e9026d4e"   # Telegram
LIST_ID = "6a5dee859f342dd453392797"    # News TODO


def trello_post(path, data):
    url = f"https://api.trello.com/1/{path}?key={API_KEY}&token={TOKEN}"
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(), method="POST")
    try:
        resp = urllib.request.urlopen(req, timeout=15)
        return json.loads(resp.read())
    except urllib.request.HTTPError as e:
        print(f"  ❌ HTTP {e.code}: {e.read().decode()[:200]}")
        return None


# ─── CARDS ──────────────────────────────────────────────────────────

CARDS = [
    # ═══ Фаза 0: Инфраструктура ═══
    {
        "name": "📦 Фаза 0.1: docker-compose.yml + Dockerfile + .env",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «Фаза 0»\n\n"
                "**Суть:** Развернуть Docker-инфраструктуру проекта\n\n"
                "**Что входит:**\n"
                "- docker-compose.yml (postgres: pgvector/pgvector:pg16, app: build .)\n"
                "- Dockerfile (python:3.12-slim, pip install -r requirements.txt)\n"
                "- .env (POSTGRES_USER/PASSWORD/DB, GROQ_API_KEY, TELEGRAM_BOT_TOKEN)\n"
                "- .dockerignore (.venv, .git, __pycache__, *.md)\n\n"
                "**Статус:** ✅ сделано (файлы созданы, build ожидает)",
    },
    {
        "name": "📦 Фаза 0.2: scripts/init_db.sql",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «0.14»\n\n"
                "**Суть:** SQL-скрипт инициализации БД\n\n"
                "**Что входит:**\n"
                "- CREATE EXTENSION vector;\n"
                "- Таблица sources (name, rss_url, topic, credibility_tier, trust_score)\n"
                "- Таблица articles (url, title, content_clean, embedding VECTOR(1024), approval_status, event_cluster_id, publish_priority)\n"
                "- Таблицы topics, article_topics, styles (для будущих фаз)\n"
                "- Индексы: IVFFlat на embedding, status, url\n\n"
                "**Статус:** ✅ сделано",
    },
    {
        "name": "📦 Фаза 0.3: config/sources.yaml — все источники",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «1.2»\n\n"
                "**Суть:** Конфиг с 11 источниками в формате имя/url/топик\n\n"
                "**Источники:** УНИАН, УП, УП(RU), BBC Ukrainian, Reuters, DW, Европравда, Радио Свобода, Интерфакс, ЛIГА, Слово i Дiло\n\n"
                "**Статус:** ✅ сделано (часть RSS не работают — см. MA.1)",
    },
    {
        "name": "📦 Фаза 0.4: requirements.txt + docker compose build + up",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «0.13 + 0.15»\n\n"
                "**Суть:** Полный requirements.txt + сборка Docker\n\n"
                "**Зависимости:** feedparser, trafilatura, psycopg[binary], pgvector, groq, sentence-transformers, streamlit, python-telegram-bot, apscheduler, rapidfuzz, beautifulsoup4, pandas, httpx, loguru, pyyaml\n\n"
                "**Действия:**\n"
                "- docker compose build\n"
                "- docker compose up -d postgres\n"
                "- Проверить: psql -U newsuser -d news_aggregator -c '\\dt'\n\n"
                "**Статус:** ❌ не начато",
    },

    # ═══ Фаза 1: MVP ═══
    {
        "name": "📡 Фаза 1.1: src/db.py — PostgreSQL+pgvector",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «Фаза 1» → «6. src/db.py»\n\n"
                "**Суть:** Модуль работы с БД\n\n"
                "**Функции:**\n"
                "- get_conn() — psycopg подключение (DB_URL из .env)\n"
                "- init_sources() — загрузка config/sources.yaml в таблицу sources\n"
                "- insert_article(source_id, url, title, content_clean, published_at, language) — INSERT OR IGNORE\n"
                "- get_articles_for_review() — новые статьи\n"
                "- mark_as_duplicate(id), approve_article(id), mark_posted(id)\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "📡 Фаза 1.2: src/fetcher.py — RSS fetch + trafilatura",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «Фаза 1» → «7. src/fetcher.py»\n\n"
                "**Суть:** Сбор новостей из RSS\n\n"
                "**Алгоритм:**\n"
                "- Для каждого активного источника: feedparser.parse(rss_url)\n"
                "- Для каждого entry (макс 30): trafilatura.fetch_url(url) → extract(include_comments=False, include_tables=False)\n"
                "- Проверка существования по URL, пропуск дублей\n"
                "- Сохранение в articles через db.insert_article()\n"
                "- Логирование: сколько новых, сколько пропущено\n\n"
                "**Статус:** ❌ не начато (есть аналог на SQLite в parser/rss.py)",
    },
    {
        "name": "📡 Фаза 1.3: src/deduper.py — простая дедупа",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «Фаза 1» + «2.4»\n\n"
                "**Суть:** Дедупликация по URL + заголовку\n\n"
                "**Функции:**\n"
                "- mark_duplicates_simple(): rapidfuzz.ratio по заголовку, порог >82%\n"
                "- mark_duplicates_advanced() — заготовка под Фазу 2 (векторный поиск)\n"
                "- mark_duplicates(): вызывает simple для новых, потом advanced\n\n"
                "**Статус:** ❌ не начато (есть аналог на SQLite в dedup/deduper.py)",
    },
    {
        "name": "📡 Фаза 1.4: src/dashboard.py — Streamlit",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «Фаза 1» → «8. src/dashboard.py»\n\n"
                "**Суть:** Веб-интерфейс для модерации\n\n"
                "**Кнопки:**\n"
                "- «🔄 Спарсить новые новости» → fetch_and_save() + mark_duplicates()\n"
                "- «🔍 Проверить дубликаты» → mark_duplicates()\n"
                "- Список новых статей: заголовок, источник, дата, превью текста\n"
                "- Кнопки «Одобрить» / «Отклонить» на каждую статью\n"
                "- Использовать pandas DataFrame + st.data_editor\n\n"
                "**Статус:** ❌ не начато (есть аналог на SQLite в ui/dashboard.py)",
    },
    {
        "name": "📡 Фаза 1.5: src/poster.py — TG публикация",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «Фаза 1» → «9. src/poster.py»\n\n"
                "**Суть:** Отправка новостей в Telegram\n\n"
                "**Функции:**\n"
                "- format_post(article) — форматирование: заголовок + краткий текст + ссылка\n"
                "- post_article(article) — sendMessage через Telegram Bot API\n"
                "- Обработка ошибок, логирование\n\n"
                "**Статус:** ❌ не начато (есть аналог на httpx в publisher/tg_bot.py)",
    },
    {
        "name": "📡 Фаза 1.6: src/main.py / run.py",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «Фаза 1» → «11. Использование»\n\n"
                "**Суть:** Точка входа: fetch_and_save() + mark_duplicates()\n\n"
                "**Команды:**\n"
                "- `docker compose run --rm app python src/main.py`\n"
                "- После: `streamlit run src/dashboard.py`\n\n"
                "**Статус:** ❌ не начато (есть main.py под SQLite)",
    },
    {
        "name": "📡 Фаза 1.7: docker compose build + test",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «11-12»\n\n"
                "**Суть:** Сборка и проверка MVP\n\n"
                "**Команды:**\n"
                "- docker compose build\n"
                "- docker compose up -d\n"
                "- docker compose run --rm app python src/main.py\n"
                "- Открыть http://<host>:8501\n\n"
                "**Статус:** ❌ не начато",
    },

    # ═══ Фаза 1+: Улучшения ═══
    {
        "name": "⚡ Фаза 1+.1: Улучшить dashboard.py",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «Часть 1: Улучшаем текущий MVP»\n\n"
                "**Суть:** Лучший UI, превью текста, цветовое кодирование\n\n"
                "**Изменения:**\n"
                "- В колонке новости — expander с полным текстом\n"
                "- Кнопки «Спарсить» и «Дубликаты» в верхней части\n"
                "- Цветовое кодирование источников\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "⚡ Фаза 1+.2: APScheduler — авто-парсинг 20 мин",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «Часть 1»\n\n"
                "**Суть:** Планировщик для автоматического сбора\n\n"
                "**Изменения:**\n"
                "- src/scheduler.py: APScheduler\n"
                "- fetch_and_save() каждые 20 минут\n"
                "- mark_duplicates() после парсинга\n"
                "- post_approved_articles() раз в 5 минут\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "⚡ Фаза 1+.3: Интеграция scheduler в main.py",
        "desc": "**Источник:** TelegramNewsChannel.md\n\n"
                "**Суть:** Планировщик стартует при запуске контейнера\n\n"
                "**Изменения:**\n"
                "- main.py — запуск планировщика в фоне\n"
                "- docker-compose command → python src/main.py\n\n"
                "**Статус:** ❌ не начато",
    },

    # ═══ Фаза 2: Embeddings ═══
    {
        "name": "🧠 Фаза 2.1: src/embedder.py — Qwen3 embeddings",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «Фаза 2» → «2.3 src/embedder.py»\n\n"
                "**Суть:** Генерация эмбеддингов для статей\n\n"
                "**Код:**\n"
                "```python\n"
                "model = SentenceTransformer('Qwen/Qwen3-Embedding-4B', device='cpu')\n"
                "def get_embedding(text): model.encode(text[:8000], normalize_embeddings=True)\n"
                "def embed_new_articles(): batch update articles SET embedding = ... WHERE embedding IS NULL LIMIT 50\n"
                "```\n"
                "**Действия:**\n"
                "- Загрузить модель (1-2 мин при первом запуске)\n"
                "- Обновить все статьи без эмбеддинга\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🧠 Фаза 2.2: deduper.py — векторный поиск (pgvector)",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «Фаза 2» → «2.4»\n\n"
                "**Суть:** Векторная дедупликация через cosine distance\n\n"
                "**SQL:**\n"
                "```sql\n"
                "SELECT id, embedding <=> %s::vector AS distance\n"
                "FROM articles WHERE published_at > NOW() - INTERVAL '14 days'\n"
                "AND embedding IS NOT NULL ORDER BY distance LIMIT 5;\n"
                "```\n"
                "**Порог:** distance < 0.18-0.22 → кандидат на дубликат\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🧠 Фаза 2.3: src/llm_judge.py — Groq LLM",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «Фаза 2» → «2.5»\n\n"
                "**Суть:** LLM точно определяет дубликат на кандидатах\n\n"
                "**Код:**\n"
                "- Model: l'ama-3.3-70b-versatile (Groq)\n"
                "- Промпт: «Это одна и та же новость? Ответь JSON: same_event, confidence, reason»\n"
                "- Вызов только для кандидатов (экономия токенов)\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🧠 Фаза 2.4: 3-уровневая дедупа в deduper.py",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «2.6»\n\n"
                "**Суть:** Интеграция URL → вектор → LLM-judge\n\n"
                "**Pipeline:**\n"
                "1. URL exact match (быстро) → дубликат\n"
                "2. Cosine similarity < 0.2 → кандидат\n"
                "3. LLM-judge на кандидате → YES/NO\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🧠 Фаза 2.5: Тест дедупа на реальных дублях",
        "desc": "**Источник:** TelegramNewsChannel.md, «2.7»\n\n"
                "**Суть:** Проверить на практике\n\n"
                "**Действия:**\n"
                "- Найти реальный дубль (одна новость в УП и BBC)\n"
                "- Запустить дедуп\n"
                "- Проверить, что distance в нужном диапазоне\n"
                "- При необходимости подправить порог\n\n"
                "**Статус:** ❌ не начато",
    },

    # ═══ Фаза 3: Автоматизация ═══
    {
        "name": "🤖 Фаза 3.1: src/post_generator.py — генерация поста",
        "desc": "**Источник:** TelegramNewsChannel.md, «Фаза 3» → «3.1»\n\n"
                "**Суть:** LLM генерирует пост для Telegram\n\n"
                "**Промпт:**\n"
                "«Сделай короткий, нейтральный и engaging пост для Telegram-канала новостей.\n"
                "Заголовок: {title}\nТекст: {content_clean[:1500]}\n\n"
                "Требования: 3-5 предложений, нейтральный тон, источник со ссылкой в конце.»\n\n"
                "**Модель:** l'ama-3.3-70b-versatile (Groq)\n"
                "**Температура:** 0.3\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🤖 Фаза 3.2: poster.py — авто-публикация",
        "desc": "**Источник:** TelegramNewsChannel.md, «3.2»\n\n"
                "**Суть:** Публиковать сгенерированные посты\n\n"
                "**Алгоритм:**\n"
                "- Для каждой утверждённой статьи: получить generated_post_text\n"
                "- Отправить в TG\n"
                "- Пометить posted = TRUE\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🤖 Фаза 3.3: src/scheduler.py — полный планировщик",
        "desc": "**Источник:** TelegramNewsChannel.md, «3.3»\n\n"
                "**Суть:** fetch → dedup → generate → publish в цикле\n\n"
                "**Jobs:**\n"
                "- fetch: каждые 20 минут\n"
                "- dedup: через 1 минуту после fetch\n"
                "- generate: для новых не-дублей\n"
                "- publish: каждые 5 минут\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🤖 Фаза 3.4: src/approval.py — гибридная система",
        "desc": "**Источник:** TelegramNewsChannel.md, «Гибридная система одобрения»\n\n"
                "**Суть:** Полуавтомат (таймаут 45 мин) / полный автомат\n\n"
                "**Колонки:** approval_status, generated_post_text, approval_deadline\n"
                "**Логика:**\n"
                "- После генерации поста → put_in_approval_queue()\n"
                "- approval_deadline = NOW() + 45 минут\n"
                "- Если админ не ответил до дедлайна → авто-публикация\n"
                "- В дашборде: одобрить/отклонить/редактировать/пропустить\n\n"
                "**Статус:** ❌ не начато",
    },

    # ═══ Admin Bot ═══
    {
        "name": "👨‍💼 AB.1: src/admin_bot.py — Telegram бот админа",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «Admin Telegram Bot»\n\n"
                "**Суть:** Бот для управления системой\n\n"
                "**Команды:**\n"
                "- /start — приветствие + описание\n"
                "- /mode — смена режима (semi / auto)\n"
                "- /stats — статистика (всего, сегодня, в очереди)\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "👨‍💼 AB.2: Inline-кнопки approve/reject/edit",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «3. admin_bot.py»\n\n"
                "**Суть:** Кнопки в уведомлении о новой статье в очереди\n\n"
                "**Клавиатура:**\n"
                "- ✅ Одобрить → approve_{id}\n"
                "- ❌ Отклонить → reject_{id}\n"
                "- ✏️ Редактировать → edit_{id}\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "👨‍💼 AB.3: Callback-обработчики",
        "desc": "**Источник:** TelegramNewsChannel.md, «admin_bot.py» callback_query_handler\n\n"
                "**Суть:** Обработка нажатий на кнопки\n\n"
                "- approve_{id} → approve_and_post() + сообщение «✅ Опубликовано»\n"
                "- reject_{id} → mark_rejected() + «❌ Отклонено»\n"
                "- edit_{id} → запрос нового текста\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "👨‍💼 AB.4: Интеграция approval + admin_bot",
        "desc": "**Источник:** TelegramNewsChannel.md, «4. Обнови src/approval.py»\n\n"
                "**Суть:** Уведомление админа при put_in_approval_queue()\n\n"
                "**Код:**\n"
                "```python\n"
                "import asyncio\n"
                "from src.admin_bot import notify_admin_new_pending\n"
                "asyncio.run(notify_admin_new_pending(article_id, title, generated_text))\n"
                "```\n\n"
                "**Статус:** ❌ не начато",
    },

    # ═══ Медиа ═══
    {
        "name": "🖼 M.1: src/media.py — извлечение og:image",
        "desc": "**Источник:** TelegramNewsChannel.md, раздел «Картинки»\n\n"
                "**Суть:** Извлечение главного изображения статьи\n\n"
                "**Алгоритм:**\n"
                "1. trafilatura.extract_metadata(downloaded).image (быстро)\n"
                "2. BS5: meta[property='og:image'] → content\n"
                "3. BS5: meta[name='twitter:image'] → content\n"
                "4. Если всё None → None\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🖼 M.2: Сохранять image_url в fetcher.py",
        "desc": "**Источник:** TelegramNewsChannel.md, «3. Обнови src/fetcher.py»\n\n"
                "**Суть:** После trafilatura.extract() добавить get_main_image(url)\n\n"
                "**Изменение:**\n"
                "- Сохранять поле image_url в статье\n"
                "- fallback: если og:image не найден, искать в RSS enclosure\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🖼 M.3: poster.py — sendPhoto + caption",
        "desc": "**Источник:** TelegramNewsChannel.md, «3. poster.py»\n\n"
                "**Суть:** Отправлять картинку вместе с постом\n\n"
                "**Код:**\n"
                "- Если image_url есть → sendPhoto(photo=image_url, caption=post_text)\n"
                "- Если нет → sendMessage(text=post_text)\n"
                "- Логика выбора: приоритет на sendPhoto\n\n"
                "**Статус:** ❌ не начато",
    },

    # ═══ Темы и каналы ═══
    {
        "name": "📂 TC.1: Таблицы topics + article_topics",
        "desc": "**Источник:** TelegramNewsChannel.md, «Мульти-каналы и ниши»\n\n"
                "**Суть:** Миграция БД для поддержки тем\n\n"
                "**SQL:**\n"
                "- CREATE TABLE topics (id SERIAL, name UNIQUE, display_name, channel_id, keywords, priority, active, style_id)\n"
                "- CREATE TABLE article_topics (article_id, topic_id, PK)\n\n"
                "**Статус:** ❌ не начато (DDL уже в init_db.sql, нужно применить)",
    },
    {
        "name": "📂 TC.2: config/topics.yaml",
        "desc": "**Источник:** TelegramNewsChannel.md, «1. config/topics.yaml»\n\n"
                "**Суть:** Конфиг тем с привязкой к TG-каналам\n\n"
                "**Формат:**\n"
                "```yaml\n"
                "topics:\n"
                "  - name: ukraine_world\n"
                "    display_name: 'Украина + Мир'\n"
                "    channel_id: '@main_news'\n"
                "    keywords: [Украина, Зеленский, война, РФ, США, Европа]\n"
                "    priority: 1\n"
                "```\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "📂 TC.3: src/classifier.py — авто-классификация",
        "desc": "**Источник:** TelegramNewsChannel.md, «3. src/classifier.py»\n\n"
                "**Суть:** Распределение статей по темам\n\n"
                "**Алгоритм:**\n"
                "- Поиск ключевых слов в заголовке и тексте\n"
                "- Если keywords найдены → связь article_topics\n"
                "- Одна статья → несколько тем\n"
                "- Опционально: zero-shot LLM для сложных случаев\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "📂 TC.4: poster — публикация в канал по теме",
        "desc": "**Источник:** TelegramNewsChannel.md, «5. src/poster.py»\n\n"
                "**Суть:** Отправка новости в соответствующий канал\n\n"
                "**Алгоритм:**\n"
                "- Для каждой темы статьи: отправить в topic.channel_id\n"
                "- Если несколько тем → в каждый канал\n"
                "- Если темы нет → в основной канал\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "📂 TC.5: dashboard — вкладка 'Темы и каналы'",
        "desc": "**Источник:** TelegramNewsChannel.md, «6. Обновление дашборда»\n\n"
                "**Суть:** Отображение и управление темами\n\n"
                "**Изменения:**\n"
                "- Новая вкладка «Темы и каналы»\n"
                "- Таблица тем с каналами\n"
                "- Фильтр по теме в очереди\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "📂 TC.6: dashboard — форма добавления темы",
        "desc": "**Источник:** TelegramNewsChannel.md, «4. Админ-панель в дашборде»\n\n"
                "**Суть:** Добавление/редактирование темы через UI\n\n"
                "**Форма:**\n"
                "- Код темы (латиница), название, channel_id\n"
                "- Приоритет (1-10), ключевые слова (через запятую)\n"
                "- Кнопка «Добавить тему»\n\n"
                "**Статус:** ❌ не начато",
    },

    # ═══ Стили ═══
    {
        "name": "🎨 S.1: Таблица styles + style_id в topics",
        "desc": "**Источник:** TelegramNewsChannel.md, «Стили»\n\n"
                "**Суть:** Миграция БД для стилей\n\n"
                "**SQL:**\n"
                "- CREATE TABLE styles (id, name UNIQUE, display_name, prompt_template, temperature, max_tokens, editorial_rules, version)\n"
                "- ALTER TABLE topics ADD COLUMN style_id REFERENCES styles(id)\n\n"
                "**Статус:** ❌ не начато (DDL уже в init_db.sql)",
    },
    {
        "name": "🎨 S.2: src/style_manager.py — CRUD стилей",
        "desc": "**Источник:** TelegramNewsChannel.md, «2. Полный файл src/style_manager.py»\n\n"
                "**Суть:** Управление стилями генерации\n\n"
                "**Функции:**\n"
                "- get_all_styles(), get_style(id)\n"
                "- create_style(name, display_name, prompt_template, ...)\n"
                "- update_style(id, ...)\n"
                "- assign_style_to_topic(topic_name, style_id)\n"
                "- get_style_by_topic(topic_name)\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🎨 S.3: post_generator — подтягивать стиль из темы",
        "desc": "**Источник:** TelegramNewsChannel.md, «Шаг 3: Обновлённый src/post_generator.py»\n\n"
                "**Суть:** При генерации поста использовать стиль темы\n\n"
                "**Код:**\n"
                "```python\n"
                "style = get_style_by_topic(topic_name)\n"
                "if style: prompt = style['prompt_template'].replace('{title}', ...)\n"
                "```\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🎨 S.4: dashboard — редактор шаблонов стилей",
        "desc": "**Источник:** TelegramNewsChannel.md, «Шаг 4: Улучшенная админ-панель стилей»\n\n"
                "**Суть:** Редактирование промптов через UI\n\n"
                "**UI:**\n"
                "- Каждый стиль — expander с названием, версией\n"
                "- text_area для prompt_template\n"
                "- slider температуры\n"
                "- Кнопка «Сохранить» → create_style() / update_style()\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🎨 S.5: admin_bot — /styles, /setstyle, /viewstyle",
        "desc": "**Источник:** TelegramNewsChannel.md, «5. Улучшенные команды в Telegram-боте»\n\n"
                "**Суть:** Управление стилями через бота\n\n"
                "**Команды:**\n"
                "- /styles — список всех стилей с версиями\n"
                "- /setstyle <topic> <style_name> — назначить стиль теме\n"
                "- /viewstyle <name> — просмотр шаблона\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🎨 S.6: Промпты для 5 стилей",
        "desc": "**Источник:** TelegramNewsChannel.md, «Примеры промптов для разных стилей»\n\n"
                "**Суть:** Заготовки шаблонов\n\n"
                "**Стили:**\n"
                "- Нейтральный (стандарт): нейтральный, лаконичный, 5-8 предложений\n"
                "- Аналитический: причины + контекст + последствия, 6-9 предложений\n"
                "- Жёсткий: без смягчений, 5-7 предложений\n"
                "- Лёгкий: простой язык, 1-2 эмодзи, 5-8 предложений\n"
                "- Краткий: 3-5 предложений, только суть\n\n"
                "**Статус:** ❌ не начато",
    },

    # ═══ Post Validator ═══
    {
        "name": "✅ PV.1: src/post_validator.py",
        "desc": "**Источник:** TelegramNewsChannel.md, «Пост-валидатор»\n\n"
                "**Суть:** LLM проверка сгенерированного поста на галлюцинации\n\n"
                "**Код:**\n"
                "```python\n"
                "def validate_generated_post(original_text, generated_post):\n"
                "    # Промпт: «Проверь, не добавил ли автор информацию, которой нет в тексте»\n"
                "    # Ответ JSON: has_hallucination, confidence, issues\n"
                "```\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "✅ PV.2: Промпт валидатора (JSON)",
        "desc": "**Источник:** TelegramNewsChannel.md, «4. Промпт для проверки на галлюцинации»\n\n"
                "**Суть:** Строгий промпт с JSON-ответом\n\n"
                "**Формат ответа:**\n"
                "```json\n"
                "{\n"
                "  \"has_hallucination\": true/false,\n"
                "  \"confidence\": 0.0-1.0,\n"
                "  \"issues\": [\"факт X не упоминается в исходном тексте\", ...]\n"
                "}\n"
                "```\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "✅ PV.3: Интеграция в post_generator",
        "desc": "**Источник:** TelegramNewsChannel.md, «Шаг 3: Интеграция»\n\n"
                "**Суть:** Валидация по source_tier\n\n"
                "**Логика:**\n"
                "- source_tier >= 3 → валидация\n"
                "- source_tier >= 4 → принудительная validate + force_moderation\n"
                "- force_validation = True → всегда валидировать\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "✅ PV.4: Интеграция в approval",
        "desc": "**Источник:** TelegramNewsChannel.md, «Шаг 3: Интеграция в src/approval.py»\n\n"
                "**Суть:** При галлюцинации → принудительно на модерацию\n\n"
                "**Логика:**\n"
                "- Если validation.has_hallucination AND validation.confidence > 0.65\n"
                "- → put_in_approval_queue(article_id) с validation_issues\n"
                "- В дашборде: предупреждение ⚠️ с issues\n\n"
                "**Статус:** ❌ не начато",
    },

    # ═══ Event Clustering ═══
    {
        "name": "🔗 EC.1: src/event_clusterer.py",
        "desc": "**Источник:** TelegramNewsChannel.md, «Event Clustering»\n\n"
                "**Суть:** Группировка связанных статей\n\n"
                "**Функции:**\n"
                "- find_or_create_cluster(article_id): поиск похожих по эмбеддингу, создание/присоединение к кластеру\n"
                "- run_periodic_clustering(hours=6): фоновая кластеризация\n"
                "- is_canonical: лучшая статья в кластере\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🔗 EC.2: Интеграция в fetcher.py",
        "desc": "**Источник:** TelegramNewsChannel.md, «3. Интеграция в пайплайн»\n\n"
                "**Суть:** После дедупы → найти/создать кластер\n\n"
                "**Код:**\n"
                "```python\n"
                "if not is_duplicate:\n"
                "    cluster_id = find_or_create_cluster(new_article_id)\n"
                "```\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🔗 EC.3: Публиковать только канонические",
        "desc": "**Источник:** TelegramNewsChannel.md, «4. Обновление логики публикации»\n\n"
                "**Суть:** Из одного кластера публикуется только лучшая статья\n\n"
                "**Код:**\n"
                "```python\n"
                "if article['event_cluster_id'] and not article['is_canonical']:\n"
                "    return False  # не публикуем\n"
                "return True\n"
                "```\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🔗 EC.4: Секция кластеров в dashboard",
        "desc": "**Источник:** TelegramNewsChannel.md, «5. Добавляем секцию кластеров в дашборд»\n\n"
                "**Суть:** Отображение сгруппированных новостей\n\n"
                "**UI:**\n"
                "- Новая вкладка «Кластеры»\n"
                "- Каждый кластер: заголовки статей, какая каноническая\n"
                "- Возможность сменить каноническую вручную\n\n"
                "**Статус:** ❌ не начато",
    },

    # ═══ Publisher Queue ═══
    {
        "name": "📊 PQ.1: src/publisher_queue.py",
        "desc": "**Источник:** TelegramNewsChannel.md, «Умная очередь публикации»\n\n"
                "**Суть:** Управление очередью с приоритетами\n\n"
                "**Функции:**\n"
                "- get_next_publish_time(): расчёт времени на основе приоритета\n"
                "- process_queue(): публикация по приоритетам, не чаще 1 раза в N минут\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "📊 PQ.2: Алгоритм приоритета",
        "desc": "**Источник:** TelegramNewsChannel.md, «2. Логика назначения приоритета»\n\n"
                "**Суть:** Приоритет = важность темы × источник × тайминг\n\n"
                "**Формула:**\n"
                "- topic.priority (1-10)\n"
                "- source.credibility_tier (1-5, инвертированный)\n"
                "- urgency: чем свежее, тем выше\n"
                "- Итог: publish_priority (1-5)\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "📊 PQ.3: approve_and_schedule()",
        "desc": "**Источник:** TelegramNewsChannel.md, «3. Обнови src/approval.py»\n\n"
                "**Суть:** Одобрение + постановка в очередь\n\n"
                "**Код:**\n"
                "```python\n"
                "def approve_and_schedule(article_id, priority=None):\n"
                "    if not priority: priority = calculate_priority(article)\n"
                "    scheduled_time = get_next_publish_time()\n"
                "    UPDATE articles SET approval_status='scheduled', ...\n"
                "```\n\n"
                "**Статус:** ❌ не начато",
    },

    # ═══ Мониторинг ═══
    {
        "name": "🩺 MO.1: src/alerts.py — алерты в TG",
        "desc": "**Источник:** TelegramNewsChannel.md, «Мониторинг»\n\n"
                "**Суть:** Отправка уведомлений об ошибках\n\n"
                "**Код:**\n"
                "```python\n"
                "def send_alert(text, level='info'):\n"
                "    emoji_map = {'info': 'ℹ️', 'warning': '⚠️', 'critical': '🚨'}\n"
                "    bot.send_message(chat_id=ADMIN_CHAT_ID, text=f'{emoji} {text}')\n"
                "```\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🩺 MO.2: check_system_health() — каждые 30 мин",
        "desc": "**Источник:** TelegramNewsChannel.md, «1. src/alerts.py»\n\n"
                "**Суть:** Периодическая проверка здоровья системы\n\n"
                "**Проверки:**\n"
                "- БД отвечает\n"
                "- Последняя статья не старше 1 часа\n"
                "- Количество дубликатов > 15 → alert\n"
                "- Количество ошибок парсинга\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🩺 MO.3: 'Состояние системы' в dashboard",
        "desc": "**Источник:** TelegramNewsChannel.md, «4. Секция в дашборде»\n\n"
                "**Суть:** Визуальный статус системы\n\n"
                "**Метрики:**\n"
                "- Последняя статья\n"
                "- Всего статей / опубликовано\n"
                "- Статус соединения с БД\n"
                "- Время последнего парсинга\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🩺 MO.4: Алерты в ключевые места",
        "desc": "**Источник:** TelegramNewsChannel.md, «2. Интеграция алертов»\n\n"
                "**Суть:** Предупреждения при сбоях\n\n"
                "**Места:**\n"
                "- fetcher.py: ошибка загрузки RSS/статьи\n"
                "- post_generator.py: ошибка генерации\n"
                "- poster.py: ошибка публикации\n"
                "- scheduler.py: job exception\n\n"
                "**Статус:** ❌ не начато",
    },

    # ═══ Аналитика ═══
    {
        "name": "📈 AN.1: src/analytics.py",
        "desc": "**Источник:** TelegramNewsChannel.md, «Аналитика» → «2. src/analytics.py»\n\n"
                "**Суть:** Метрики системы\n\n"
                "**Функции:**\n"
                "- get_basic_stats(days): total, published, duplicates, pending\n"
                "- get_posts_by_topic(days): распределение по темам\n"
                "- get_top_sources(days): топ-10 источников\n"
                "- get_daily_activity(days): активность по дням\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "📈 AN.2: Вкладка аналитики в dashboard",
        "desc": "**Источник:** TelegramNewsChannel.md, «3. Новая мощная вкладка аналитики»\n\n"
                "**Суть:** Графики и метрики\n\n"
                "**UI:**\n"
                "- 4 карточки метрик (обработано/опубликовано/дубли/очередь)\n"
                "- Slider периода (3-30 дней)\n"
                "- line_chart активности по дням\n"
                "- bar_chart по темам\n"
                "- DataFrame топ источников\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "📈 AN.3: Статистика модерации",
        "desc": "**Источник:** TelegramNewsChannel.md, «4. Дополнительно: быстрая статистика модерации»\n\n"
                "**Суть:** Эффективность модерации\n\n"
                "**Метрики:**\n"
                "- Среднее время одобрения/отклонения\n"
                "- Процент одобренных\n"
                "- Динамика по дням\n"
                "- Кто модератор (TG-бот vs dashboard)\n\n"
                "**Статус:** ❌ не начато",
    },

    # ═══ Source Credibility ═══
    {
        "name": "🏅 SC.1: Миграция БД для credibility_tier",
        "desc": "**Источник:** TelegramNewsChannel.md, «Этап 1: Source Credibility System»\n\n"
                "**Суть:** Добавление колонок в sources + articles\n\n"
                "**SQL:**\n"
                "- ALTER TABLE sources ADD COLUMN credibility_tier INT DEFAULT 3\n"
                "- ALTER TABLE sources ADD COLUMN trust_score FLOAT DEFAULT 0.7\n"
                "- ALTER TABLE sources ADD COLUMN category TEXT\n"
                "- ALTER TABLE sources ADD COLUMN notes TEXT\n"
                "- ALTER TABLE articles ADD COLUMN source_tier INT\n\n"
                "**Статус:** ❌ не начато (DDL уже в init_db.sql)",
    },
    {
        "name": "🏅 SC.2: Сохранять source_tier в fetcher.py",
        "desc": "**Источник:** TelegramNewsChannel.md, «Шаг 2»\n\n"
                "**Суть:** При сохранении статьи сохранять credibility_tier источника\n\n"
                "**Код:**\n"
                "```python\n"
                "INSERT INTO articles (..., source_tier) VALUES (..., (SELECT credibility_tier FROM sources WHERE id = %s))\n"
                "```\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🏅 SC.3: Учёт tier в post_generator.py",
        "desc": "**Источник:** TelegramNewsChannel.md, «Шаг 3: Обновлённый src/post_generator.py»\n\n"
                "**Суть:** Разный уровень генерации в зависимости от надёжности источника\n\n"
                "**Логика:**\n"
                "- tier 1-2: обычная генерация\n"
                "- tier 3: grounding «опирайся строго на факты»\n"
                "- tier 4: grounding + validate\n"
                "- tier 5: grounding + validate + force_moderation\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🏅 SC.4: Логика модерации на основе tier",
        "desc": "**Источник:** TelegramNewsChannel.md, «Шаг 4: Логика модерации на основе tier»\n\n"
                "**Суть:** Принудительная модерация для низкокачественных\n\n"
                "**Код:**\n"
                "```python\n"
                "def should_force_moderation(article): return article['source_tier'] >= 4\n"
                "```\n"
                "Если True → put_in_approval_queue() вместо авто-публикации\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🏅 SC.5: Вкладка 'Источники' в dashboard",
        "desc": "**Источник:** TelegramNewsChannel.md, «Шаг 5: Дашборд — Вкладка «Источники»»\n\n"
                "**Суть:** Управление источниками через UI\n\n"
                "**UI:**\n"
                "- data_editor для id, name, credibility_tier, trust_score, category, notes, active\n"
                "- color-coding по tier\n"
                "- Фильтр по категории\n\n"
                "**Статус:** ❌ не начато",
    },

    # ═══ Обслуживание ═══
    {
        "name": "🔧 MA.1: Найти актуальные RSS-URLs",
        "desc": "**Источник:** TelegramNewsChannel.md, «Примеры источников для старта»\n\n"
                "**Суть:** Оживить мёртвые RSS-ленты\n\n"
                "**Источники для поиска:**\n"
                "- Reuters (feeds.reuters.com — закрыт, найти новый)\n"
                "- DW (rss.dw.com — 404, найти новый)\n"
                "- Европейская правда (rss — 0 записей)\n"
                "- Радио Свобода (api — 0 записей)\n"
                "- Интерфакс-Украина (rss.xml — 0)\n"
                "- ЛIГА (rss-page — 0)\n"
                "- Слово i Дiло (rss — 0)\n"
                "- УП RU (правда.рус — 0)\n\n"
                "**Статус:** ❌ не начато",
    },
    {
        "name": "🔧 MA.2: Cronjob / systemd для авто-запуска",
        "desc": "**Источник:** TelegramNewsChannel.md\n\n"
                "**Суть:** Система сама собирает новости 24/7\n\n"
                "**Варианты:**\n"
                "- systemd-сервис для Docker Compose\n"
                "- Или cron: `*/20 * * * * cd /home/dev/NewsParser && docker compose run --rm app python src/main.py`\n"
                "- health check на uptime\n\n"
                "**Статус:** ❌ не начато",
    },
]

# ─── DO IT ─────────────────────────────────────────────────────────

print(f"Создание {len(CARDS)} карточек в Trello (Board: Telegram → List: News TODO)...")
ok = 0
fail = 0
for i, card in enumerate(CARDS, 1):
    print(f"  [{i}/{len(CARDS)}] {card['name'][:60]}...", end=" ", flush=True)
    data = {"name": card["name"], "desc": card["desc"], "idList": LIST_ID, "pos": "bottom"}
    result = trello_post("cards", data)
    if result and result.get("id"):
        print("✅")
        ok += 1
    else:
        print("❌")
        fail += 1

print(f"\nГотово: {ok} создано, {fail} ошибок")
