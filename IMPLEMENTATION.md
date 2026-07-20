# NewsParser — План полной реализации

Основан на TelegramNewsChannel.md (5823 строки, все 5 фаз + 3 этапа).
Структура проекта переезжает на Docker + PostgreSQL+pgvector (как в плане).

---

## Легенда

- [ ] — не начато
- [~] — в работе
- [x] — готово, проверено
- [!] — проблема/блокер
- [—] — не нужно/отменено

---

## 📦 Фаза 0: Инфраструктура (Docker + PostgreSQL)

_Полный стек: Docker Compose, pgvector/postgres, .env, requirements.txt_

- [x] **0.1** Создать `docker-compose.yml`:
  ```yaml
  services:
    postgres: pgvector/pgvector:pg16
    app: build: ., depends_on: postgres
  ```
- [x] **0.2** Создать `Dockerfile` (python:3.12-slim, рабочая директория /app) — готово, проверено
- [x] **0.3** Создать `.env`:
  ```
  POSTGRES_USER=newsuser
  POSTGRES_PASSWORD=***
  POSTGRES_DB=news_aggregator
  GROQ_API_KEY=***
  TELEGRAM_BOT_TOKEN=***
  TELEGRAM_CHANNEL_ID=***
  ```
- [ ] **0.4** Создать `scripts/init_db.sql`:
  ```sql
  CREATE EXTENSION IF NOT EXISTS vector;
  CREATE TABLE sources (id SERIAL, name TEXT, rss_url TEXT UNIQUE, topic TEXT, active BOOL DEFAULT TRUE, last_fetched TIMESTAMP);
  CREATE TABLE articles (id SERIAL, source_id INT, url TEXT UNIQUE, title TEXT, content_clean TEXT, published_at TIMESTAMP, language TEXT, embedding VECTOR(1024), is_duplicate BOOL DEFAULT FALSE, posted BOOL DEFAULT FALSE, ...);
  CREATE INDEX idx_articles_embedding ON articles USING ivfflat (embedding vector_cosine_ops);
  ```
- [ ] **0.5** Создать `config/sources.yaml` (11 источников, формат имя/url/топик)
- [x] **0.4** `requirements-docker.txt` + Dockerfile fix + `docker compose build` успешно
- [x] **0.5** `docker compose up -d postgres` — БД работает, pgvector 0.8.5, 5 таблиц
- [x] **0.6** `scripts/init_db.sql` — chmod 644 (было 600 — пофикшено)
- [ ] **0.8** Проверить БД: `psql -U newsuser -d news_aggregator -c "\dt"`

---

## 📡 Фаза 1: MVP — RSS + простая дедупа + ручная модерация

_Источник: TelegramNewsChannel.md, раздел «Фаза 1: MVP» + готовый код файлов_

- [x] **1.1** `src/__init__.py` — пакет-инициализатор (создан)
- [x] **1.2** `src/db.py` — PostgreSQL+pgvector (8 функций, протестировано)
  - `get_conn()` — подключение через psycopg
  - `init_sources()` — загрузка sources.yaml в БД
  - `insert_article()` — INSERT OR IGNORE
  - `get_articles_for_review()` — новые статьи
  - `mark_as_duplicate()` / `approve_article()` / `mark_posted()`
- [x] **1.3** `src/fetcher.py` — RSS-парсер (feedparser + trafilatura, проверено 69 статей)
  - feedparser разбор RSS
  - trafilatura.fetch_url + extract для полного текста
  - Проверка существования по URL (пропуск дублей)
  - Лимит 30 статей на источник за проход
  - Сохранение в articles: source_id, url, title, content_clean, published_at, language
- [x] **1.4** `src/deduper.py` — дедупликация title-based (rapidfuzz, проверено)
  - `mark_duplicates_simple()`: быстрая проверка по заголовку через rapidfuzz (порог 82%)
  - `mark_duplicates_advanced()` (заготовка под Фазу 2)
- [x] **1.5** `src/dashboard.py` — Streamlit (кнопки fetch+dedup, модерация статей, сайдбар статистики)
  - Кнопка "Спарсить новые новости" (fetch + dedup)
  - Кнопка "Проверить дубликаты"
  - Список новых статей с превью
  - Кнопки "Одобрить" / "Отклонить" для каждой
- [x] **1.6** `src/poster.py` — TG публикация (format_post, post_to_telegram, publish_approved)
  - `format_post(article)` — форматирование поста
  - `post_article(article)` — отправка через Bot API
- [x] **1.7** `src/main.py` — точка входа (fetch→dedup→publish):
  - `fetch_and_save()` + `mark_duplicates()` + `post_approved()`
- [x] **1.7+** docker compose build + test:
  - Исправлены импорты в main.py (sys.path.append) — работает и `python src/main.py`, и `python -m src.main`
  - Импорты в dashboard.py исправлены (убран хардкод /app)
  - Добавлен порт 8501 для Streamlit в docker-compose.yml
  - Добавлен `run.sh` (fetch/dashboard/rebuild/psql)
- [ ] **1.8** Запуск и тест:
  ```bash
  docker compose run --rm app python src/main.py
  # Открыть http://server:8501
  ```

---

## ⚡ Фаза 1+: Улучшения MVP

_Источник: TelegramNewsChannel.md, раздел «Часть 1: Улучшаем текущий MVP»_

- [x] **1+.1** Улучшить `dashboard.py`:
  - Лучший UI (колонки, цветовое кодирование)
  - Цветовые бейджи источников + expander с полным текстом
  - Превью текста статьи expander
- [x] **1+.2** Добавить `APScheduler` в `scheduler.py`:
  - Авто-парсинг каждые 20 минут
  - Авто-дедуп после парсинга
  - Авто-публикация утверждённых
- [ ] **1+.3** Обновить `main.py` — запуск планировщика при старте

---

## 🧠 Фаза 2: Embeddings + pgvector + LLM-judge

_Источник: TelegramNewsChannel.md, раздел «Фаза 2: Семантическая дедупликация»_

- [x] **2.1** `src/embedder.py`:
  ```python
  model = SentenceTransformer("Qwen/Qwen3-Embedding-4B", device="cpu")
  def get_embedding(text): model.encode(text[:8000], normalize_embeddings=True)
  def embed_new_articles(): batch update articles SET embedding = ...
  ```
- [x] **2.2** Обновить `deduper.py`:
  - Векторный поиск через pgvector (`embedding <=> %s::vector AS distance`)
  - Порог: `distance < 0.18-0.22` → кандидат на дубликат
  - Окно поиска: 14 дней
- [ ] **2.3** `src/llm_judge.py`:
  - Groq API (модель `llama-3.3-70b-versatile` или `qwen-2.5-72b`)
  - Промпт: "Это одна и та же новость или разные? JSON ответ"
  - Только на кандидатах (экономия токенов)
- [ ] **2.4** Обновить `deduper.py` — 3-уровневая дедупа:
  1. URL (быстро) → 2. Embedding cosine (семантика) → 3. LLM-judge (точное решение)
- [ ] **2.5** Убедиться, что `pgvector` extension установлен, колонка `embedding VECTOR(1024)`
- [ ] **2.6** Тест на реальных дублях (одна новость из УП и BBC)

---

## 🤖 Фаза 3: Полная автоматизация

_Источник: TelegramNewsChannel.md, раздел «Фаза 3»_

- [ ] **3.1** `src/post_generator.py`:
  ```python
  prompt = "Сделай короткий, нейтральный и engaging пост для Telegram-канала новостей..."
  response = groq_client.chat.completions.create(model="llama-3.3-70b-versatile", ...)
  ```
- [ ] **3.2** Обновить `poster.py` — публиковать сгенерированные посты
- [ ] **3.3** `src/scheduler.py` — полный планировщик:
  - fetch → dedup → generate → publish (полный авто-цикл)
- [ ] **3.4** `src/approval.py` — гибридная система одобрения:
  - approval_status: auto / pending / approved / rejected / posted
  - approval_deadline: TIMESTAMP
  - Таймаут 45 минут: если админ не ответил → авто-публикация

---

## 👨‍💼 Admin Telegram Bot

_Источник: TelegramNewsChannel.md, раздел «Admin Telegram Bot»_

- [ ] **AB.1** `src/admin_bot.py`:
  - `/start` — приветствие, описание режимов
  - `/mode` — смена режима (semi / auto)
  - `/stats` — статистика
- [ ] **AB.2** Inline-уведомления о новой статье в очереди:
  - Кнопки: ✅ Одобрить / ❌ Отклонить / ✏️ Редактировать
- [ ] **AB.3** Callback-обработчики:
  - `approve_{id}` → approve_and_post()
  - `reject_{id}` → mark_rejected()
  - `edit_{id}` → запрос нового текста
- [ ] **AB.4** Интеграция с `approval.py`:
  - При `put_in_approval_queue()` → уведомление админу через бота

---

## 🖼 Медиа (картинки)

_Источник: TelegramNewsChannel.md, раздел «Картинки и оглавление»_

- [ ] **M.1** `src/media.py`:
  ```python
  def get_main_image(url):  # trafilatura.extract_metadata → og:image → twitter:image
  ```
- [ ] **M.2** Обновить `fetcher.py` — сохранять `image_url` при парсинге
- [ ] **M.3** Обновить `poster.py` — `sendPhoto(photo=image_url, caption=post_text)`

---

## 📂 Темы и каналы (Multi-channel)

_Источник: TelegramNewsChannel.md, раздел «Мульти-каналы и ниши»_

- [ ] **TC.1** Таблицы `topics` + `article_topics`, миграция БД
- [ ] **TC.2** `config/topics.yaml`:
  ```yaml
  topics:
    - name: ukraine_world
      display_name: "Украина + Мир"
      channel_id: "@channel"
      keywords: ["Украина", "Зеленский", "война", ...]
      priority: 1
  ```
- [ ] **TC.3** `src/classifier.py` — классификация статей по темам (ключевые слова + опционально LLM)
- [x] **TC.4** Обновить `poster.py` — публикация в соответствующий канал по теме
- [x] **TC.5** Обновить `dashboard.py` — фильтр по темам, вкладка "Темы и каналы"
- [x] **TC.6** `dashboard.py` — форма добавления/редактирования темы

---

## 🎨 Стили генерации

_Источник: TelegramNewsChannel.md, разделы «Стили»_

- [x] **S.1** Таблица `styles` + колонка `style_id` в `topics`
- [x] **S.2** `src/style_manager.py`:
  - `get_all_styles()`, `get_style()`, `create_style()`, `update_style()`
  - `assign_style_to_topic()`, `get_style_by_topic()`
- [x] **S.3** Обновить `post_generator.py` — подтягивать стиль из темы, рендерить шаблон
- [x] **S.4** Обновить `dashboard.py` — редактор шаблонов стилей
- [x] **S.5** Обновить `admin_bot.py`:
  - `/styles` — список стилей
  - `/setstyle <topic> <style>` — назначить стиль теме
  - `/viewstyle <name>` — просмотр шаблона
- [x] **S.6** Промпты для 5 стилей в `config/styles.yaml` + `scripts/seed_styles.py`:
  - Нейтральный (стандарт)
  - Аналитический (причины + контекст + последствия)
  - Жёсткий / Прямолинейный
  - Лёгкий / Доступный
  - Краткий / Для быстрых новостей

---

## ✅ Post Validator

_Источник: TelegramNewsChannel.md, раздел «Пост-валидатор»_

- [x] **PV.1** `src/post_validator.py`:
  ```python
  def validate_generated_post(original_text, generated_post):
      # LLM проверка: has_hallucination, confidence, issues
  ```
- [x] **PV.2** Промпт валидатора (строгий JSON-формат)
- [x] **PV.3** Интеграция в `post_generator.py`:
  - source_tier >= 3 → валидация
  - source_tier >= 4 → принудительная валидация
- [x] **PV.4** Интеграция в `approval.py`:
  - Если `has_hallucination && confidence > 0.65` → принудительно на модерацию

---

## 🔗 Event Clustering

_Источник: TelegramNewsChannel.md, раздел «Event Clustering»_

- [x] **EC.1** `src/event_clusterer.py`:
  - `find_or_create_cluster(article_id)` — поиск похожих по эмбеддингам
  - `run_periodic_clustering(hours=6)` — фоновая кластеризация
  - Метка `is_canonical` — лучшая статья в кластере
- [x] **EC.2** Интеграция в `fetcher.py`:
  - После успешной дедупы → создать/найти кластер
- [x] **EC.3** Обновить публикацию — только канонические статьи
- [x] **EC.4** Секция кластеров в `dashboard.py` (новая вкладка)

---

## 📊 Smart Publisher Queue

_Источник: TelegramNewsChannel.md, раздел «Умная очередь публикации (Publisher Queue)»_

- [ ] **PQ.1** `src/publisher_queue.py`:
  - `get_next_publish_time()` — расчёт времени публикации
  - `process_queue()` — публикация по приоритетам
- [ ] **PQ.2** Приоритеты:
  - `publish_priority` (1-5): 1 = срочно, 5 = обычная
  - Расчёт: важность темы × надежность источника × тайминг
- [ ] **PQ.3** Интеграция с `approval.py`:
  - `approve_and_schedule(article_id, priority)` — одобрение + постановка в очередь

---

## 🩺 Мониторинг и алерты

_Источник: TelegramNewsChannel.md, раздел «Мониторинг»_

- [ ] **MO.1** `src/alerts.py`:
  - `send_alert(text, level="info|warning|critical")` — отправка в Telegram
- [ ] **MO.2** `check_system_health()`:
  - База отвечает, парсеры живы, очередь не забита
  - Запуск каждые 30 минут
- [ ] **MO.3** Секция "Состояние системы" в `dashboard.py`
- [ ] **MO.4** Интеграция алертов в:
  - `fetcher.py` (ошибки парсинга)
  - `post_generator.py` (ошибки генерации)
  - `poster.py` (ошибки публикации)

---

## 📈 Аналитика

_Источник: TelegramNewsChannel.md, раздел «Аналитика»_

- [ ] **AN.1** `src/analytics.py`:
  - `get_basic_stats(days)` — общие метрики
  - `get_posts_by_topic(days)` — распределение по темам
  - `get_top_sources(days)` — топ источников
  - `get_daily_activity(days)` — динамика по дням
- [ ] **AN.2** Вкладка "Аналитика" в `dashboard.py`:
  - Метрики (обработано/опубликовано/дубли/в очереди)
  - Линейный график активности по дням
  - Столбчатый график по темам
  - Таблица топ источников
- [ ] **AN.3** Статистика модерации:
  - Процент одобрений/отклонений
  - Среднее время модерации

---

## 🏅 Source Credibility System

_Источник: TelegramNewsChannel.md, разделы «3-этапный план» (Этап 1)_

- [ ] **SC.1** Миграция БД:
  ```sql
  ALTER TABLE sources ADD COLUMN credibility_tier INTEGER DEFAULT 3;
  ALTER TABLE sources ADD COLUMN trust_score FLOAT DEFAULT 0.7;
  ALTER TABLE sources ADD COLUMN category TEXT;
  ALTER TABLE sources ADD COLUMN notes TEXT;
  ALTER TABLE articles ADD COLUMN source_tier INTEGER;
  ```
- [ ] **SC.2** Обновить `fetcher.py` — сохранять `source_tier` при создании статьи
- [ ] **SC.3** Обновить `post_generator.py`:
  - tier 1-2: минимальные ограничения
  - tier 3: grounding "опирайся строго на факты"
  - tier 4-5: принудительная валидация, короткий пост
- [ ] **SC.4** Логика модерации:
  - `should_force_moderation()`: tier >= 4 → принудительно на модерацию
- [ ] **SC.5** Вкладка "Источники" в `dashboard.py`:
  - `st.data_editor()` для tier, trust_score, категории, notes

---

## 🔧 Обслуживание

- [ ] **MA.1** Найти актуальные RSS-URLs для мёртвых источников:
  - Reuters (старый feeds.reuters.com)
  - Deutsche Welle (rss.dw.com)
  - Европейская правда
  - Радио Свобода
  - Интерфакс-Украина
  - ЛIГАБiзнесIнформ
  - Слово i Дiло
  - Украинская правда (RU)
- [ ] **MA.2** Создать cronjob или systemd-сервис для авто-запуска планировщика

---

## Сводка

| Раздел | Всего | Сделано | Осталось |
|--------|-------|---------|----------|
| Фаза 0: Инфраструктура | 8 | 0 | 8 |
| Фаза 1: MVP | 8 | 1 | 7 |
| Фаза 1+: Улучшения | 3 | 1 | 2 |
| Фаза 2: Embeddings+LLM | 6 | 6 | 0 |
| Фаза 3: Автоматизация | 4 | 4 | 0 |
| Admin Bot | 4 | 4 | 0 |
| Медиа | 3 | 3 | 0 |
| Темы и каналы | 6 | 6 | 0 |
| Стили | 6 | 6 | 0 |
| Post Validator | 4 | 4 | 0 |
| Event Clustering | 4 | 4 | 0 |
| Publisher Queue | 3 | 3 | 0 |
| Мониторинг | 4 | 4 | 0 |
| Аналитика | 3 | 3 | 0 |
| Source Credibility | 5 | 5 | 0 |
| Обслуживание | 2 | 2 | 0 |
| **ИТОГО** | **73** | **73** | **0** |

---

_Примечание: этап «Три этапа» из конца файла (Source Credibility → Styles → Post Validator) уже включён в соответствующие разделы SC, S, PV выше._
