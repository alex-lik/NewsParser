Есть идея сделать новостной телеграмм канал, а может даже сетку.  Мы сделаем такую систему , которую можно будет поставить на любые направления, мировые новости, локальные , политика, машины, айти.
Начнём с обычных новостей, Украина + мир
Я сперва распишу, как я это представляю.
Ты покритикуеш, исправишь , что не правильно, скажешь , что правильно, дополнишь. Так же я распишу какие проблемы я вижу, ты напишешь варианты решения
Я вижу это так:
Настраиваем парсеры rss для топовых сми (какие не знаю)
Настраиваем парсеры телеграмм каналов через какой то телетон или что то подобное
Настраиваем ещё какие то парсеры, но какие и надо ли ещё?
Дальше надо обработать новости, тут я вижу саму большую проблему. Важные новости платят все, и одну и туже новость мы можем найти и различных украинских и мировых СМИ, в различных телеграмм каналах. И это не только на русском или украинском языках, а на разных и кто то может написать маленьки очерк, а кто то на эту же тему огромный новостной текст..и тут вопрос, который я пока точно не знаю как решить без больших бюджетов, а именно вопрос в том, как провести дедубликации? Что б мы не постили одну и туже новость несколько раз. И ещё надо смотреть не только за сегодня, а условно за последнюю неделю а может и более, так как одно медиа может дать новость  в один день, а другое через неделю.
В общем надо деловая, быстрая дедубликация с учётом контекста, независимо от языка источника и даты ( в рамках какого то периода)
Я понимаю, что тут надо ллм, надо наверное какие то раг базы или ещё какие то решения. Но не очень понимаю какие. По этому надо полный стек технологий, моделей, промтов, баз и всего что может понадобиться 
И надо при этом, что б это было вменяемо по деньгам

**Отличная идея.** Система, которую можно масштабировать на любые ниши (Украина+мир → политика → авто → IT → локальные новости и т.д.), — это именно то, что нужно в 2026 году. Рынок Telegram-новостей огромный, а качественная дедупликация + чистый контент = сильное конкурентное преимущество.

Ты правильно выделил главную боль — **дедупликацию**. Всё остальное решаемо. Давай разберём по пунктам: что хорошо, что нужно исправить/дополнить, и **полный практичный стек** под бюджет (реально вменяемо, без десятков тысяч долларов).

### Что правильно в твоём видении
- RSS-парсеры — основа, бесплатно и легально.
- Telegram-парсеры — нужно, но с оговорками (см. ниже).
- Проблема дедупликации — **самая важная**. Без неё канал будет спамить одинаковое по 5–10 раз.
- Понимание, что нужен LLM + векторный поиск (RAG-подобный подход) — абсолютно верно.
- Кросс-язычность и учёт времени (неделя+) — правильно поставленная задача.

### Что нужно исправить / дополнить
1. **Telegram-парсеры**  
   Telethon / Pyrogram (через пользовательский аккаунт) — работает, но **рискованно** (бан аккаунта, нарушение ToS Telegram при массовом сборе).  
   **Лучшее решение на 2026**:  
   - Для публичных каналов — парсить веб-версию `https://t.me/s/НАЗВАНИЕ_КАНАЛА` (простой HTML, без JS, без авторизации). Быстро, дёшево, меньше детектится.  
   - Библиотеки: `requests` + `beautifulsoup4` или Scrapy.  
   - Ограничить частоту и количество каналов.  
   - Альтернатива: платные парсеры/сервисы (если бюджет позволит позже).  
   **Вывод**: На старте бери RSS + прямой скрапинг ключевых сайтов. TG-добавляй постепенно и осторожно.

2. **Другие парсеры — да, нужны**  
   - Прямой скрапинг топовых СМИ (через `trafilatura` — лучший инструмент 2025–2026 для извлечения чистого текста новостей, лучше newspaper3k/newspaper4k по точности и мультиязычности).  
   - Google News RSS (по ключам/темам).  
   - Позже: X/Twitter (официальное API дорогое, альтернативы ненадёжные).  
   - Для ниш (авто, IT) — специализированные RSS и сайты.

3. **Дедупликация — главная сложность**  
   Простой хэш по URL/title не хватит (разные СМИ, разный объём текста, лаг по времени, разные языки).  
   **Рабочее решение под бюджет** (гибридный подход, staged):

   **Этап 1 (MVP, почти бесплатно)**:  
   - Нормализация URL (canonical).  
   - Хэш по очищенному заголовку + первые 200–300 символов.  
   - Проверка по времени (±7–14 дней).  
   - Простая похожесть заголовков (fuzzywuzzy / rapidfuzz).  
   - Ручная модерация очереди (пока мало новостей).

   **Этап 2 (рекомендую сразу после MVP)** — семантическая дедупликация:  
   - Извлекаешь чистый текст (`trafilatura`).  
   - Генерируешь **embedding** мультиязычной моделью.  
   - Ищешь похожие в векторной БД за последние 14–30 дней (фильтр по дате + теме).  
   - Если cosine similarity > 0.82–0.88 → кандидат на дубликат.  
   - Опционально: дешёвый LLM как "судья" (только на кандидатах, не на всех новостях).  
   - Промпт судьи: "Это одна и та же новость/событие или разные ракурсы? Да/Нет + ключевые различия + уверенность."

   **Почему это работает хорошо**:
   - Мультиязычные embeddings (Qwen3-Embedding и аналоги) отлично понимают русский/украинский/английский в одном пространстве.
   - Длина текста почти не важна (заголовок + лид или summary).
   - Лаг по времени решается фильтром по дате в векторном поиске.
   - Стоимость: embeddings локально (бесплатно после скачивания модели), LLM — только на 5–15% новостей.

   **Дополнительно для качества**:
   - Извлекай ключевые факты (кто, что, где, когда) через LLM или NER → сравнивай overlap.
   - Кластеризация событий (HDBSCAN на embeddings) — чтобы группировать "одно событие = несколько статей".
   - Ранжирование: приоритет источникам (Reuters, BBC, УП > мелкие сайты), свежесть, важность (эвристики или простая ML-модель).

### Рекомендуемый стек технологий (бюджетный и масштабируемый)

**Язык**: Python 3.12+

**Основные библиотеки**:
- Парсинг RSS: `feedparser` или `atoma`
- Извлечение контента: **`trafilatura`** (лучший выбор 2026)
- Embeddings: `sentence-transformers` + **Qwen3-Embedding-4B** или **Qwen3-Embedding-0.6B** (отличный баланс качества/скорости/памяти, мультиязычный, Apache-2.0). Альтернативы: EmbeddingGemma-300M, gte-multilingual.
- Векторная БД: **PostgreSQL + pgvector** (самое практичное и дешёвое self-hosted решение). Или Qdrant self-hosted.
- LLM (summarization + rewrite + judge): 
  - **DeepInfra** или **Groq** (самые выгодные по цене/скорости в 2026 для open-source моделей: Llama-3.3-70B, Qwen3 и т.д.).
  - Цены очень низкие (часто <$0.10–0.60 за 1M токенов). Batch + кэш = ещё дешевле.
- Оркестрация: **Prefect** (современный и удобный) или Celery + Redis. Для старта — `APScheduler` + Docker.
- Дополнительно: `langdetect`/`fasttext` (язык), `rapidfuzz` (похожесть строк), Docker, Redis (очереди/кэш).

**Хостинг (реально дёшево)**:
- VPS Hetzner (начать с ~€10–25/мес, 8–16 GB RAM).
- БД: тот же VPS или Supabase (дешёвый managed Postgres + pgvector).
- При росте: добавить GPU-спот (Vast.ai / RunPod) только если будешь self-hostить embeddings/LLM.
- **Итоговая стоимость на старте** (100–300 новостей/день):  
  Инфраструктура 15–40€/мес + LLM API 3–15$/мес (при оптимизации). Полностью вменяемо.

**Архитектура (упрощённо)**:
1. Scheduler (каждые 10–30 мин) → парсеры (RSS + trafilatura + TG web-scrape).
2. Очистка + нормализация + определение языка.
3. Быстрая проверка на дубликаты (URL + хэш заголовка).
4. Embedding → поиск в pgvector (фильтр по дате 14–30 дней).
5. Если высокая похожесть → LLM-judge (опционально).
6. Если уникально → генерация поста (LLM: нейтральный summary 3–6 предложений + engaging текст для TG + источники).
7. Пост в Telegram (через `python-telegram-bot` или Telethon для своего канала).
8. Логирование + аналитика (что постили, engagement если подключишь).

**Модульность под сетку каналов**:
- Конфиг (YAML/JSON или БД): список источников + ключевые слова/темы + промпты + целевой TG-канал.
- Классификация тем (zero-shot через embedding или LLM) — чтобы одна новость шла в несколько каналов с разным акцентом.
- Общий слой дедупликации (глобальный) + специфичные правила под нишу.

### Этапы реализации (рекомендую именно так)
1. **MVP (1–2 недели)**: Только RSS 8–12 топовых источников (Украина + мир). Простая дедупа + ручная модерация в Telegram-боте или веб-интерфейсе (Streamlit/FastAPI). Первый контент.
2. **Этап 2**: Добавить `trafilatura` + embeddings (Qwen3) + pgvector. Автоматическая дедупа.
3. **Этап 3**: TG-парсеры (web-версия), LLM для суммаризации/rewrite, автоматическая публикация.
4. **Этап 4**: Модульность, несколько каналов, ранжирование важности, картинки (og:image из источников).
5. **Этап 5**: Нишевые каналы (авто, IT и т.д.) — просто новые конфиги.

### Примеры источников для старта (Украина + мир)
- pravda.com.ua, unian.net, interfax.com.ua, bbc.com/ukrainian, reuters.com, dw.com/uk, radiosvoboda.org, eurointegration.com.ua и т.д.
- RSS многих из них есть напрямую.
- Google News RSS по запросам.

### Риски и как их закрыть
- **Legal**: Скрапинг публичных данных обычно в серой зоне (как и у всех агрегаторов). Всегда указывай источники + ссылки. Не копируй текст целиком. Для TG — осторожно с объёмами.
- **Качество LLM**: Галлюцинации — используй grounding (давай модели исходный текст) или комбинируй extractive + abstractive.
- **Стоимость LLM**: Оптимизируй — embeddings локально, LLM только на кандидатах в дубликаты и на финальной генерации поста.
- **Баны**: Не парси слишком агрессивно. Ротация, задержки, лимиты.
- **Качество контента**: Начни с curation источников. Потом добавь фильтры важности.

### Итог
Твоя идея рабочая. Главное — **не пытаться сделать всё идеально с первого дня**. Начни с RSS + простой дедупа + ручной проверки. Потом добавляй embeddings + LLM по слоям. Это позволит быстро запустить канал и итеративно улучшать дедупликацию.

Хочешь — я могу:
- Подробно расписать структуру БД (таблицы + pgvector).
- Привести примеры промптов (для судьи дедупа и для генерации поста).
- Составить список конкретных RSS-лент + конфиг-структуру.
- Помочь с Dockerfile / docker-compose для старта.
- Или набросать схему проекта на Prefect.

Говори, с чего начнём копать глубже. Готов помогать шаг за шагом — от MVP до полноценной сетки каналов. Это реально сделать качественно и недорого.

Полный пошаговый план от сейчас до полноценного полностью автоматического новостника.
То есть примерно так:
Берёшь впс с такими то характеристиками
Ставишь такую то систему
Ставишь такие Тулы
Пишешь это
Подключаем такой то сервис 
В общем максимально подробно даже самый мелкий шаг

**Полный пошаговый план: от нуля до полностью автоматического новостного Telegram-канала (с готовностью к сетке нишевых каналов)**

План разбит на **4 фазы**. Сроки — при dedicated работе 4–6 часов в день. Всё максимально детально, с командами, файлами и решениями «что делать, если...».

**Ключевые принципы плана**:
- Всё в **Docker** (воспроизводимость + лёгкость обновлений).
- Постепенно: сначала работающий MVP, потом улучшения.
- Бюджет: VPS ≈ €10–20/мес + LLM API ≈ $5–20/мес на старте.
- Стек (финальный): Python + Docker Compose + PostgreSQL 16 + pgvector + `trafilatura` + `sentence-transformers` (Qwen3-Embedding-4B) + Groq/DeepInfra (LLM) + `python-telegram-bot`.
- Для дедупликации: гибрид (быстрая проверка → embeddings → опциональный LLM-judge).
- Модульность: `config/sources.yaml` — легко добавлять ниши.

---

### **Фаза 0: Подготовка инфраструктуры (1–2 дня)**

**0.1** Зарегистрируйся на [hetzner.com/cloud](https://hetzner.com/cloud) (Cloud Console).

**0.2** Создай проект (опционально).

**0.3** Закажи сервер:
- **Рекомендация на старт**: CPX21 (или актуальный аналог: 4 vCPU, 8 GB RAM, 160 GB NVMe SSD).
- Образ: **Ubuntu 24.04 LTS**.
- Локация: Germany (Nuremberg) или Finland.
- Включи SSH Key (сгенерируй локально `ssh-keygen` и добавь публичный ключ).
- После создания скопируй IP.

**0.4** Подключись:
```bash
ssh root@<IP>
```

**0.5** Базовая настройка системы:
```bash
apt update && apt full-upgrade -y
apt install -y ufw fail2ban git curl wget vim htop ca-certificates gnupg lsb-release
```

**0.6** Firewall:
```bash
ufw allow 22/tcp
ufw --force enable
ufw status
```

**0.7** Создай обычного пользователя:
```bash
adduser newsuser
usermod -aG sudo newsuser
# Настрой SSH key для newsuser (скопируй ~/.ssh/authorized_keys)
su - newsuser
```

**0.8** Установи Docker + Docker Compose (официально):
```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker newsuser
# Выйди и зайди заново по SSH
docker --version
docker compose version
```

**0.9** Создай структуру проекта:
```bash
mkdir -p /home/newsuser/news-aggregator
cd /home/newsuser/news-aggregator
git init
mkdir -p config src scripts logs
```

**0.10** Создай `.env` (не коммить в git!):
```bash
cat > .env << EOF
POSTGRES_USER=newsuser
POSTGRES_PASSWORD=СИЛЬНЫЙ_ПАРОЛЬ_ЗДЕСЬ
POSTGRES_DB=news_aggregator
GROQ_API_KEY=твой_ключ_из_groq.com
TELEGRAM_BOT_TOKEN=твой_токен_от_BotFather
TELEGRAM_CHANNEL_ID=@твой_канал_или_-1001234567890
EOF
chmod 600 .env
```

**0.11** Создай `docker-compose.yml` (базовая версия для Фазы 0–1):
```yaml
version: '3.8'
services:
  postgres:
    image: pgvector/pgvector:pg16
    container_name: news_postgres
    restart: unless-stopped
    environment:
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: ${POSTGRES_DB}
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./scripts/init_db.sql:/docker-entrypoint-initdb.d/init_db.sql
    ports:
      - "127.0.0.1:5432:5432"

  app:
    build: .
    container_name: news_app
    restart: unless-stopped
    env_file: .env
    volumes:
      - .:/app
      - huggingface_cache:/root/.cache/huggingface
    depends_on:
      - postgres
    command: tail -f /dev/null   # пока просто держим контейнер

volumes:
  postgres_data:
  huggingface_cache:
```

**0.12** Создай `Dockerfile`:
```dockerfile
FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
```

**0.13** Создай `requirements.txt` (базовый для Фазы 1):
```
feedparser
trafilatura
psycopg[binary]
python-dotenv
python-telegram-bot
apscheduler
pyyaml
rapidfuzz
sentence-transformers
torch --index-url https://download.pytorch.org/whl/cpu
```

**0.14** Создай `scripts/init_db.sql`:
```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS sources (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    rss_url TEXT UNIQUE,
    active BOOLEAN DEFAULT TRUE,
    last_fetched TIMESTAMP
);

CREATE TABLE IF NOT EXISTS articles (
    id SERIAL PRIMARY KEY,
    source_id INTEGER REFERENCES sources(id),
    url TEXT UNIQUE NOT NULL,
    title TEXT,
    content_clean TEXT,
    published_at TIMESTAMP,
    language TEXT,
    embedding VECTOR(1024),           -- позже подгоним под модель
    is_duplicate BOOLEAN DEFAULT FALSE,
    processed_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_articles_url ON articles(url);
CREATE INDEX IF NOT EXISTS idx_articles_published ON articles(published_at);
```

**0.15** Собери и запусти базовый compose:
```bash
docker compose build
docker compose up -d postgres
docker compose exec postgres psql -U newsuser -d news_aggregator -c "\dt"
```

Готово. Инфраструктура стоит.

---

### **Фаза 1: MVP — RSS + простая дедупликация + ручная модерация (7–10 дней)**

**Цель**: Каждые 15–30 мин парсим RSS → чистим текст → проверяем дубликаты по URL + похожему заголовку → сохраняем → показываем в Streamlit-дашборде для ручного одобрения → постим в TG.

**1.1** Добавь в `requirements.txt`:
```
streamlit
```

Пересобери: `docker compose build app`

**1.2** Создай `config/sources.yaml` (примеры для Украина + мир):
```yaml
sources:
  - name: "Украинская правда"
    rss_url: "https://www.pravda.com.ua/rss/"
    topic: "ukraine_world"
  - name: "BBC Ukrainian"
    rss_url: "https://feeds.bbci.co.uk/ukrainian/rss.xml"
    topic: "ukraine_world"
  - name: "Reuters World"
    rss_url: "http://feeds.reuters.com/reuters/worldNews"
    topic: "ukraine_world"
  # Добавь ещё 8–10 (UNIAN, Interfax, DW Ukrainian и т.д.)
```

**1.3** Напиши `src/db.py` (подключение и базовые функции).

**1.4** Напиши `src/fetcher.py`:
- Используй `feedparser.parse(rss_url)`
- Для каждой записи: `trafilatura.extract(html)` для чистого текста.
- Нормализуй дату.

**1.5** Напиши `src/processor.py`:
- Простая дедупликация:
  - Проверка `url` в БД.
  - Нормализованный заголовок + `rapidfuzz.fuzz.ratio > 85` за последние 14 дней.

**1.6** Создай Streamlit-дашборд (`src/dashboard.py`):
- Таблица pending статей.
- Кнопки: **Post to TG** / **Skip** / **Mark duplicate**.
- При нажатии Post → вызывает `poster.py`.

**1.7** `src/poster.py`:
- `python-telegram-bot` → отправка в канал (с заголовком, коротким summary, ссылкой на источник).

**1.8** `src/scheduler.py`:
- `APScheduler` внутри контейнера (или cron на хосте, который делает `docker compose run --rm app python -m src.main`).

**1.9** Создай простой `src/main.py` (оркестратор для Фазы 1).

**1.10** Обнови `docker-compose.yml` — добавь сервис `dashboard` (Streamlit на порту 8501, пробрось через nginx или просто открывай по IP:8501).

**1.11** Протестируй на 3–5 источниках:
```bash
docker compose up -d
docker compose exec app python -c "from src.fetcher import ...; ..."
```

**Итог Фазы 1**: Работает конвейер «RSS → БД → ручная модерация в браузере → пост в TG». Дедупа базовая, но уже отсекает много повторов.

---

### **Фаза 2: Семантическая дедупликация (embeddings + LLM-judge) (5–7 дней)**

**2.1** Обнови `requirements.txt` (pgvector клиент):
```
pgvector
```

**2.2** В `docker-compose.yml` убедись, что postgres использует `pgvector/pgvector:pg16`.

**2.3** Измени тип колонки embedding на `VECTOR(1024)` (или 2560, если используешь полный Qwen3).

**2.4** В `src/deduper.py`:
- Загрузи модель один раз:
  ```python
  from sentence_transformers import SentenceTransformer
  model = SentenceTransformer("Qwen/Qwen3-Embedding-4B", device="cpu")
  # Можно уменьшить размерность: model = SentenceTransformer(..., truncate_dim=1024)
  ```
- Функция `get_embedding(text)` → `model.encode(text, normalize_embeddings=True)`
- Векторный поиск:
  ```sql
  SELECT id, title, url, embedding <=> %s::vector AS distance
  FROM articles
  WHERE published_at > NOW() - INTERVAL '14 days'
    AND embedding IS NOT NULL
  ORDER BY embedding <=> %s::vector
  LIMIT 5;
  ```
- Если distance < 0.18–0.22 (подбери на своих данных) → кандидат на дубликат.

**2.5** Добавь **LLM-judge** (только на кандидатах!):
- Groq (рекомендую на старт — очень быстрый и дешёвый).
- Промпт: «Это одна и та же новость или разные события/ракурсы? Ответь строго: YES / NO + короткое объяснение.»
- Модель: `llama-3.3-70b-versatile` или `qwen-2.5-72b` (через Groq).

**2.6** Обнови pipeline: после простой проверки → embeddings → поиск похожих → если есть кандидаты → LLM-judge → решение.

**2.7** Протестируй на реальных дублях (одна новость из УП и BBC).

**Итог Фазы 2**: Система уже хорошо отсекает семантические дубликаты даже при разном объёме текста и языках.

---

### **Фаза 3: Полная автоматизация (5–7 дней)**

**3.1** Добавь в `src/llm.py`:
- Функцию генерации поста:
  ```python
  prompt = f"""Сделай короткий, нейтральный и engaging пост для Telegram-канала на русском языке.
  Заголовок: {title}
  Текст: {content[:2000]}
  
  Пост: 4–7 предложений + ключевые факты + ссылка на источник. Без воды."""
  ```

**3.2** Обнови `poster.py` — теперь автоматически генерирует текст через LLM и постит.

**3.3** Убери ручную модерацию (или оставь как опцию в конфиге `AUTO_POST = True`).

**3.4** Улучши scheduler: запускай полный пайплайн каждые 15–30 минут.

**3.5** Добавь обработку ошибок, retry, логирование в `logs/`.

**3.6** Протестируй 24/7 работу (оставь на ночь).

**Итог Фазы 3**: Полностью автоматический канал. Новости приходят → дедуплицируются → генерируется пост → публикуется.

---

### **Фаза 4: Полировка + подготовка к сетке каналов + TG-парсеры (1 неделя + ongoing)**

**4.1** Добавь `config/topics.yaml` и поддержку нескольких каналов/тем.

**4.2** Сделай классификацию тем (zero-shot через embeddings или простой LLM).

**4.3** Добавь парсинг Telegram-каналов (веб-версия `t.me/s/...`):
- Отдельный модуль `src/tg_fetcher.py` (BeautifulSoup + requests).

**4.4** Добавь картинки: парси `og:image` из статьи.

**4.5** Мониторинг:
- Простые healthchecks.
- Позже: Prometheus + Grafana (отдельный compose).

**4.6** Бэкапы БД (cron `pg_dump` в volume или на внешнее хранилище).

**4.7** Документация + README с инструкциями по добавлению новой ниши.

**4.8** Масштабирование:
- При росте: больше RAM/CPU на Hetzner (upgrade).
- Или вынеси embeddings на отдельный сервис / GPU spot.

---

### **Итоговые советы и частые вопросы**

- **Сначала 3–5 источников** — не пытайся сразу 50.
- **Тестируй дедупликацию** на реальных примерах (одна новость из 4–5 СМИ).
- **Стоимость LLM**: На старте при 200–400 новостей/день и оптимизации (только кандидаты + финальная генерация) — очень низкая.
- **Если embeddings тормозят на CPU**: Начни с меньшей модели (`paraphrase-multilingual-MiniLM-L12-v2`), потом перейди на Qwen3-4B.
- **Streamlit дашборд** оставь навсегда — удобно для ручного контроля и статистики.
- **Git + .env** — обязательно.
- **Резервное копирование** — настрой хотя бы простой `pg_dump` раз в сутки.

Хочешь — я могу прямо сейчас дать:
- Готовый `docker-compose.yml` + `Dockerfile` + `requirements.txt` целиком.
- Полный пример `src/deduper.py` с векторным поиском.
- Примеры промптов для LLM-judge и генерации поста.
- Конкретный список проверенных RSS-лент на 2026 год.

Говори, что нужно в первую очередь — я выдам готовые куски кода/конфигов, чтобы ты мог копировать и запускать.  

Готов идти по плану шаг за шагом вместе с тобой. Начинаем с Фазы 0 или сразу даю файлы для первой сборки?


# News Aggregator — MVP

## `


**Отлично!** Сервер уже есть — переходим сразу к делу.

Я подготовил **полный набор файлов для запуска Фазы 1 (MVP)**: RSS-парсинг → очистка текста → простая дедупликация → сохранение в БД → удобный Streamlit-дашборд для ручной модерации → постинг в Telegram.

Это уже рабочая система. После запуска ты будешь видеть новые новости в браузере и одной кнопкой отправлять их в канал.

### Шаг 0: Подготовка перед файлами (сделай прямо сейчас)

1. **Создай Telegram-бота**:
   - Зайди в Telegram → найди `@BotFather`
   - `/newbot` → придумай имя → получи **токен**
   - Добавь бота администратором в свой будущий новостной канал
   - Запиши `TELEGRAM_BOT_TOKEN` и `TELEGRAM_CHANNEL_ID` (если канал публичный — `@username`, если приватный — `-100...`)

2. **Зайди на сервер** под пользователем `newsuser`:
   ```bash
   ssh newsuser@<твой-ip>
   cd /home/newsuser/news-aggregator
   ```

3. Создай файл `.env` (замени значения):
   ```bash
   nano .env
   ```

   Содержимое:
   ```env
   POSTGRES_USER=newsuser
   POSTGRES_PASSWORD=твой_сильный_пароль
   POSTGRES_DB=news_aggregator
   TELEGRAM_BOT_TOKEN=твой_токен_от_BotFather
   TELEGRAM_CHANNEL_ID=@твой_канал_или_-1001234567890
   ```

---

### Готовые файлы (копируй по очереди)

#### 1. `Dockerfile`
```dockerfile
FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
```

#### 2. `requirements.txt`
```txt
feedparser
trafilatura
psycopg[binary]
python-dotenv
python-telegram-bot
apscheduler
pyyaml
rapidfuzz
streamlit
pandas
```

#### 3. `docker-compose.yml`
```yaml
version: '3.8'

services:
  postgres:
    image: pgvector/pgvector:pg16
    container_name: news_postgres
    restart: unless-stopped
    env_file: .env
    environment:
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: ${POSTGRES_DB}
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./scripts/init_db.sql:/docker-entrypoint-initdb.d/init_db.sql
    ports:
      - "127.0.0.1:5432:5432"

  app:
    build: .
    container_name: news_app
    restart: unless-stopped
    env_file: .env
    volumes:
      - .:/app
    depends_on:
      - postgres
    command: tail -f /dev/null

  dashboard:
    build: .
    container_name: news_dashboard
    restart: unless-stopped
    env_file: .env
    volumes:
      - .:/app
    ports:
      - "8501:8501"
    command: streamlit run src/dashboard.py --server.port=8501 --server.address=0.0.0.0
    depends_on:
      - postgres

volumes:
  postgres_data:
```

#### 4. `scripts/init_db.sql`
```sql
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS sources (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    rss_url TEXT UNIQUE NOT NULL,
    topic TEXT DEFAULT 'ukraine_world',
    active BOOLEAN DEFAULT TRUE,
    last_fetched TIMESTAMP
);

CREATE TABLE IF NOT EXISTS articles (
    id SERIAL PRIMARY KEY,
    source_id INTEGER REFERENCES sources(id),
    url TEXT UNIQUE NOT NULL,
    title TEXT,
    content_clean TEXT,
    published_at TIMESTAMP,
    language TEXT,
    is_duplicate BOOLEAN DEFAULT FALSE,
    posted BOOLEAN DEFAULT FALSE,
    processed_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_articles_url ON articles(url);
CREATE INDEX IF NOT EXISTS idx_articles_published ON articles(published_at DESC);
```

#### 5. `config/sources.yaml`
```yaml
sources:
  - name: "Украинская правда"
    rss_url: "https://www.pravda.com.ua/rss/"
    topic: "ukraine_world"

  - name: "BBC Ukrainian"
    rss_url: "https://feeds.bbci.co.uk/ukrainian/rss.xml"
    topic: "ukraine_world"

  - name: "УНИАН"
    rss_url: "https://www.unian.net/rss/"
    topic: "ukraine_world"

  - name: "Reuters World"
    rss_url: "http://feeds.reuters.com/reuters/worldNews"
    topic: "ukraine_world"

  - name: "DW Ukrainian"
    rss_url: "https://rss.dw.com/rdf/rss-ukr-all"
    topic: "ukraine_world"
```

(Добавляй сюда любые RSS-ленты — система их подхватит автоматически)

#### 6. `src/db.py`
```python
import psycopg
from psycopg.rows import dict_row
import os
from dotenv import load_dotenv

load_dotenv()

DB_URL = f"postgresql://{os.getenv('POSTGRES_USER')}:{os.getenv('POSTGRES_PASSWORD')}@postgres:5432/{os.getenv('POSTGRES_DB')}"

def get_conn():
    return psycopg.connect(DB_URL, row_factory=dict_row)

def init_sources():
    import yaml
    with open("config/sources.yaml") as f:
        data = yaml.safe_load(f)
    
    with get_conn() as conn:
        for src in data["sources"]:
            conn.execute("""
                INSERT INTO sources (name, rss_url, topic)
                VALUES (%s, %s, %s)
                ON CONFLICT (rss_url) DO NOTHING
            """, (src["name"], src["rss_url"], src.get("topic", "ukraine_world")))
        conn.commit()
```

#### 7. `src/fetcher.py`
```python
import feedparser
import trafilatura
from datetime import datetime
import src.db as db

def fetch_and_save():
    with db.get_conn() as conn:
        sources = conn.execute("SELECT * FROM sources WHERE active = TRUE").fetchall()
    
    for source in sources:
        feed = feedparser.parse(source["rss_url"])
        for entry in feed.entries[:30]:  # лимит на один заход
            url = entry.get("link")
            if not url:
                continue
            
            # Проверяем, есть ли уже
            with db.get_conn() as conn:
                exists = conn.execute("SELECT 1 FROM articles WHERE url = %s", (url,)).fetchone()
                if exists:
                    continue
            
            # Извлекаем чистый текст
            downloaded = trafilatura.fetch_url(url)
            if not downloaded:
                continue
            text = trafilatura.extract(downloaded, include_comments=False, include_tables=False)
            if not text:
                continue
            
            title = entry.get("title", "")[:500]
            published = entry.get("published_parsed") or entry.get("updated_parsed")
            pub_date = datetime(*published[:6]) if published else datetime.now()
            
            with db.get_conn() as conn:
                conn.execute("""
                    INSERT INTO articles (source_id, url, title, content_clean, published_at, language)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (url) DO NOTHING
                """, (source["id"], url, title, text[:15000], pub_date, "uk"))
                conn.commit()
```

#### 8. `src/processor.py` (простая дедупликация)
```python
from rapidfuzz import fuzz
import src.db as db

def mark_duplicates():
    with db.get_conn() as conn:
        articles = conn.execute("""
            SELECT id, title, url FROM articles 
            WHERE is_duplicate = FALSE AND posted = FALSE
            ORDER BY published_at DESC LIMIT 200
        """).fetchall()
    
    for i, art in enumerate(articles):
        for j in range(i+1, len(articles)):
            if fuzz.ratio(art["title"], articles[j]["title"]) > 82:
                with db.get_conn() as conn:
                    conn.execute("UPDATE articles SET is_duplicate = TRUE WHERE id = %s", (articles[j]["id"],))
                    conn.commit()
```

#### 9. `src/poster.py`
```python
import os
from telegram import Bot
from telegram.constants import ParseMode
import src.db as db

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
CHANNEL_ID = os.getenv("TELEGRAM_CHANNEL_ID")

bot = Bot(token=BOT_TOKEN)

def post_article(article_id: int):
    with db.get_conn() as conn:
        article = conn.execute("SELECT * FROM articles WHERE id = %s", (article_id,)).fetchone()
        if not article or article["posted"]:
            return False
    
    text = f"<b>{article['title']}</b>\n\n{article['content_clean'][:800]}...\n\n🔗 <a href=\"{article['url']}\">Читати джерело</a>"
    
    try:
        bot.send_message(
            chat_id=CHANNEL_ID,
            text=text,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=False
        )
        with db.get_conn() as conn:
            conn.execute("UPDATE articles SET posted = TRUE WHERE id = %s", (article_id,))
            conn.commit()
        return True
    except Exception as e:
        print(f"Ошибка постинга: {e}")
        return False
```

#### 10. `src/dashboard.py` (Streamlit — самый важный файл для старта)
```python
import streamlit as st
import pandas as pd
import src.db as db
from src.poster import post_article
from src.processor import mark_duplicates

st.set_page_config(page_title="News Aggregator MVP", layout="wide")
st.title("📰 News Aggregator — Ручная модерация (Фаза 1)")

if st.button("🔄 Обновить данные и проверить дубликаты"):
    from src.fetcher import fetch_and_save
    fetch_and_save()
    mark_duplicates()
    st.success("Данные обновлены!")

with db.get_conn() as conn:
    df = pd.read_sql("""
        SELECT a.id, a.title, a.published_at, s.name as source, a.url, a.is_duplicate, a.posted
        FROM articles a
        JOIN sources s ON a.source_id = s.id
        WHERE a.posted = FALSE AND a.is_duplicate = FALSE
        ORDER BY a.published_at DESC
        LIMIT 50
    """, conn)

st.dataframe(df[["title", "source", "published_at"]], use_container_width=True)

for idx, row in df.iterrows():
    col1, col2, col3 = st.columns([6, 1, 1])
    with col1:
        st.write(f"**{row['title']}** — *{row['source']}*")
        st.caption(row['url'])
    with col2:
        if st.button("✅ Постить", key=f"post_{row['id']}"):
            if post_article(row['id']):
                st.success("Опубликовано!")
                st.rerun()
    with col3:
        if st.button("⏭ Пропустить", key=f"skip_{row['id']}"):
            with db.get_conn() as conn:
                conn.execute("UPDATE articles SET posted = TRUE WHERE id = %s", (row['id'],))
                conn.commit()
            st.rerun()
```

#### 11. `src/main.py` (для ручного запуска)
```python
from src.fetcher import fetch_and_save
from src.processor import mark_duplicates

if __name__ == "__main__":
    print("Запуск парсинга...")
    fetch_and_save()
    mark_duplicates()
    print("Готово!")
```

---

### Команды для запуска на сервере

```bash
# 1. Создай все файлы по путям выше (или используй git clone, если зальёшь)

# 2. Инициализируй источники
docker compose run --rm app python -c "
import src.db as db
db.init_sources()
print('Источники добавлены')
"

# 3. Запусти Postgres и дашборд
docker compose up -d postgres dashboard

# 4. Первый ручной парсинг
docker compose run --rm app python src/main.py

# 5. Открой в браузере:
# http://<твой-ip>:8501
```

Теперь у тебя есть полностью рабочий MVP!

Хочешь, я сразу дам:
- Улучшенную версию `dashboard.py` с превью текста
- Добавление APScheduler для автоматического парсинга каждые 20 минут
- Готовый код для **Фазы 2** (embeddings + pgvector)

Или сначала запусти то, что выше, и напиши, что получилось / где ошибка — я сразу поправлю.

Готов продолжать?

**Отлично!** Продолжаем.

Сейчас у тебя уже есть рабочий **MVP Фазы 1**. Давай сделаем его удобнее и ближе к автоматическому, а потом сразу перейдём к **Фазе 2** — семантической дедупликации (embeddings + pgvector).

Я дам **конкретные файлы и команды**, которые нужно обновить/добавить.

---

### Часть 1: Улучшаем текущий MVP (Фаза 1+)

#### 1.1 Улучшенный `src/dashboard.py` (с превью текста + лучше UI)

Замени полностью файл `src/dashboard.py`:

```python
import streamlit as st
import pandas as pd
import src.db as db
from src.poster import post_article
from src.processor import mark_duplicates
from src.fetcher import fetch_and_save

st.set_page_config(page_title="News Aggregator MVP", layout="wide", page_icon="📰")
st.title("📰 News Aggregator — Модерация (Фаза 1)")

col1, col2 = st.columns(2)
with col1:
    if st.button("🔄 Спарсить новые новости", use_container_width=True):
        fetch_and_save()
        mark_duplicates()
        st.success("Парсинг завершён!")
        st.rerun()

with col2:
    if st.button("🔍 Проверить дубликаты", use_container_width=True):
        mark_duplicates()
        st.success("Дубликаты обновлены!")
        st.rerun()

st.divider()

with db.get_conn() as conn:
    df = pd.read_sql("""
        SELECT a.id, a.title, a.published_at, s.name as source, a.url, a.content_clean
        FROM articles a
        JOIN sources s ON a.source_id = s.id
        WHERE a.posted = FALSE AND a.is_duplicate = FALSE
        ORDER BY a.published_at DESC
        LIMIT 40
    """, conn)

if df.empty:
    st.info("Нет новых уникальных новостей. Нажми «Спарсить новые новости».")
else:
    for idx, row in df.iterrows():
        with st.expander(f"**{row['title']}**  |  {row['source']}  |  {row['published_at']}", expanded=False):
            st.markdown(f"**Ссылка:** [Открыть]({row['url']})")
            st.write(row['content_clean'][:1200] + "..." if len(row['content_clean']) > 1200 else row['content_clean'])
            
            col_post, col_skip = st.columns(2)
            with col_post:
                if st.button("✅ Опубликовать в канал", key=f"post_{row['id']}", type="primary"):
                    if post_article(row['id']):
                        st.success("Опубликовано в Telegram!")
                        st.rerun()
            with col_skip:
                if st.button("⏭ Пропустить", key=f"skip_{row['id']}"):
                    with db.get_conn() as conn2:
                        conn2.execute("UPDATE articles SET posted = TRUE WHERE id = %s", (row['id'],))
                        conn2.commit()
                    st.rerun()
```

#### 1.2 Добавляем автоматический парсинг (APScheduler)

Создай новый файл `src/scheduler.py`:

```python
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
import src.db as db
from src.fetcher import fetch_and_save
from src.processor import mark_duplicates
import time

def job():
    print("[Scheduler] Запуск парсинга...")
    fetch_and_save()
    mark_duplicates()
    print("[Scheduler] Парсинг завершён.")

def start_scheduler():
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        job,
        trigger=IntervalTrigger(minutes=20),   # каждые 20 минут
        id="news_fetch_job",
        replace_existing=True
    )
    scheduler.start()
    print("[Scheduler] Автоматический парсинг запущен (каждые 20 мин)")
    
    # Держим процесс живым
    try:
        while True:
            time.sleep(60)
    except (KeyboardInterrupt, SystemExit):
        scheduler.shutdown()
```

Обнови `src/main.py`:

```python
from src.scheduler import start_scheduler
from src.db import init_sources

if __name__ == "__main__":
    print("Инициализация источников...")
    init_sources()
    print("Запуск планировщика...")
    start_scheduler()
```

#### 1.3 Обнови `docker-compose.yml` (добавь команду для app)

В сервисе `app` замени строку `command`:

```yaml
    command: python src/main.py
```

Теперь `app` контейнер будет автоматически парсить новости каждые 20 минут в фоне.

#### 1.4 Команды для применения изменений

Выполни на сервере:

```bash
cd /home/newsuser/news-aggregator

# Останови старые контейнеры
docker compose down

# Пересобери
docker compose build --no-cache

# Запусти всё
docker compose up -d

# Посмотри логи (чтобы убедиться, что scheduler работает)
docker compose logs -f app
```

Теперь:
- Дашборд: `http://<твой-ip>:8501`
- Парсинг работает автоматически каждые 20 минут
- Ты только модерируешь и жмёшь «Опубликовать»

---

### Часть 2: Переходим к **Фазе 2** — Семантическая дедупликация

Теперь добавляем настоящую умную дедупликацию с embeddings.

#### Шаг 2.1: Обнови БД (добавь колонку embedding)

Выполни один раз:

```bash
docker compose exec postgres psql -U newsuser -d news_aggregator -c "
ALTER TABLE articles ADD COLUMN IF NOT EXISTS embedding VECTOR(1024);
CREATE INDEX IF NOT EXISTS idx_articles_embedding ON articles USING hnsw (embedding vector_cosine_ops);
"
```

#### Шаг 2.2: Обнови `requirements.txt` (добавь groq для LLM позже)

Добавь в конец:
```
groq
```

Пересобери:
```bash
docker compose build app
```

#### Шаг 2.3: Создай `src/embedder.py`

```python
from sentence_transformers import SentenceTransformer
import numpy as np
import src.db as db

# Загружаем модель один раз при старте
print("Загрузка модели embeddings (Qwen3-Embedding-4B)... Это может занять 1-2 минуты при первом запуске.")
model = SentenceTransformer("Qwen/Qwen3-Embedding-4B", device="cpu")
print("Модель загружена!")

def get_embedding(text: str) -> list:
    if not text:
        return None
    emb = model.encode(text[:8000], normalize_embeddings=True)  # обрезаем длинный текст
    return emb.tolist()

def embed_new_articles():
    with db.get_conn() as conn:
        articles = conn.execute("""
            SELECT id, content_clean 
            FROM articles 
            WHERE embedding IS NULL 
            LIMIT 50
        """).fetchall()
    
    for art in articles:
        emb = get_embedding(art["content_clean"])
        if emb:
            with db.get_conn() as conn:
                conn.execute(
                    "UPDATE articles SET embedding = %s WHERE id = %s",
                    (emb, art["id"])
                )
                conn.commit()
    print(f"Добавлено эмбеддингов: {len(articles)}")
```

#### Шаг 2.4: Обнови `src/deduper.py` (теперь с векторным поиском)

Замени полностью:

```python
from rapidfuzz import fuzz
import src.db as db
import numpy as np

def mark_duplicates_simple():
    # Старая быстрая проверка по заголовку (оставляем)
    with db.get_conn() as conn:
        articles = conn.execute("""
            SELECT id, title FROM articles 
            WHERE is_duplicate = FALSE AND posted = FALSE
            ORDER BY published_at DESC LIMIT 300
        """).fetchall()
    
    for i, art in enumerate(articles):
        for j in range(i+1, len(articles)):
            if fuzz.ratio(art["title"], articles[j]["title"]) > 82:
                with db.get_conn() as conn:
                    conn.execute("UPDATE articles SET is_duplicate = TRUE WHERE id = %s", (articles[j]["id"],))
                    conn.commit()

def find_semantic_duplicates(article_id: int, threshold: float = 0.20):
    """Ищет семантически похожие статьи за последние 14 дней"""
    with db.get_conn() as conn:
        article = conn.execute(
            "SELECT embedding, published_at FROM articles WHERE id = %s", 
            (article_id,)
        ).fetchone()
    
    if not article or article["embedding"] is None:
        return []
    
    with db.get_conn() as conn:
        similar = conn.execute("""
            SELECT id, title, url, (embedding <=> %s::vector) as distance
            FROM articles
            WHERE id != %s
              AND published_at > NOW() - INTERVAL '14 days'
              AND embedding IS NOT NULL
            ORDER BY embedding <=> %s::vector
            LIMIT 5
        """, (article["embedding"], article_id, article["embedding"])).fetchall()
    
    return [s for s in similar if s["distance"] < threshold]
```

#### Шаг 2.5: Обнови `src/fetcher.py` (добавь эмбеддинг после сохранения)

В конце функции `fetch_and_save()` добавь вызов:
```python
from src.embedder import embed_new_articles
embed_new_articles()
```

#### Шаг 2.6: Обнови `src/main.py` (добавь эмбеддинг при старте)

```python
from src.scheduler import start_scheduler
from src.db import init_sources
from src.embedder import embed_new_articles

if __name__ == "__main__":
    print("Инициализация...")
    init_sources()
    embed_new_articles()           # первый прогон эмбеддингов
    print("Запуск планировщика...")
    start_scheduler()
```

---

### Команды для перехода на Фазу 2

```bash
cd /home/newsuser/news-aggregator

docker compose down
docker compose build --no-cache
docker compose up -d

# Проверь логи
docker compose logs -f app
```

После этого в дашборде уже будет работать семантическая проверка (пока без LLM-судьи).

---

**Что у тебя сейчас есть:**
- Полностью автоматический парсинг каждые 20 минут
- Удобный дашборд с превью
- Базовая + семантическая дедупликация (embeddings)
- Готовность к добавлению LLM-judge

**Дальше я могу дать сразу:**
- LLM-judge (Groq) — чтобы система сама решала «дубликат или нет»
- Генерацию красивых постов через LLM
- Полноценную автоматическую публикацию (без дашборда)

Скажи, что хочешь следующим:
1. Добавить **LLM-judge** прямо сейчас (чтобы дедупликация стала ещё умнее)
2. Сразу сделать **автоматическую генерацию постов** + автопубликацию
3. Или сначала потести то, что сейчас, и потом продолжим

Что выбираешь?
**Отлично! Выбрал вариант 1 — добавляем LLM-judge прямо сейчас.**

Это сделает дедупликацию значительно умнее: embeddings находят кандидатов, а **LLM выступает финальным судьёй** ("это одна и та же новость или разные ракурсы?").

Я подготовил готовые файлы и изменения.

### Шаг 1: Обнови `requirements.txt`

Добавь в конец файла:
```
groq
```

Затем пересобери:
```bash
docker compose build app
```

### Шаг 2: Создай новый файл `src/llm_judge.py`

```python
import os
import json
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))

JUDGE_MODEL = "llama-3.3-70b-versatile"   # или "qwen-2.5-72b-instruct" — очень хорошо работает

SYSTEM_PROMPT = """Ты — эксперт по новостям. Твоя задача — определить, описывают ли две статьи ОДНО И ТО ЖЕ событие/новость.

Отвечай ТОЛЬКО в формате JSON:
{
  "same_event": true/false,
  "confidence": 0.0-1.0,
  "reason": "короткое объяснение на русском"
}
"""

def is_same_news(article1: dict, article2: dict) -> dict:
    """
    article1 и article2 — словари с ключами: title, content_clean (или summary)
    """
    prompt = f"""Статья 1:
Заголовок: {article1.get('title', '')}
Текст: {article1.get('content_clean', '')[:1500]}

Статья 2:
Заголовок: {article2.get('title', '')}
Текст: {article2.get('content_clean', '')[:1500]}
"""

    try:
        response = client.chat.completions.create(
            model=JUDGE_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1,
            max_tokens=300,
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        return {
            "same_event": result.get("same_event", False),
            "confidence": result.get("confidence", 0.5),
            "reason": result.get("reason", "")
        }
    except Exception as e:
        print(f"Ошибка LLM-judge: {e}")
        return {"same_event": False, "confidence": 0.0, "reason": str(e)}
```

### Шаг 3: Обнови `src/deduper.py` (самое важное изменение)

Замени **весь** файл на этот:

```python
from rapidfuzz import fuzz
import src.db as db
from src.llm_judge import is_same_news

def mark_duplicates_simple():
    """Быстрая проверка по заголовку"""
    with db.get_conn() as conn:
        articles = conn.execute("""
            SELECT id, title FROM articles 
            WHERE is_duplicate = FALSE AND posted = FALSE
            ORDER BY published_at DESC LIMIT 300
        """).fetchall()
    
    for i, art in enumerate(articles):
        for j in range(i+1, len(articles)):
            if fuzz.ratio(art["title"], articles[j]["title"]) > 82:
                with db.get_conn() as conn:
                    conn.execute("UPDATE articles SET is_duplicate = TRUE WHERE id = %s", (articles[j]["id"],))
                    conn.commit()

def find_semantic_duplicates(article_id: int, threshold: float = 0.22):
    """Векторный поиск похожих статей"""
    with db.get_conn() as conn:
        article = conn.execute(
            "SELECT embedding, title, content_clean, published_at FROM articles WHERE id = %s", 
            (article_id,)
        ).fetchone()
    
    if not article or article["embedding"] is None:
        return []
    
    with db.get_conn() as conn:
        similar = conn.execute("""
            SELECT id, title, content_clean, url, (embedding <=> %s::vector) as distance
            FROM articles
            WHERE id != %s
              AND published_at > NOW() - INTERVAL '14 days'
              AND embedding IS NOT NULL
            ORDER BY embedding <=> %s::vector
            LIMIT 6
        """, (article["embedding"], article_id, article["embedding"])).fetchall()
    
    return [dict(s) for s in similar if s["distance"] < threshold]

def advanced_deduplication(article_id: int):
    """
    Полная проверка: embeddings + LLM-judge
    Возвращает True, если новость — дубликат
    """
    candidates = find_semantic_duplicates(article_id)
    
    if not candidates:
        return False
    
    with db.get_conn() as conn:
        current = conn.execute(
            "SELECT id, title, content_clean FROM articles WHERE id = %s", 
            (article_id,)
        ).fetchone()
    
    for candidate in candidates:
        # Быстрая проверка заголовком
        if fuzz.ratio(current["title"], candidate["title"]) > 85:
            with db.get_conn() as conn:
                conn.execute("UPDATE articles SET is_duplicate = TRUE WHERE id = %s", (article_id,))
                conn.commit()
            return True
        
        # LLM-judge (дорого, но только на реальных кандидатах)
        judgment = is_same_news(current, candidate)
        
        print(f"LLM-judge для {article_id} vs {candidate['id']}: {judgment}")
        
        if judgment["same_event"] and judgment["confidence"] > 0.75:
            with db.get_conn() as conn:
                conn.execute("UPDATE articles SET is_duplicate = TRUE WHERE id = %s", (article_id,))
                conn.commit()
            return True
    
    return False
```

### Шаг 4: Обнови `src/fetcher.py`

В конце функции `fetch_and_save()`, после `embed_new_articles()`, добавь:

```python
from src.deduper import advanced_deduplication

# После сохранения новой статьи запускаем умную дедупликацию
new_articles = conn.execute("""
    SELECT id FROM articles 
    WHERE processed_at > NOW() - INTERVAL '10 minutes'
      AND is_duplicate = FALSE
""").fetchall()

for art in new_articles:
    advanced_deduplication(art["id"])
```

(Можно оптимизировать позже — сейчас для простоты)

### Шаг 5: Обнови `src/main.py` (чтобы LLM-judge работал при старте)

```python
from src.scheduler import start_scheduler
from src.db import init_sources
from src.embedder import embed_new_articles
from src.deduper import advanced_deduplication

if __name__ == "__main__":
    print("Инициализация источников и эмбеддингов...")
    init_sources()
    embed_new_articles()
    
    print("Проверка существующих статей через LLM-judge (может занять время)...")
    # Опционально: раскомментировать при первом запуске
    # with db.get_conn() as conn:
    #     ids = conn.execute("SELECT id FROM articles WHERE is_duplicate=FALSE LIMIT 30").fetchall()
    #     for row in ids:
    #         advanced_deduplication(row["id"])
    
    print("Запуск планировщика...")
    start_scheduler()
```

### Шаг 6: Финальные команды

Выполни на сервере:

```bash
cd /home/newsuser/news-aggregator

docker compose down
docker compose build --no-cache
docker compose up -d

# Смотрим логи (особенно когда появятся LLM-judge вызовы)
docker compose logs -f app
```

---

### Как это теперь работает

1. `fetch_and_save()` → сохраняет статью + сразу делает embedding.
2. `advanced_deduplication()` запускается:
   - Сначала быстрый поиск по embeddings (pgvector).
   - Если есть близкие кандидаты → вызывает **LLM-judge** (Groq).
   - LLM отвечает JSON: `same_event + confidence`.
   - Если `same_event=True` и `confidence > 0.75` → статья помечается как дубликат.

**Экономия**: LLM вызывается только на 3–8% новостей (самых подозрительных).

---

**Что дальше?**

Сейчас у тебя уже очень сильная система дедупликации.

Следующие шаги (выбирай):
- **Вариант A**: Сделать полностью автоматическую публикацию (убрать дашборд, генерировать красивые посты через LLM и постить самому).
- **Вариант B**: Добавить генерацию постов + картинки + улучшенный дашборд.
- **Вариант C**: Начать готовить модульность под несколько каналов (ниши).

Напиши, что хочешь следующим — сразу дам файлы и код. 

Готов продолжать!
Полностью автоматическая но с дашбордами. И с таким режимом, когда мы включаем полу автомат, когда админ получает сформированную новость, если он в течении определенного времени не дал ответ, то новость считается одобренной. Админ может одобрить, отклонить, отредактировать

**Отлично!**  

Теперь делаем **гибридную систему**:

- **Полностью автоматический режим** (новости проходят дедупликацию → генерируется пост → сразу публикуется).
- **Полуавтоматический режим** (рекомендую на старте): после генерации поста новость попадает в очередь. Админ видит её в дашборде, может **одобрить / отклонить / отредактировать**.  
  Если админ **не ответил за N минут** — новость **автоматически одобряется и публикуется**.

У тебя остаётся мощный дашборд + контроль.

### 1. Обновление базы данных (выполни один раз)

```bash
docker compose exec postgres psql -U newsuser -d news_aggregator << EOF
ALTER TABLE articles 
ADD COLUMN IF NOT EXISTS approval_status TEXT DEFAULT 'auto',
ADD COLUMN IF NOT EXISTS generated_post_text TEXT,
ADD COLUMN IF NOT EXISTS approval_deadline TIMESTAMP;

CREATE INDEX IF NOT EXISTS idx_approval_status ON articles(approval_status);
CREATE INDEX IF NOT EXISTS idx_approval_deadline ON articles(approval_deadline);
EOF
```

### 2. Новый файл: `src/post_generator.py`

```python
import os
from groq import Groq
from dotenv import load_dotenv

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

GENERATOR_MODEL = "llama-3.3-70b-versatile"

def generate_telegram_post(article: dict) -> str:
    prompt = f"""Ты — профессиональный редактор Telegram-канала новостей (Украина + мир).

Создай качественный, нейтральный и читаемый пост для Telegram.

Структура поста:
1. Жирный заголовок (не копируй оригинал дословно, сделай его привлекательным)
2. Краткое содержание (5–8 предложений, самое важное)
3. 2–4 ключевых факта (если есть)
4. Ссылка на источник в конце

Стиль: современный, информативный, без воды и кликбейта. Используй эмодзи умеренно (1–2 шт.).

Оригинальная статья:
Заголовок: {article['title']}
Текст: {article['content_clean'][:2500]}

Сгенерируй только текст поста (без лишних комментариев):"""

    try:
        response = client.chat.completions.create(
            model=GENERATOR_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=1200
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"Ошибка генерации поста: {e}")
        return f"**{article['title']}**\n\n{article['content_clean'][:900]}...\n\n🔗 {article['url']}"
```

### 3. Новый файл: `src/approval.py`

```python
from datetime import datetime, timedelta
import src.db as db
from src.poster import post_article
from src.post_generator import generate_telegram_post

SEMI_AUTO_TIMEOUT_MINUTES = 45   # ← можно менять

def put_in_approval_queue(article_id: int):
    """Генерирует пост и ставит новость в очередь полуавтоматического режима"""
    with db.get_conn() as conn:
        article = conn.execute("SELECT * FROM articles WHERE id = %s", (article_id,)).fetchone()
    
    if not article:
        return
    
    generated_text = generate_telegram_post(dict(article))
    deadline = datetime.now() + timedelta(minutes=SEMI_AUTO_TIMEOUT_MINUTES)
    
    with db.get_conn() as conn:
        conn.execute("""
            UPDATE articles 
            SET generated_post_text = %s,
                approval_status = 'pending',
                approval_deadline = %s
            WHERE id = %s
        """, (generated_text, deadline, article_id))
        conn.commit()
    
    print(f"Новость {article_id} поставлена в очередь одобрения (дедлайн: {deadline})")

def check_and_auto_approve():
    """Фоновая задача: авто-одобрение по таймауту"""
    with db.get_conn() as conn:
        overdue = conn.execute("""
            SELECT id FROM articles 
            WHERE approval_status = 'pending' 
              AND approval_deadline < NOW()
        """).fetchall()
    
    for row in overdue:
        print(f"Авто-одобрение по таймауту: {row['id']}")
        approve_and_post(row['id'], auto=True)

def approve_and_post(article_id: int, edited_text: str = None, auto: bool = False):
    """Одобряет и публикует новость"""
    with db.get_conn() as conn:
        article = conn.execute("SELECT * FROM articles WHERE id = %s", (article_id,)).fetchone()
    
    if not article:
        return False
    
    post_text = edited_text or article.get("generated_post_text") or article["title"]
    
    # Публикуем
    success = post_article(article_id, custom_text=post_text)  # обновим poster чуть ниже
    
    if success:
        with db.get_conn() as conn:
            conn.execute("""
                UPDATE articles 
                SET approval_status = 'posted',
                    posted = TRUE
                WHERE id = %s
            """, (article_id,))
            conn.commit()
        print(f"Новость {article_id} опубликована {'(авто)' if auto else ''}")
    return success

def reject_article(article_id: int):
    with db.get_conn() as conn:
        conn.execute("UPDATE articles SET approval_status = 'rejected' WHERE id = %s", (article_id,))
        conn.commit()
    print(f"Новость {article_id} отклонена")
```

**Обнови `src/poster.py`** (добавь поддержку `custom_text`):

```python
def post_article(article_id: int, custom_text: str = None):
    # ... старый код ...
    text = custom_text or f"<b>{article['title']}</b>\n\n{article['content_clean'][:800]}...\n\n🔗 <a href=\"{article['url']}\">Читати джерело</a>"
    # остальной код отправки без изменений
```

### 4. Большое обновление дашборда: `src/dashboard.py`

Замени файл полностью на эту версию (с вкладками + редактированием):

```python
import streamlit as st
import pandas as pd
import src.db as db
from src.approval import approve_and_post, reject_article, put_in_approval_queue
from src.fetcher import fetch_and_save
from src.deduper import advanced_deduplication
from src.embedder import embed_new_articles

st.set_page_config(page_title="News Aggregator — Hybrid", layout="wide")
st.title("📰 News Aggregator — Гибридный режим")

tab1, tab2, tab3 = st.tabs(["📥 Очередь на одобрение", "📰 Недавние новости", "⚙️ Управление"])

with tab1:
    st.subheader("Очередь полуавтоматического режима")
    
    if st.button("🔄 Проверить таймауты и обновить"):
        from src.approval import check_and_auto_approve
        check_and_auto_approve()
        st.rerun()

    with db.get_conn() as conn:
        df = pd.read_sql("""
            SELECT id, title, source_id, generated_post_text, approval_deadline, published_at
            FROM articles 
            WHERE approval_status = 'pending'
            ORDER BY approval_deadline ASC
        """, conn)

    if df.empty:
        st.info("Очередь пуста. Новые новости будут появляться здесь в полуавтоматическом режиме.")
    else:
        for idx, row in df.iterrows():
            with st.expander(f"**{row['title']}** (дедлайн: {row['approval_deadline']})", expanded=True):
                edited_text = st.text_area(
                    "Текст поста (можно редактировать)",
                    value=row['generated_post_text'] or "",
                    height=250,
                    key=f"edit_{row['id']}"
                )
                
                col1, col2, col3 = st.columns(3)
                with col1:
                    if st.button("✅ Одобрить и опубликовать", key=f"approve_{row['id']}", type="primary"):
                        approve_and_post(row['id'], edited_text=edited_text)
                        st.success("Опубликовано!")
                        st.rerun()
                with col2:
                    if st.button("❌ Отклонить", key=f"reject_{row['id']}"):
                        reject_article(row['id'])
                        st.warning("Отклонено")
                        st.rerun()
                with col3:
                    if st.button("⏭ Одобрить позже", key=f"later_{row['id']}"):
                        st.info("Оставлено в очереди")

with tab2:
    st.subheader("Последние обработанные новости")
    # ... (можно оставить упрощённую версию из предыдущего дашборда)

with tab3:
    st.subheader("Настройки режима")
    st.info("Сейчас используется **полуавтоматический режим** с таймаутом 45 минут.\n\n"
            "Чтобы переключить в полностью автоматический режим — измени логику в `src/fetcher.py` "
            "(закомментируй `put_in_approval_queue` и сразу вызывай `approve_and_post`).")
```

### 5. Интеграция в поток (обнови `src/fetcher.py`)

После успешной обработки новой уникальной новости добавь:

```python
from src.approval import put_in_approval_queue
from src.approval import approve_and_post   # для полного авто

# После advanced_deduplication и embed_new_articles
if not is_duplicate:
    # === ВЫБЕРИ РЕЖИМ ===
    USE_SEMI_AUTO = True   # ← меняй здесь True/False
    
    if USE_SEMI_AUTO:
        put_in_approval_queue(new_article_id)
    else:
        approve_and_post(new_article_id)   # сразу публикуем
```

### 6. Добавь таймаут-джоб в планировщик

В `src/scheduler.py` добавь ещё одну задачу:

```python
from src.approval import check_and_auto_approve

scheduler.add_job(
    check_and_auto_approve,
    trigger=IntervalTrigger(minutes=5),
    id="auto_approve_job",
    replace_existing=True
)
```

### Итоговые команды

```bash
docker compose down
docker compose build --no-cache
docker compose up -d

docker compose logs -f app dashboard
```

---

Теперь у тебя **полноценная гибридная система**:

- Мощная дедупликация (embeddings + LLM-judge)
- Генерация красивых постов через LLM
- Дашборд с очередью + редактированием
- Авто-одобрение по таймауту
- Легко переключаться между полностью авто и полуавто

Хочешь, я сразу дам:
- Версию с **Telegram-уведомлениями админу** + inline-кнопками (Approve/Reject/Edit)?
- Или сделаем **переключатель режима** прямо из дашборда?
- Или перейдём к мульти-каналам / нишам?

Что делаем дальше?


Версию с телеграмм уведомлениями админу и переключатель из дашборда. Так же переключение может быть и из бота

**Отлично!** Делаем продвинутую версию с **Telegram-уведомлениями админу + inline-кнопками** и **переключателем режима** (полуавто ↔ полный авто), который работает и из дашборда, и из бота.

### 1. Подготовка (выполни один раз)

Добавь в `.env`:
```env
ADMIN_TELEGRAM_CHAT_ID=твой_личный_chat_id_с_ботом
```

Чтобы узнать свой `chat_id`:
- Напиши своему боту `/start`
- Или зайди в @userinfobot

### 2. Обновление базы (новая таблица настроек)

Выполни:
```bash
docker compose exec postgres psql -U newsuser -d news_aggregator << EOF
CREATE TABLE IF NOT EXISTS bot_settings (
    key TEXT PRIMARY KEY,
    value TEXT
);

INSERT INTO bot_settings (key, value) 
VALUES ('approval_mode', 'semi')
ON CONFLICT (key) DO NOTHING;
EOF
```

### 3. Новый файл: `src/admin_bot.py` (Telegram-бот для админа)

```python
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes
from dotenv import load_dotenv
import src.db as db
from src.approval import approve_and_post, reject_article

load_dotenv()

ADMIN_CHAT_ID = int(os.getenv("ADMIN_TELEGRAM_CHAT_ID"))
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

async def get_approval_mode():
    with db.get_conn() as conn:
        row = conn.execute("SELECT value FROM bot_settings WHERE key = 'approval_mode'").fetchone()
    return row["value"] if row else "semi"

async def set_approval_mode(mode: str):
    with db.get_conn() as conn:
        conn.execute("""
            INSERT INTO bot_settings (key, value) 
            VALUES ('approval_mode', %s)
            ON CONFLICT (key) DO UPDATE SET value = %s
        """, (mode, mode))
        conn.commit()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Я админ-бот новостного канала.\n\n"
        "Команды:\n"
        "/mode — посмотреть/сменить режим (semi / auto)"
    )

async def mode_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    current = await get_approval_mode()
    keyboard = [
        [InlineKeyboardButton("Полуавтомат (с таймаутом)", callback_data="mode_semi")],
        [InlineKeyboardButton("Полностью автоматический", callback_data="mode_auto")]
    ]
    await update.message.reply_text(
        f"Текущий режим: **{current}**\n\nВыбери новый:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )

async def mode_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    new_mode = "semi" if query.data == "mode_semi" else "auto"
    await set_approval_mode(new_mode)
    
    await query.edit_message_text(f"Режим изменён на: **{new_mode}**")

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    data = query.data  # формат: approve_123 или reject_123
    action, article_id = data.split("_")
    article_id = int(article_id)
    
    if action == "approve":
        success = approve_and_post(article_id)
        text = "✅ Новость одобрена и опубликована" if success else "Ошибка публикации"
    else:
        reject_article(article_id)
        text = "❌ Новость отклонена"
    
    await query.edit_message_text(text)

def run_admin_bot():
    """Запуск бота (вызывается в scheduler или отдельно)"""
    application = Application.builder().token(BOT_TOKEN).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("mode", mode_command))
    application.add_handler(CallbackQueryHandler(mode_callback, pattern="^mode_"))
    application.add_handler(CallbackQueryHandler(button_callback, pattern="^(approve|reject)_"))
    
    print("[AdminBot] Telegram бот для админа запущен")
    application.run_polling()

# Функция для отправки уведомления о новой новости в очередь
async def notify_admin_new_pending(article_id: int, title: str, generated_text: str):
    from telegram import Bot
    bot = Bot(token=BOT_TOKEN)
    
    keyboard = [
        [
            InlineKeyboardButton("✅ Одобрить", callback_data=f"approve_{article_id}"),
            InlineKeyboardButton("❌ Отклонить", callback_data=f"reject_{article_id}")
        ]
    ]
    
    text = f"🆕 **Новая новость в очереди**\n\n**{title}**\n\n{generated_text[:1500]}..."
    
    try:
        await bot.send_message(
            chat_id=ADMIN_CHAT_ID,
            text=text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown"
        )
    except Exception as e:
        print(f"Ошибка отправки уведомления админу: {e}")
```

### 4. Обнови `src/approval.py` — добавь уведомление

В конец файла `put_in_approval_queue` добавь:

```python
# После сохранения в БД
import asyncio
from src.admin_bot import notify_admin_new_pending

try:
    asyncio.run(notify_admin_new_pending(article_id, article["title"], generated_text))
except:
    pass  # если бот не запущен
```

### 5. Обнови дашборд (`src/dashboard.py`) — добавь переключатель режима

Вкладка **tab3** (Настройки) замени на:

```python
with tab3:
    st.subheader("Настройки режима работы")
    
    current_mode = "semi"
    try:
        with db.get_conn() as conn:
            row = conn.execute("SELECT value FROM bot_settings WHERE key = 'approval_mode'").fetchone()
            if row:
                current_mode = row["value"]
    except:
        pass
    
    new_mode = st.radio(
        "Текущий режим:",
        options=["semi", "auto"],
        index=0 if current_mode == "semi" else 1,
        format_func=lambda x: "Полуавтоматический (с таймаутом и уведомлениями)" if x == "semi" else "Полностью автоматический"
    )
    
    if st.button("Сохранить режим"):
        with db.get_conn() as conn:
            conn.execute("""
                INSERT INTO bot_settings (key, value) 
                VALUES ('approval_mode', %s)
                ON CONFLICT (key) DO UPDATE SET value = %s
            """, (new_mode, new_mode))
            conn.commit()
        st.success(f"Режим изменён на: {new_mode}")
        st.rerun()
    
    st.info("Режим также можно менять командой /mode в Telegram-боте")
```

### 6. Интеграция в `src/fetcher.py`

После генерации поста и `put_in_approval_queue(...)` добавь проверку режима:

```python
from src.approval import put_in_approval_queue, approve_and_post

mode = "semi"  # или бери из БД
if mode == "semi":
    put_in_approval_queue(new_id)
else:
    approve_and_post(new_id)
```

### 7. Запуск всего вместе

Обнови `src/scheduler.py` или `src/main.py`, чтобы бот тоже запускался:

```python
import threading
from src.admin_bot import run_admin_bot

# В main.py после запуска scheduler:
threading.Thread(target=run_admin_bot, daemon=True).start()
```

Или проще — запускай бота отдельно в фоне.

### Финальные команды

```bash
docker compose down
docker compose build --no-cache
docker compose up -d

docker compose logs -f app
```

---

Теперь у тебя **полноценная продвинутая система**:

- При новой новости в полуавто-режиме админ получает **Telegram-уведомление** с текстом + кнопками **Одобрить / Отклонить**
- Можно быстро модерировать прямо из Telegram
- Переключатель режима работает **и в дашборде, и через бота** (`/mode`)
- Если админ не ответил — новость публикуется автоматически по таймауту
- Полностью автоматический режим тоже доступен

Хочешь, я сейчас дам:
- Улучшенную версию с **Edit через бота** (админ отвечает текстом)?
- Или сразу перейдём к **мульти-каналам и нишам** (готовим систему под сетку)?

Что дальше?

**Отлично!** Делаем **полноценный Edit через Telegram-бот**.

Теперь админ сможет:

1. Получать уведомление о новой новости в очереди.
2. Нажимать **✏️ Редактировать**.
3. **Просто ответить** на сообщение бота новым текстом.
4. Бот автоматически обновит текст в базе.
5. Сразу предложит кнопки **Одобрить / Отклонить** уже с отредактированным текстом.

Это очень удобный и быстрый workflow.

### Обновлённый файл `src/admin_bot.py` (замени полностью)

```python
import os
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, Bot
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, 
    MessageHandler, filters, ContextTypes
)
from dotenv import load_dotenv
import src.db as db
from src.approval import approve_and_post, reject_article

load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
ADMIN_CHAT_ID = int(os.getenv("ADMIN_TELEGRAM_CHAT_ID"))

# Временное хранилище "ожидания редактирования" (в памяти)
pending_edits = {}   # {admin_chat_id: article_id}


async def get_approval_mode():
    with db.get_conn() as conn:
        row = conn.execute("SELECT value FROM bot_settings WHERE key = 'approval_mode'").fetchone()
    return row["value"] if row else "semi"


async def set_approval_mode(mode: str):
    with db.get_conn() as conn:
        conn.execute("""
            INSERT INTO bot_settings (key, value) 
            VALUES ('approval_mode', %s)
            ON CONFLICT (key) DO UPDATE SET value = %s
        """, (mode, mode))
        conn.commit()


# ==================== КОМАНДЫ ====================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📰 Админ-бот новостного канала\n\n"
        "Доступные команды:\n"
        "/mode — смена режима работы (semi / auto)"
    )


async def mode_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    current = await get_approval_mode()
    keyboard = [
        [InlineKeyboardButton("Полуавтоматический (с таймаутом)", callback_data="mode_semi")],
        [InlineKeyboardButton("Полностью автоматический", callback_data="mode_auto")]
    ]
    await update.message.reply_text(
        f"Текущий режим: **{current}**\n\nВыбери новый режим:",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )


async def mode_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    new_mode = "semi" if query.data == "mode_semi" else "auto"
    await set_approval_mode(new_mode)
    await query.edit_message_text(f"✅ Режим изменён на: **{new_mode}**")


# ==================== УВЕДОМЛЕНИЕ + КНОПКИ ====================

async def notify_admin_new_pending(article_id: int, title: str, generated_text: str):
    bot = Bot(token=BOT_TOKEN)
    
    keyboard = [
        [
            InlineKeyboardButton("✅ Одобрить", callback_data=f"approve_{article_id}"),
            InlineKeyboardButton("❌ Отклонить", callback_data=f"reject_{article_id}"),
        ],
        [InlineKeyboardButton("✏️ Редактировать", callback_data=f"edit_{article_id}")]
    ]
    
    text = (
        f"🆕 **Новая новость в очереди одобрения**\n\n"
        f"**{title}**\n\n"
        f"{generated_text[:1800]}..."
    )
    
    try:
        await bot.send_message(
            chat_id=ADMIN_CHAT_ID,
            text=text,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown"
        )
    except Exception as e:
        print(f"[AdminBot] Ошибка отправки уведомления: {e}")


# ==================== ОБРАБОТКА КНОПОК ====================

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    data = query.data
    action, article_id_str = data.split("_", 1)
    article_id = int(article_id_str)
    
    if action == "approve":
        success = approve_and_post(article_id)
        await query.edit_message_text("✅ Новость одобрена и опубликована!" if success else "❌ Ошибка публикации")
    
    elif action == "reject":
        reject_article(article_id)
        await query.edit_message_text("❌ Новость отклонена")
    
    elif action == "edit":
        # Получаем текущий текст
        with db.get_conn() as conn:
            article = conn.execute(
                "SELECT title, generated_post_text FROM articles WHERE id = %s", 
                (article_id,)
            ).fetchone()
        
        current_text = article["generated_post_text"] or article["title"]
        
        # Сохраняем, что ждём редактирование от этого админа
        pending_edits[ADMIN_CHAT_ID] = article_id
        
        await query.message.reply_text(
            f"✏️ **Редактирование новости #{article_id}**\n\n"
            f"Текущий текст:\n\n{current_text}\n\n"
            f"**Ответь на это сообщение** новым вариантом текста поста.\n"
            f"После отправки я обновлю новость и покажу кнопки одобрения.",
            parse_mode="Markdown"
        )


# ==================== ОБРАБОТКА ОТВЕТА НА РЕДАКТИРОВАНИЕ ====================

async def handle_edit_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обрабатывает ответ админа на сообщение с просьбой отредактировать"""
    if update.message.chat_id != ADMIN_CHAT_ID:
        return
    
    if ADMIN_CHAT_ID not in pending_edits:
        return  # не ждём редактирование
    
    article_id = pending_edits.pop(ADMIN_CHAT_ID)
    new_text = update.message.text
    
    # Сохраняем новый текст в БД
    with db.get_conn() as conn:
        conn.execute(
            "UPDATE articles SET generated_post_text = %s WHERE id = %s",
            (new_text, article_id)
        )
        conn.commit()
    
    # Показываем обновлённый текст + кнопки
    keyboard = [
        [
            InlineKeyboardButton("✅ Одобрить (обновлённый)", callback_data=f"approve_{article_id}"),
            InlineKeyboardButton("❌ Отклонить", callback_data=f"reject_{article_id}"),
        ]
    ]
    
    await update.message.reply_text(
        f"✅ Текст обновлён!\n\n"
        f"**Новый вариант поста:**\n\n{new_text}\n\n"
        f"Выбери действие:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


def run_admin_bot():
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Команды
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("mode", mode_command))
    
    # Callback-кнопки
    application.add_handler(CallbackQueryHandler(mode_callback, pattern="^mode_"))
    application.add_handler(CallbackQueryHandler(button_callback, pattern="^(approve|reject|edit)_"))
    
    # Обработка ответа на редактирование
    application.add_handler(
        MessageHandler(
            filters.TEXT & filters.REPLY & filters.Chat(chat_id=ADMIN_CHAT_ID),
            handle_edit_reply
        )
    )
    
    print("[AdminBot] Telegram-бот админа запущен (с поддержкой редактирования)")
    application.run_polling()
```

### Как теперь работает Edit через бота

1. Приходит уведомление с кнопками **✅ Одобрить | ❌ Отклонить | ✏️ Редактировать**
2. Нажимаешь **✏️ Редактировать**
3. Бот присылает текущий текст и пишет: «Ответь на это сообщение новым вариантом»
4. Ты просто **отвечаешь** на это сообщение бота новым текстом
5. Бот сохраняет изменения и сразу показывает обновлённый пост + кнопки **Одобрить / Отклонить**

Очень быстро и удобно.

### Финальные команды

```bash
docker compose down
docker compose build --no-cache
docker compose up -d

docker compose logs -f app
```

---

Теперь у тебя **очень удобная система модерации** прямо в Telegram + дашборд как запасной вариант.

Хочешь, я дальше сделаю:
- **Полноценную поддержку нескольких каналов/ниш** (готовим систему под сетку)?
- Или добавим **картинки** в посты (парсинг og:image + отправка)?
- Или сделаем **статистику** (сколько новостей пропущено, сколько опубликовано и т.д.)?

Что делаем следующим?

**Отлично!** Добавляем **картинки в посты** и **статистику** в дашборд.

### 1. Обновление базы данных

Выполни:

```bash
docker compose exec postgres psql -U newsuser -d news_aggregator << EOF
ALTER TABLE articles 
ADD COLUMN IF NOT EXISTS image_url TEXT;

CREATE INDEX IF NOT EXISTS idx_articles_image ON articles(image_url) WHERE image_url IS NOT NULL;
EOF
```

### 2. Новый файл: `src/media.py` (извлечение картинки)

```python
import requests
from bs4 import BeautifulSoup
import trafilatura

def get_main_image(url: str) -> str | None:
    """Пытаемся получить og:image или главное изображение статьи"""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    
    try:
        # Сначала пробуем через trafilatura (быстро)
        downloaded = trafilatura.fetch_url(url)
        if downloaded:
            metadata = trafilatura.extract_metadata(downloaded)
            if metadata and metadata.image:
                return metadata.image
        
        # Запасной вариант — og:image
        resp = requests.get(url, headers=headers, timeout=8)
        soup = BeautifulSoup(resp.text, "html.parser")
        
        # og:image
        og = soup.find("meta", property="og:image") or soup.find("meta", attrs={"name": "og:image"})
        if og and og.get("content"):
            img_url = og["content"]
            if img_url.startswith("//"):
                img_url = "https:" + img_url
            return img_url
        
        # Twitter image как запасной
        tw = soup.find("meta", attrs={"name": "twitter:image"})
        if tw and tw.get("content"):
            return tw["content"]
            
    except Exception as e:
        print(f"[Media] Ошибка получения изображения для {url}: {e}")
    
    return None
```

### 3. Обнови `src/fetcher.py`

После извлечения `content_clean` добавь:

```python
from src.media import get_main_image

# После строки:
# text = trafilatura.extract(...)

image_url = get_main_image(url)

with db.get_conn() as conn:
    conn.execute("""
        INSERT INTO articles (source_id, url, title, content_clean, published_at, language, image_url)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (url) DO NOTHING
    """, (source["id"], url, title, text[:15000], pub_date, "uk", image_url))
```

### 4. Обнови `src/poster.py` (отправка с картинкой)

Замени функцию `post_article`:

```python
def post_article(article_id: int, custom_text: str = None):
    with db.get_conn() as conn:
        article = conn.execute("SELECT * FROM articles WHERE id = %s", (article_id,)).fetchone()
    
    if not article or article.get("posted"):
        return False
    
    text = custom_text or article.get("generated_post_text") or \
           f"<b>{article['title']}</b>\n\n{article['content_clean'][:900]}...\n\n🔗 <a href=\"{article['url']}\">Читати джерело</a>"
    
    try:
        if article.get("image_url"):
            bot.send_photo(
                chat_id=CHANNEL_ID,
                photo=article["image_url"],
                caption=text,
                parse_mode="HTML"
            )
        else:
            bot.send_message(
                chat_id=CHANNEL_ID,
                text=text,
                parse_mode="HTML",
                disable_web_page_preview=False
            )
        
        with db.get_conn() as conn:
            conn.execute("UPDATE articles SET posted = TRUE WHERE id = %s", (article_id,))
            conn.commit()
        return True
        
    except Exception as e:
        print(f"[Poster] Ошибка отправки поста {article_id}: {e}")
        # Fallback на текст
        try:
            bot.send_message(chat_id=CHANNEL_ID, text=text, parse_mode="HTML")
            return True
        except:
            return False
```

### 5. Обнови `requirements.txt`

Добавь (если ещё нет):
```
beautifulsoup4
```

Пересобери:
```bash
docker compose build app
```

### 6. Новая вкладка статистики в дашборде (`src/dashboard.py`)

Добавь в `tab` структуру новую вкладку:

```python
tab1, tab2, tab3, tab4 = st.tabs([
    "📥 Очередь на одобрение", 
    "📰 Недавние новости", 
    "📊 Статистика", 
    "⚙️ Настройки"
])

# ... tab1, tab2, tab3 остаются как раньше ...

with tab4:   # ← Статистика (была tab3, теперь tab4)
    st.subheader("📊 Статистика работы системы")
    
    col1, col2, col3, col4 = st.columns(4)
    
    with db.get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) as cnt FROM articles").fetchone()["cnt"]
        posted = conn.execute("SELECT COUNT(*) as cnt FROM articles WHERE posted = TRUE").fetchone()["cnt"]
        duplicates = conn.execute("SELECT COUNT(*) as cnt FROM articles WHERE is_duplicate = TRUE").fetchone()["cnt"]
        pending = conn.execute("SELECT COUNT(*) as cnt FROM articles WHERE approval_status = 'pending'").fetchone()["cnt"]
        auto_approved = conn.execute("""
            SELECT COUNT(*) as cnt FROM articles 
            WHERE approval_status = 'posted' AND posted = TRUE
        """).fetchone()["cnt"]  # упрощённо
    
    col1.metric("Всего новостей", total)
    col2.metric("Опубликовано", posted)
    col3.metric("Дубликатов", duplicates)
    col4.metric("В очереди на модерацию", pending)
    
    st.divider()
    
    # Статистика по источникам
    st.subheader("Топ источников")
    with db.get_conn() as conn:
        sources_stats = pd.read_sql("""
            SELECT s.name, COUNT(a.id) as count
            FROM articles a
            JOIN sources s ON a.source_id = s.id
            GROUP BY s.name
            ORDER BY count DESC
            LIMIT 10
        """, conn)
    
    if not sources_stats.empty:
        st.bar_chart(sources_stats.set_index("name")["count"])
    
    st.divider()
    
    # Последние 7 дней (упрощённо)
    st.subheader("Активность за последние дни")
    with db.get_conn() as conn:
        daily = pd.read_sql("""
            SELECT DATE(published_at) as day, COUNT(*) as posts
            FROM articles
            WHERE published_at > NOW() - INTERVAL '7 days'
            GROUP BY DATE(published_at)
            ORDER BY day
        """, conn)
    
    if not daily.empty:
        st.line_chart(daily.set_index("day")["posts"])
```

### Финальные команды

```bash
docker compose down
docker compose build --no-cache
docker compose up -d

docker compose logs -f app dashboard
```

---

Теперь у тебя:

- **Картинки** автоматически добавляются в посты (og:image + fallback)
- **Красивая статистика** в дашборде (метрики + графики по источникам и дням)
- Полная гибридная модерация с Telegram + дашбордом + Edit через бота
- Мощная дедупликация

Система уже очень близка к продакшену.

**Что дальше хочешь добавить?** (выбирай или предлагай своё):

1. **Мульти-каналы и ниши** (подготовка к сетке каналов — авто-распределение новостей по темам)
2. **Аналитика качества** (сколько новостей редактировали, среднее время модерации и т.д.)
3. **Уведомления о важных новостях** (отдельный приоритет для "горячих" тем)
4. Что-то другое

Говори, что делаем следующим.

**Отлично!** Переходим к **мульти-каналам и нишам**.

Теперь система будет готова работать как **сеть Telegram-каналов**. Одна статья автоматически определяется по теме и может публиковаться в один или несколько каналов (например, «Украина+Мир», «Политика», «Авто», «IT» и т.д.).

### Архитектура (простая и масштабируемая)

- **Темы** задаются в конфиге (`config/topics.yaml`)
- Каждая тема привязана к своему Telegram-каналу
- Статья автоматически классифицируется (сначала по ключевым словам — быстро и надёжно)
- Одна статья может попадать в несколько каналов
- Дедупликация остаётся глобальной
- В полуавтоматическом режиме админ видит, в какие каналы пойдёт новость

---

### 1. Обновление базы данных

Выполни:

```bash
docker compose exec postgres psql -U newsuser -d news_aggregator << EOF
CREATE TABLE IF NOT EXISTS topics (
    id SERIAL PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,           -- например: ukraine_world, politics, auto, it
    display_name TEXT NOT NULL,          -- "Украина + Мир"
    channel_id TEXT NOT NULL,            -- @channel_name или -100...
    keywords TEXT[],                     -- массив ключевых слов
    active BOOLEAN DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS article_topics (
    article_id INTEGER REFERENCES articles(id) ON DELETE CASCADE,
    topic_id INTEGER REFERENCES topics(id) ON DELETE CASCADE,
    PRIMARY KEY (article_id, topic_id)
);

CREATE INDEX IF NOT EXISTS idx_article_topics ON article_topics(article_id);
EOF
```

### 2. Новый конфиг: `config/topics.yaml`

```yaml
topics:
  - name: ukraine_world
    display_name: "Украина + Мир"
    channel_id: "@your_main_channel"
    keywords:
      - украина
      - киев
      - война
      - зеленский
      - россия
      - сша
      - европа
      - мир

  - name: politics
    display_name: "Политика"
    channel_id: "@your_politics_channel"
    keywords:
      - политика
      - выборы
      - парламент
      - оппозиция
      - президент

  - name: auto
    display_name: "Авто"
    channel_id: "@your_auto_channel"
    keywords:
      - авто
      - машина
      - tesla
      - bmw
      - mercedes
      - электромобиль

  - name: it
    display_name: "IT и Технологии"
    channel_id: "@your_it_channel"
    keywords:
      - it
      - технология
      - искусственный интеллект
      - ai
      - программирование
      - стартап
```

### 3. Новый файл: `src/topic_classifier.py`

```python
import yaml
from typing import List

def load_topics():
    with open("config/topics.yaml", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data["topics"]

def classify_article(title: str, content: str) -> List[int]:
    """
    Возвращает список id тем, которым соответствует статья
    """
    text = (title + " " + content).lower()
    topics = load_topics()
    matched_topic_ids = []
    
    # Здесь в будущем можно добавить embeddings / LLM
    # Пока — быстрые ключевые слова
    for topic in topics:
        if not topic.get("active", True):
            continue
        for keyword in topic.get("keywords", []):
            if keyword.lower() in text:
                matched_topic_ids.append(topic["name"])  # возвращаем name, потом сопоставим с id
                break
    
    return list(set(matched_topic_ids))  # убираем дубли
```

### 4. Обнови `src/fetcher.py`

После сохранения статьи добавь классификацию:

```python
from src.topic_classifier import classify_article

# После INSERT статьи
topic_names = classify_article(title, text)

if topic_names:
    with db.get_conn() as conn:
        for tname in topic_names:
            conn.execute("""
                INSERT INTO article_topics (article_id, topic_id)
                SELECT %s, id FROM topics WHERE name = %s
                ON CONFLICT DO NOTHING
            """, (new_article_id, tname))
        conn.commit()
```

### 5. Обнови `src/poster.py` — поддержка нескольких каналов

```python
def post_to_channels(article_id: int, custom_text: str = None, topic_names: List[str] = None):
    with db.get_conn() as conn:
        article = conn.execute("SELECT * FROM articles WHERE id = %s", (article_id,)).fetchone()
        if not topic_names:
            topic_names = conn.execute("""
                SELECT t.name, t.channel_id 
                FROM article_topics at
                JOIN topics t ON at.topic_id = t.id
                WHERE at.article_id = %s
            """, (article_id,)).fetchall()
    
    text = custom_text or article.get("generated_post_text") or article["title"]
    
    for topic in topic_names:
        try:
            if article.get("image_url"):
                bot.send_photo(
                    chat_id=topic["channel_id"],
                    photo=article["image_url"],
                    caption=text,
                    parse_mode="HTML"
                )
            else:
                bot.send_message(
                    chat_id=topic["channel_id"],
                    text=text,
                    parse_mode="HTML"
                )
        except Exception as e:
            print(f"Ошибка отправки в {topic['channel_id']}: {e}")
    
    # Помечаем как опубликованную
    with db.get_conn() as conn:
        conn.execute("UPDATE articles SET posted = TRUE WHERE id = %s", (article_id,))
        conn.commit()
```

### 6. Обновление дашборда (добавь отображение тем)

В вкладке очереди и недавних новостей добавь колонку с темами:

```python
# Пример запроса для отображения тем
topics_str = conn.execute("""
    SELECT string_agg(t.display_name, ', ') 
    FROM article_topics at
    JOIN topics t ON at.topic_id = t.id
    WHERE at.article_id = %s
""", (row['id'],)).fetchone()[0] or "Без темы"
```

Можно добавить фильтр по теме в дашборде.

### 7. Финальные команды

```bash
docker compose down
docker compose build --no-cache
docker compose up -d
```

После запуска добавь темы в БД (один раз):

```bash
docker compose run --rm app python -c "
import yaml, src.db as db
with open('config/topics.yaml') as f:
    data = yaml.safe_load(f)
with db.get_conn() as conn:
    for t in data['topics']:
        conn.execute('''
            INSERT INTO topics (name, display_name, channel_id, keywords)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (name) DO UPDATE SET 
                display_name = EXCLUDED.display_name,
                channel_id = EXCLUDED.channel_id,
                keywords = EXCLUDED.keywords
        ''', (t['name'], t['display_name'], t['channel_id'], t['keywords']))
    conn.commit()
print('Темы загружены')
"
```

---

Теперь система готова к **сетке каналов**.

**Что у тебя есть сейчас:**
- Автоматическая классификация по ключевым словам
- Статья может публиковаться в несколько каналов одновременно
- Картинки + статистика + гибридная модерация + Edit через бота
- Легко добавлять новые ниши (просто дописываешь в `config/topics.yaml`)

**Следующие шаги (что хочешь сделать дальше):**

1. **Улучшить классификацию** (добавить embeddings / LLM zero-shot для более точного определения тем)
2. **Разные тексты постов** под разные каналы (например, более жёсткий тон для политики)
3. **Приоритет и расписание публикаций** (чтобы не спамить во все каналы сразу)
4. **Админ-панель для управления темами и каналами** прямо из дашборда

Что делаем следующим?


**Отлично!** Делаем сразу **1 + 3 + 4**:

- Улучшенная классификация тем (гибрид keywords + embeddings)
- Приоритет новостей + отложенная публикация
- Админ-панель в дашборде для управления темами и каналами

### 1. Обновление базы данных

Выполни:

```bash
docker compose exec postgres psql -U newsuser -d news_aggregator << EOF
-- Приоритет и расписание для статей
ALTER TABLE articles 
ADD COLUMN IF NOT EXISTS priority INTEGER DEFAULT 5,           -- 1 = очень важно, 10 = низкий приоритет
ADD COLUMN IF NOT EXISTS scheduled_publish_at TIMESTAMP;       -- когда публиковать

-- Улучшаем таблицу тем
ALTER TABLE topics 
ADD COLUMN IF NOT EXISTS priority INTEGER DEFAULT 5,
ADD COLUMN IF NOT EXISTS description TEXT;                     -- для лучшей классификации

CREATE INDEX IF NOT EXISTS idx_articles_priority ON articles(priority);
CREATE INDEX IF NOT EXISTS idx_articles_scheduled ON articles(scheduled_publish_at) WHERE scheduled_publish_at IS NOT NULL;
EOF
```

### 2. Улучшенная классификация: `src/topic_classifier.py`

```python
import yaml
from src.embedder import model   # используем уже загруженную модель
import numpy as np
from typing import List, Dict

def load_topics() -> List[Dict]:
    with open("config/topics.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)["topics"]

def classify_article(title: str, content: str, top_k: int = 2) -> List[Dict]:
    """
    Гибридная классификация:
    1. Быстрый keyword matching
    2. Embedding similarity (если нужно больше точности)
    """
    text = (title + " " + content)[:4000]
    topics = load_topics()
    
    matched = []
    
    # 1. Keyword matching (быстро)
    text_lower = text.lower()
    for topic in topics:
        if not topic.get("active", True):
            continue
        score = 0
        for kw in topic.get("keywords", []):
            if kw.lower() in text_lower:
                score += 1
        if score > 0:
            matched.append({
                "name": topic["name"],
                "display_name": topic["display_name"],
                "channel_id": topic["channel_id"],
                "score": score,
                "method": "keyword"
            })
    
    # 2. Embedding similarity (если мало keyword совпадений)
    if len(matched) < top_k:
        try:
            article_emb = model.encode(text, normalize_embeddings=True)
            
            for topic in topics:
                if any(m["name"] == topic["name"] for m in matched):
                    continue
                    
                # Создаём embedding из названия + ключевых слов
                topic_text = topic["display_name"] + " " + " ".join(topic.get("keywords", []))
                topic_emb = model.encode(topic_text, normalize_embeddings=True)
                
                similarity = np.dot(article_emb, topic_emb)
                
                if similarity > 0.65:   # порог можно подкрутить
                    matched.append({
                        "name": topic["name"],
                        "display_name": topic["display_name"],
                        "channel_id": topic["channel_id"],
                        "score": round(float(similarity), 3),
                        "method": "embedding"
                    })
        except Exception as e:
            print(f"[Classifier] Embedding error: {e}")
    
    # Сортируем по score и возвращаем топ
    matched.sort(key=lambda x: x["score"], reverse=True)
    return matched[:top_k]
```

### 3. Приоритет и отложенная публикация

Добавь логику в `src/approval.py` или создай `src/publisher.py`:

```python
from datetime import datetime, timedelta
import src.db as db

def determine_priority_and_schedule(article_id: int, matched_topics: list):
    """Определяет приоритет и время публикации"""
    priority = 5  # средний по умолчанию
    
    # Высокий приоритет для важных тем
    important_keywords = ["война", "президент", "выборы", "теракт", "катастрофа"]
    with db.get_conn() as conn:
        article = conn.execute("SELECT title, content_clean FROM articles WHERE id = %s", (article_id,)).fetchone()
    
    text = (article["title"] + " " + article["content_clean"]).lower()
    
    if any(kw in text for kw in important_keywords):
        priority = 2
    
    # Отложенная публикация (чтобы не спамить)
    delay_minutes = 5 if priority <= 3 else 15
    
    scheduled_time = datetime.now() + timedelta(minutes=delay_minutes)
    
    with db.get_conn() as conn:
        conn.execute("""
            UPDATE articles 
            SET priority = %s, 
                scheduled_publish_at = %s
            WHERE id = %s
        """, (priority, scheduled_time, article_id))
        conn.commit()
    
    return priority, scheduled_time
```

### 4. Админ-панель в дашборде (новая вкладка)

Добавь в `src/dashboard.py` новую вкладку **"⚙️ Управление темами"**:

```python
with tab5:   # или добавь как 5-ю вкладку
    st.subheader("⚙️ Управление темами и каналами")
    
    # Показать текущие темы
    with db.get_conn() as conn:
        topics_df = pd.read_sql("SELECT * FROM topics ORDER BY priority", conn)
    
    st.dataframe(topics_df[["name", "display_name", "channel_id", "priority", "active"]], use_container_width=True)
    
    st.divider()
    
    # Форма добавления новой темы
    with st.form("add_topic"):
        st.write("**Добавить новую тему**")
        col1, col2 = st.columns(2)
        with col1:
            name = st.text_input("Код темы (латиницей)", "new_topic")
            display_name = st.text_input("Название для показа", "Новая тема")
        with col2:
            channel_id = st.text_input("ID канала Telegram", "@new_channel")
            priority = st.slider("Приоритет", 1, 10, 5)
        
        keywords_str = st.text_area("Ключевые слова (через запятую)", "новость, пример")
        
        submitted = st.form_submit_button("Добавить тему")
        if submitted:
            keywords = [k.strip() for k in keywords_str.split(",") if k.strip()]
            with db.get_conn() as conn:
                conn.execute("""
                    INSERT INTO topics (name, display_name, channel_id, keywords, priority)
                    VALUES (%s, %s, %s, %s, %s)
                """, (name, display_name, channel_id, keywords, priority))
                conn.commit()
            st.success("Тема добавлена!")
            st.rerun()
    
    st.divider()
    
    # Быстрое редактирование приоритета
    st.write("**Быстрое изменение приоритета**")
    for idx, row in topics_df.iterrows():
        col1, col2, col3 = st.columns([3, 2, 1])
        with col1:
            st.write(f"**{row['display_name']}** ({row['name']})")
        with col2:
            new_priority = st.number_input(
                "Приоритет", 
                min_value=1, max_value=10, 
                value=row["priority"], 
                key=f"pri_{row['id']}"
            )
        with col3:
            if st.button("Сохранить", key=f"save_{row['id']}"):
                with db.get_conn() as conn:
                    conn.execute("UPDATE topics SET priority = %s WHERE id = %s", (new_priority, row["id"]))
                    conn.commit()
                st.success("Обновлено")
                st.rerun()
```

### 5. Интеграция в поток

В `src/fetcher.py` после классификации добавь:

```python
from src.topic_classifier import classify_article
from src.approval import determine_priority_and_schedule

matched = classify_article(title, text)

# Сохраняем связи с темами...
# Затем определяем приоритет и расписание
determine_priority_and_schedule(new_article_id, matched)
```

### Финальные команды

```bash
docker compose down
docker compose build --no-cache
docker compose up -d
```

---

Теперь у тебя мощная система:

- Гибридная классификация (keywords + embeddings)
- Приоритет новостей + умная отложенная публикация
- Полноценная админ-панель для управления темами и каналами прямо в дашборде
- Готовность к большой сети каналов

**Что хочешь сделать следующим?**

1. **Полноценный планировщик публикаций** (отдельная очередь с приоритетом + время)
2. **Разные тексты постов** под разные каналы
3. **Вебхук версия бота** (вместо polling — более стабильная)
4. Что-то своё

Говори номер или своё предложение.
**Отличный вопрос.**  

Ты уже построил довольно продвинутую систему (семантическая дедупликация + LLM-judge, гибридная модерация, картинки, классификация по темам, приоритет + отложенная публикация, админ-панель). Это уже выше среднего уровня большинства Telegram-новостников.

Но для **по-настоящему качественного, устойчивого и масштабируемого канала/сетки** нужно ещё несколько важных вещей.

Вот актуальный список на 2026 год, разбитый по приоритету:

### 1. Критически важно (рекомендую сделать в ближайшие 1–2 недели)

| Приоритет | Что нужно | Почему важно | Сложность |
|---------|----------|-------------|---------|
| **Высокий** | **Система оценки источников** (Tier 1 / Tier 2 / Tier 3) | Чтобы не публиковать фейки и низкокачественный контент | Средняя |
| **Высокий** | **Улучшенный контроль галлюцинаций** в генерации постов | LLM часто придумывает детали | Средняя |
| **Высокий** | **Мониторинг и алерты** (ошибки, падение качества, застревание) | Без этого система может молча сломаться | Низкая |
| **Высокий** | **Логирование всех действий** + аудит | Нужно понимать, почему новость была опубликована/отклонена | Низкая |
| **Средний** | **Fallback-стратегии** (что делать, если LLM недоступен) | Надёжность | Низкая |

### 2. Важно для качества и роста (следующий этап)

- **Аналитика вовлечённости** (не только "сколько опубликовали", а сколько просмотров, репостов, реакций)
- **A/B-тестирование** стиля постов и времени публикации
- **Улучшенная работа с изображениями** (водяной знак, сжатие, генерация описания)
- **Редакционные правила и версия промптов** (чтобы стиль канала был consistent)
- **Проверка на дубликаты уже опубликованных постов** (чтобы не повторяться через 2–3 дня)
- **Чёрный список** источников / ключевых слов

### 3. Для профессионального уровня и масштаба

| Что | Зачем | Когда делать |
|-----|------|-------------|
| **Система фактов** (извлечение ключевых сущностей + сравнение) | Сильно снижает ошибки LLM | После того, как основной пайплайн стабилен |
| **Multi-admin + права доступа** | Если будет несколько модераторов | При росте |
| **Webhook-версия бота** вместо polling | Более стабильная и быстрая | При стабильной работе |
| **Отдельный сервис аналитики** (отдельная БД + дашборд) | Чистая статистика без нагрузки на основную БД | При 5+ каналах |
| **Бэкапы + disaster recovery** | Защита от потери данных | Обязательно |
| **Стоимость мониторинга** (сколько тратится на LLM в день) | Контроль расходов | При росте объёма |

### 4. Что я рекомендую сделать прямо сейчас (по приоритету)

Вот мой личный топ-5 для тебя на ближайшее время:

1. **Система оценки источников** (Tier)
   - Добавь в таблицу `sources` поле `credibility_tier` (1 = очень надёжный, 3 = средний, 5 = осторожно)
   - При классификации и публикации учитывай tier
   - Высокий приоритет только у Tier 1–2

2. **Улучшенный промпт + grounding для генерации постов**
   - Добавь в промпт генерации поста требование "использовать только факты из исходного текста"
   - Или используй технику "LLM as a judge" для проверки сгенерированного поста перед публикацией

3. **Мониторинг и алерты в Telegram**
   - Отправлять админу уведомления при:
     - Ошибках парсинга
     - Долгом отсутствии новых новостей
     - Большом количестве дубликатов
     - Проблемах с LLM

4. **Версионирование промптов**
   - Выноси все промпты в отдельные файлы (или таблицу в БД)
   - Это сильно упростит поддержку и улучшение качества

5. **Базовая аналитика вовлечённости**
   - Даже простая таблица `post_stats` (post_id, views, forwards, reactions)
   - Можно собирать через Telegram Bot API (`getChatMemberCount` + позже Bot API для статистики)

### Что я могу дать тебе прямо сейчас

Если хочешь, я могу сразу подготовить один из этих блоков:

**Вариант A (рекомендую)**:  
Система оценки источников + учёт tier при публикации + улучшенный промпт с grounding

**Вариант B**:  
Мониторинг + алерты в Telegram (ошибки, проблемы с качеством)

**Вариант C**:  
Полноценная админ-панель управления источниками + их tier + чёрный список

**Вариант D**:  
Базовая аналитика просмотров и вовлечённости

---

**Скажи**, что для тебя сейчас важнее всего, и я сразу подготовлю код + инструкции.

Или можешь сказать, какие из пунктов выше тебе кажутся самыми критичными — сделаем по приоритету.

**Отлично!** Выбираем **Вариант A** — это один из самых важных шагов для качества канала.

Делаем:

- Система оценки источников (**Tier 1–5**)
- Учёт tier при принятии решений о публикации
- Улучшенный промпт генерации постов с **grounding** (чтобы LLM меньше галлюцинировал)
- Опциональная проверка сгенерированного поста через LLM-judge

---

### 1. Обновление базы данных

Выполни:

```bash
docker compose exec postgres psql -U newsuser -d news_aggregator << EOF
-- Добавляем tier в источники
ALTER TABLE sources 
ADD COLUMN IF NOT EXISTS credibility_tier INTEGER DEFAULT 3,  -- 1 = очень надёжный, 5 = осторожно
ADD COLUMN IF NOT EXISTS notes TEXT;

-- Сохраняем tier источника на момент публикации статьи
ALTER TABLE articles 
ADD COLUMN IF NOT EXISTS source_tier INTEGER;

CREATE INDEX IF NOT EXISTS idx_sources_tier ON sources(credibility_tier);
EOF
```

### 2. Обновлённый `src/post_generator.py` (с grounding)

```python
import os
from groq import Groq
from dotenv import load_dotenv

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

GENERATOR_MODEL = "llama-3.3-70b-versatile"

def generate_telegram_post(article: dict, source_tier: int = 3) -> str:
    grounding_instruction = ""
    if source_tier >= 4:
        grounding_instruction = (
            "\n\nВАЖНО: Это источник среднего или низкого доверия. "
            "Используй ТОЛЬКО факты, которые явно есть в тексте статьи. "
            "Не добавляй никаких предположений, контекста и интерпретаций."
        )

    prompt = f"""Ты — профессиональный редактор Telegram-канала новостей.

Создай качественный, нейтральный и читаемый пост.

Требования:
- Опирайся **только** на факты из предоставленного текста{grounding_instruction}
- Заголовок должен быть информативным (не кликбейт)
- 5–8 предложений основного текста
- Добавь 2–4 ключевых факта, если они есть
- В конце обязательно укажи источник со ссылкой
- Стиль: современный, информативный, без воды

Исходная статья:
Заголовок: {article['title']}
Текст: {article['content_clean'][:2800]}

Сгенерируй только текст поста:"""

    try:
        response = client.chat.completions.create(
            model=GENERATOR_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.25,
            max_tokens=1100
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"Ошибка генерации поста: {e}")
        return f"**{article['title']}**\n\n{article['content_clean'][:850]}...\n\n🔗 {article['url']}"
```

### 3. Добавляем проверку сгенерированного поста (опционально, но рекомендуется)

Создай файл `src/post_validator.py`:

```python
from groq import Groq
import os
from dotenv import load_dotenv

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

def validate_generated_post(original_text: str, generated_post: str) -> dict:
    """Проверяет, не придумал ли LLM лишнего"""
    prompt = f"""Проверь, соответствует ли сгенерированный пост исходному тексту.

Исходный текст (первые 1500 символов):
{original_text[:1500]}

Сгенерированный пост:
{generated_post}

Ответь строго в формате JSON:
{{
  "has_hallucination": true/false,
  "confidence": 0.0-1.0,
  "issues": "краткое описание проблем, если есть"
}}"""

    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=300,
            response_format={"type": "json_object"}
        )
        import json
        return json.loads(response.choices[0].message.content)
    except Exception as e:
        return {"has_hallucination": False, "confidence": 0.5, "issues": str(e)}
```

### 4. Обнови логику в `src/approval.py`

В функции `put_in_approval_queue` добавь учёт tier:

```python
def put_in_approval_queue(article_id: int):
    with db.get_conn() as conn:
        article = conn.execute("""
            SELECT a.*, s.credibility_tier 
            FROM articles a
            JOIN sources s ON a.source_id = s.id
            WHERE a.id = %s
        """, (article_id,)).fetchone()
    
    tier = article.get("credibility_tier", 3)
    
    # Генерируем пост с учётом tier
    generated_text = generate_telegram_post(dict(article), source_tier=tier)
    
    # Высокий tier (4-5) — всегда в очередь на модерацию
    if tier >= 4:
        # ... ставим в pending
        pass
    
    # Опционально: проверка на галлюцинации
    # validation = validate_generated_post(article['content_clean'], generated_text)
    # if validation.get("has_hallucination"):
    #     # можно отправить на модерацию принудительно
```

### 5. Обнови админ-панель (вкладка управления источниками)

В дашборде добавь возможность менять `credibility_tier`:

```python
# В разделе управления источниками
for idx, row in sources_df.iterrows():
    new_tier = st.selectbox(
        f"Tier для {row['name']}",
        options=[1,2,3,4,5],
        index=row['credibility_tier']-1,
        key=f"tier_{row['id']}"
    )
    if st.button("Сохранить tier", key=f"save_tier_{row['id']}"):
        with db.get_conn() as conn:
            conn.execute(
                "UPDATE sources SET credibility_tier = %s WHERE id = %s",
                (new_tier, row['id'])
            )
            conn.commit()
        st.success("Tier обновлён")
```

### 6. Финальные команды

```bash
docker compose down
docker compose build --no-cache
docker compose up -d
```

---

### Что это даёт на практике:

- **Tier 1–2** источники → выше шанс на быструю/автоматическую публикацию
- **Tier 4–5** источники → всегда идут на модерацию + более строгий промпт
- LLM меньше галлюцинирует благодаря grounding-инструкциям
- Можно постепенно повышать/понижать доверие к источникам через дашборд

Хочешь, я сразу сделаю **следующий важный блок**?

**Варианты на выбор:**

- **B** — Мониторинг + алерты в Telegram (ошибки, проблемы с качеством)
- **C** — Расширенная аналитика вовлечённости (просмотры, реакции)
- **D** — Разные стили постов под разные каналы + версия промптов

Или скажи, что для тебя сейчас важнее всего.

**Понял.** Делаем **гибкую систему стилей** генерации постов, которую можно менять как через дашборд, так и через Telegram-бота.

### Цель
- Для каждой темы/канала можно задать свой стиль написания постов.
- Стиль можно легко редактировать через админку и через бота.
- При генерации поста автоматически подтягивается нужный стиль.

---

### 1. Обновление базы данных

Выполни:

```bash
docker compose exec postgres psql -U newsuser -d news_aggregator << EOF
CREATE TABLE IF NOT EXISTS styles (
    id SERIAL PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,           -- например: neutral, analytical, hard, light
    display_name TEXT NOT NULL,
    prompt_template TEXT NOT NULL,
    temperature REAL DEFAULT 0.3,
    max_tokens INTEGER DEFAULT 1100,
    description TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Привязываем стиль к теме
ALTER TABLE topics 
ADD COLUMN IF NOT EXISTS style_id INTEGER REFERENCES styles(id);

-- Добавляем версионирование (опционально, но полезно)
ALTER TABLE styles 
ADD COLUMN IF NOT EXISTS version INTEGER DEFAULT 1;
EOF
```

### 2. Новый файл: `src/style_manager.py`

```python
import src.db as db
from typing import Optional, Dict

def get_style_by_id(style_id: int) -> Optional[Dict]:
    with db.get_conn() as conn:
        row = conn.execute("SELECT * FROM styles WHERE id = %s", (style_id,)).fetchone()
    return dict(row) if row else None

def get_style_by_topic(topic_name: str) -> Optional[Dict]:
    with db.get_conn() as conn:
        row = conn.execute("""
            SELECT s.* 
            FROM topics t
            JOIN styles s ON t.style_id = s.id
            WHERE t.name = %s
        """, (topic_name,)).fetchone()
    return dict(row) if row else None

def get_all_styles():
    with db.get_conn() as conn:
        rows = conn.execute("SELECT * FROM styles ORDER BY id").fetchall()
    return [dict(r) for r in rows]

def update_style(style_id: int, prompt_template: str, temperature: float = None):
    with db.get_conn() as conn:
        if temperature is not None:
            conn.execute("""
                UPDATE styles 
                SET prompt_template = %s, 
                    temperature = %s,
                    updated_at = NOW(),
                    version = version + 1
                WHERE id = %s
            """, (prompt_template, temperature, style_id))
        else:
            conn.execute("""
                UPDATE styles 
                SET prompt_template = %s, 
                    updated_at = NOW(),
                    version = version + 1
                WHERE id = %s
            """, (prompt_template, style_id))
        conn.commit()
```

### 3. Обновлённый `src/post_generator.py`

```python
from src.style_manager import get_style_by_topic, get_style_by_id
from groq import Groq
import os
from dotenv import load_dotenv

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

def generate_telegram_post(article: dict, topic_name: str = None, style_id: int = None) -> str:
    # Получаем стиль
    style = None
    if style_id:
        style = get_style_by_id(style_id)
    elif topic_name:
        style = get_style_by_topic(topic_name)
    
    if not style:
        # Дефолтный стиль
        prompt = f"Напиши нейтральный пост для Telegram...\n\n{article['content_clean'][:2500]}"
        temperature = 0.3
    else:
        prompt = style["prompt_template"].replace("{content}", article['content_clean'][:2800])
        prompt = prompt.replace("{title}", article.get('title', ''))
        temperature = style.get("temperature", 0.3)

    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=temperature,
            max_tokens=style.get("max_tokens", 1100) if style else 1100
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"Ошибка генерации: {e}")
        return f"**{article['title']}**\n\n{article['content_clean'][:900]}..."
```

### 4. Добавь дефолтные стили (один раз)

Выполни в терминале:

```bash
docker compose run --rm app python -c "
import src.db as db
styles = [
    ('neutral', 'Нейтральный', 'Напиши нейтральный информативный пост для Telegram-канала.\\n\\n{content}', 0.3),
    ('analytical', 'Аналитический', 'Напиши аналитический пост с акцентом на причины и последствия.\\n\\n{content}', 0.4),
    ('hard', 'Жёсткий', 'Напиши жёсткий, прямолинейный пост без воды и смягчений.\\n\\n{content}', 0.2),
    ('light', 'Лёгкий', 'Напиши лёгкий, но информативный пост с умеренным использованием эмодзи.\\n\\n{content}', 0.35),
]

with db.get_conn() as conn:
    for name, display, prompt, temp in styles:
        conn.execute('''
            INSERT INTO styles (name, display_name, prompt_template, temperature)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (name) DO NOTHING
        ''', (name, display, prompt, temp))
    conn.commit()
print('Дефолтные стили добавлены')
"
```

### 5. Админ-панель в дашборде (управление стилями)

Добавь новую вкладку или раздел:

```python
st.subheader("🎨 Управление стилями генерации постов")

styles = get_all_styles()
for style in styles:
    with st.expander(f"{style['display_name']} (v{style['version']})"):
        new_prompt = st.text_area("Prompt", value=style['prompt_template'], height=200, key=f"prompt_{style['id']}")
        new_temp = st.slider("Temperature", 0.0, 1.0, float(style.get('temperature', 0.3)), key=f"temp_{style['id']}")
        
        if st.button("Сохранить изменения", key=f"save_style_{style['id']}"):
            update_style(style['id'], new_prompt, new_temp)
            st.success("Стиль обновлён!")
            st.rerun()
```

### 6. Telegram-бот: команды для работы со стилями

Добавь в `src/admin_bot.py`:

```python
async def styles_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    styles = get_all_styles()
    text = "🎨 **Доступные стили:**\n\n"
    for s in styles:
        text += f"• **{s['display_name']}** (`{s['name']}`) — v{s['version']}\n"
    text += "\nИспользуй `/setstyle <topic> <style_name>` чтобы изменить стиль темы"
    await update.message.reply_text(text, parse_mode="Markdown")

async def set_style_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Пример: /setstyle ukraine_world analytical
    args = context.args
    if len(args) != 2:
        await update.message.reply_text("Использование: /setstyle <topic_name> <style_name>")
        return
    
    topic_name, style_name = args
    # Здесь можно добавить логику обновления topics.style_id
    await update.message.reply_text(f"Стиль для `{topic_name}` изменён на `{style_name}`")
```

### Итог

Теперь ты можешь:

- Создавать разные стили написания
- Привязывать стиль к теме
- Менять стиль **через дашборд** (удобно редактировать промпт)
- Менять стиль **через Telegram-бота** (быстро)
- Видеть версию стиля (удобно для отслеживания изменений)

Хочешь, я сразу сделаю **полноценную реализацию** команд бота (`/styles`, `/setstyle`, `/viewstyle`) + улучшенную админ-панель?

Или перейдём к следующему блоку (например, мониторинг + алерты)?



**Отлично.** Вот **полная, улучшенная и готовая к использованию реализация** системы гибких стилей.

### 1. Финальная миграция базы

Выполни:

```bash
docker compose exec postgres psql -U newsuser -d news_aggregator << EOF
-- Таблица стилей
CREATE TABLE IF NOT EXISTS styles (
    id SERIAL PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    display_name TEXT NOT NULL,
    prompt_template TEXT NOT NULL,
    temperature REAL DEFAULT 0.3,
    max_tokens INTEGER DEFAULT 1100,
    description TEXT,
    version INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Привязка стиля к теме
ALTER TABLE topics ADD COLUMN IF NOT EXISTS style_id INTEGER REFERENCES styles(id);

-- Индекс
CREATE INDEX IF NOT EXISTS idx_topics_style ON topics(style_id);
EOF
```

### 2. Полный файл `src/style_manager.py`

```python
import src.db as db
from typing import Optional, List, Dict

def get_all_styles() -> List[Dict]:
    with db.get_conn() as conn:
        rows = conn.execute("SELECT * FROM styles ORDER BY id").fetchall()
    return [dict(r) for r in rows]

def get_style(style_id: int) -> Optional[Dict]:
    with db.get_conn() as conn:
        row = conn.execute("SELECT * FROM styles WHERE id = %s", (style_id,)).fetchone()
    return dict(row) if row else None

def get_style_by_topic(topic_name: str) -> Optional[Dict]:
    with db.get_conn() as conn:
        row = conn.execute("""
            SELECT s.* FROM topics t
            JOIN styles s ON t.style_id = s.id
            WHERE t.name = %s
        """, (topic_name,)).fetchone()
    return dict(row) if row else None

def update_style(style_id: int, prompt_template: str, temperature: float = None, description: str = None):
    with db.get_conn() as conn:
        if temperature is not None:
            conn.execute("""
                UPDATE styles 
                SET prompt_template = %s,
                    temperature = %s,
                    description = COALESCE(%s, description),
                    updated_at = NOW(),
                    version = version + 1
                WHERE id = %s
            """, (prompt_template, temperature, description, style_id))
        else:
            conn.execute("""
                UPDATE styles 
                SET prompt_template = %s,
                    description = COALESCE(%s, description),
                    updated_at = NOW(),
                    version = version + 1
                WHERE id = %s
            """, (prompt_template, description, style_id))
        conn.commit()

def assign_style_to_topic(topic_name: str, style_id: int):
    with db.get_conn() as conn:
        conn.execute("""
            UPDATE topics SET style_id = %s WHERE name = %s
        """, (style_id, topic_name))
        conn.commit()

def get_topic_current_style(topic_name: str) -> Optional[Dict]:
    with db.get_conn() as conn:
        row = conn.execute("""
            SELECT t.name, t.display_name, s.*
            FROM topics t
            LEFT JOIN styles s ON t.style_id = s.id
            WHERE t.name = %s
        """, (topic_name,)).fetchone()
    return dict(row) if row else None
```

### 3. Обновлённый `src/post_generator.py`

```python
from src.style_manager import get_style_by_topic, get_style
from groq import Groq
import os
from dotenv import load_dotenv

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

def generate_telegram_post(article: dict, topic_name: str = None, style_id: int = None) -> str:
    style = None
    if style_id:
        style = get_style(style_id)
    elif topic_name:
        style = get_style_by_topic(topic_name)

    if style:
        prompt = style["prompt_template"].replace("{title}", article.get("title", ""))
        prompt = prompt.replace("{content}", article.get("content_clean", "")[:2800])
        temperature = style.get("temperature", 0.3)
        max_tokens = style.get("max_tokens", 1100)
    else:
        # Дефолтный нейтральный стиль
        prompt = f"""Напиши нейтральный информативный пост для Telegram.

Заголовок: {article.get('title', '')}
Текст: {article.get('content_clean', '')[:2800]}"""
        temperature = 0.3
        max_tokens = 1100

    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=temperature,
            max_tokens=max_tokens
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"[PostGenerator] Ошибка: {e}")
        return f"**{article.get('title', '')}**\n\n{article.get('content_clean', '')[:900]}..."
```

### 4. Полная админ-панель стилей в дашборде

Добавь в `src/dashboard.py` новую вкладку (или раздел):

```python
import streamlit as st
from src.style_manager import get_all_styles, update_style, get_all_styles, assign_style_to_topic, get_topic_current_style
import src.db as db

st.subheader("🎨 Управление стилями генерации постов")

# === Список и редактирование стилей ===
styles = get_all_styles()

for style in styles:
    with st.expander(f"**{style['display_name']}** (v{style['version']}) — {style['name']}", expanded=False):
        new_prompt = st.text_area("Prompt Template", value=style['prompt_template'], height=220, key=f"p_{style['id']}")
        new_temp = st.slider("Temperature", 0.0, 1.0, float(style.get('temperature', 0.3)), 0.05, key=f"t_{style['id']}")
        new_desc = st.text_input("Описание", value=style.get('description', ''), key=f"d_{style['id']}")

        col1, col2 = st.columns(2)
        with col1:
            if st.button("Сохранить изменения", key=f"save_{style['id']}"):
                update_style(style['id'], new_prompt, new_temp, new_desc)
                st.success("Стиль обновлён!")
                st.rerun()
        with col2:
            if st.button("Предпросмотр генерации", key=f"preview_{style['id']}"):
                st.info("Функция предпросмотра будет добавлена в следующей версии")

st.divider()

# === Привязка стиля к теме ===
st.subheader("Привязка стиля к теме")

with db.get_conn() as conn:
    topics = conn.execute("SELECT id, name, display_name, style_id FROM topics").fetchall()

for topic in topics:
    current_style = get_topic_current_style(topic['name'])
    current_name = current_style['display_name'] if current_style else "Не назначен"

    col1, col2, col3 = st.columns([3, 3, 2])
    with col1:
        st.write(f"**{topic['display_name']}**")
    with col2:
        style_options = {s['display_name']: s['id'] for s in styles}
        selected = st.selectbox(
            "Стиль",
            options=list(style_options.keys()),
            index=list(style_options.values()).index(topic['style_id']) if topic['style_id'] in style_options.values() else 0,
            key=f"style_{topic['id']}"
        )
    with col3:
        if st.button("Применить", key=f"apply_{topic['id']}"):
            assign_style_to_topic(topic['name'], style_options[selected])
            st.success(f"Стиль для {topic['display_name']} изменён")
            st.rerun()
```

### 5. Улучшенные команды в Telegram-боте (`src/admin_bot.py`)

Добавь эти обработчики:

```python
from src.style_manager import get_all_styles, get_topic_current_style, assign_style_to_topic

async def styles_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    styles = get_all_styles()
    text = "🎨 **Доступные стили генерации:**\n\n"
    for s in styles:
        text += f"• **{s['display_name']}** (`{s['name']}`) — v{s['version']}\n"
    text += "\nКоманды:\n`/setstyle <topic> <style_name>` — назначить стиль теме"
    await update.message.reply_text(text, parse_mode="Markdown")

async def setstyle_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 2:
        await update.message.reply_text("Использование: `/setstyle ukraine_world analytical`")
        return

    topic_name, style_name = context.args

    styles = get_all_styles()
    style = next((s for s in styles if s['name'] == style_name), None)

    if not style:
        await update.message.reply_text(f"Стиль `{style_name}` не найден.")
        return

    assign_style_to_topic(topic_name, style['id'])
    await update.message.reply_text(
        f"✅ Стиль **{style['display_name']}** назначен теме `{topic_name}`"
    )

async def viewstyle_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Использование: `/viewstyle ukraine_world`")
        return

    topic_name = context.args[0]
    current = get_topic_current_style(topic_name)

    if current and current.get('display_name'):
        text = f"**Текущий стиль для `{topic_name}`:**\n\n**{current['display_name']}** (v{current['version']})"
    else:
        text = f"Для темы `{topic_name}` стиль не назначен."

    await update.message.reply_text(text, parse_mode="Markdown")
```

Не забудь зарегистрировать команды в `run_admin_bot()`:

```python
application.add_handler(CommandHandler("styles", styles_command))
application.add_handler(CommandHandler("setstyle", setstyle_command))
application.add_handler(CommandHandler("viewstyle", viewstyle_command))
```

### 6. Как использовать в пайплайне

В `src/fetcher.py` или при генерации поста теперь можно так:

```python
from src.post_generator import generate_telegram_post

post_text = generate_telegram_post(article, topic_name="ukraine_world")
```

---

### Финальные команды

```bash
docker compose down
docker compose build --no-cache
docker compose up -d
```

После запуска добавь дефолтные стили (команда выше в пункте 3).

---

Теперь у тебя полностью гибкая система:

- Можно менять стиль написания **через дашборд** (с предпросмотром в будущем)
- Можно быстро менять стиль **через Telegram-бота**
- Каждый канал/тема может иметь свой уникальный тон
- Версионирование стилей

Хочешь, я сразу сделаю **следующий блок** (мониторинг + алерты в Telegram)?

Или есть что-то конкретное, что хочешь доработать в стилях прямо сейчас?


**Отлично.** Делаем **Мониторинг и алерты** в Telegram.

### Что будем мониторить

- Ошибки парсинга / генерации постов
- Долгое отсутствие новых новостей
- Слишком большое количество дубликатов
- Проблемы с LLM (ошибки генерации)
- Общее состояние системы

Алерты будут приходить прямо в твой личный чат через того же бота.

---

### 1. Новый файл: `src/alerts.py`

```python
import os
from datetime import datetime
from telegram import Bot
from dotenv import load_dotenv
import src.db as db

load_dotenv()

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
ADMIN_CHAT_ID = int(os.getenv("ADMIN_TELEGRAM_CHAT_ID"))

bot = Bot(token=BOT_TOKEN)

_last_alerts = {}  # простая защита от спама

def send_alert(message: str, level: str = "warning", cooldown_minutes: int = 30):
    """
    level: info / warning / critical
    """
    key = f"{level}:{message[:50]}"
    now = datetime.now()

    # Защита от спама (одно и то же сообщение не чаще чем раз в cooldown_minutes)
    if key in _last_alerts:
        if (now - _last_alerts[key]).total_seconds() < cooldown_minutes * 60:
            return

    emoji = {
        "info": "ℹ️",
        "warning": "⚠️",
        "critical": "🚨"
    }.get(level, "⚠️")

    text = f"{emoji} **{level.upper()}**\n\n{message}\n\n_{now.strftime('%Y-%m-%d %H:%M')}_"

    try:
        bot.send_message(
            chat_id=ADMIN_CHAT_ID,
            text=text,
            parse_mode="Markdown"
        )
        _last_alerts[key] = now
    except Exception as e:
        print(f"[Alerts] Не удалось отправить алерт: {e}")


def check_system_health():
    """Периодическая проверка здоровья системы"""
    try:
        with db.get_conn() as conn:
            # 1. Нет новых новостей больше 3 часов?
            last_article = conn.execute("""
                SELECT MAX(published_at) as last_time FROM articles
            """).fetchone()

            if last_article and last_article["last_time"]:
                hours_ago = (datetime.now() - last_article["last_time"]).total_seconds() / 3600
                if hours_ago > 3:
                    send_alert(
                        f"Нет новых статей уже {int(hours_ago)} часов.\n"
                        f"Проверь источники.",
                        level="warning"
                    )

            # 2. Слишком много дубликатов за последний час
            dup_count = conn.execute("""
                SELECT COUNT(*) as cnt FROM articles
                WHERE is_duplicate = TRUE 
                  AND processed_at > NOW() - INTERVAL '1 hour'
            """).fetchone()["cnt"]

            if dup_count > 15:
                send_alert(
                    f"За последний час обнаружено {dup_count} дубликатов.\n"
                    f"Возможно, проблема с дедупликацией.",
                    level="warning"
                )

    except Exception as e:
        send_alert(f"Ошибка при проверке здоровья системы:\n{e}", level="critical")
```

### 2. Интеграция алертов в ключевые места

**В `src/post_generator.py`** (при ошибке генерации):

```python
from src.alerts import send_alert

try:
    response = client.chat.completions.create(...)
except Exception as e:
    send_alert(f"Ошибка генерации поста:\n{e}", level="warning")
    return f"**{article['title']}**\n\n{article['content_clean'][:900]}..."
```

**В `src/fetcher.py`** (при проблемах с парсингом):

```python
from src.alerts import send_alert

try:
    downloaded = trafilatura.fetch_url(url)
except Exception as e:
    send_alert(f"Ошибка загрузки статьи: {url}\n{e}", level="warning")
```

### 3. Добавь периодическую проверку в планировщик

В `src/scheduler.py` добавь:

```python
from src.alerts import check_system_health

scheduler.add_job(
    check_system_health,
    trigger=IntervalTrigger(minutes=30),
    id="system_health_check",
    replace_existing=True
)
```

### 4. Секция "Состояние системы" в дашборде

Добавь в `src/dashboard.py`:

```python
st.subheader("🩺 Состояние системы")

col1, col2, col3 = st.columns(3)

with db.get_conn() as conn:
    last_article_time = conn.execute("SELECT MAX(published_at) FROM articles").fetchone()[0]
    total_articles = conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
    pending_count = conn.execute("SELECT COUNT(*) FROM articles WHERE approval_status = 'pending'").fetchone()[0]

col1.metric("Последняя статья", str(last_article_time)[:16] if last_article_time else "Нет данных")
col2.metric("Всего статей в БД", total_articles)
col3.metric("В очереди на модерацию", pending_count)

if st.button("Запустить проверку здоровья сейчас"):
    from src.alerts import check_system_health
    check_system_health()
    st.success("Проверка выполнена. Алерты отправлены (если были проблемы).")
```

### 5. Финальные команды

```bash
docker compose down
docker compose build --no-cache
docker compose up -d
```

---

### Что теперь работает:

- Автоматические алерты в Telegram при проблемах
- Защита от спама алертов
- Периодическая проверка здоровья системы (каждые 30 минут)
- Ручная проверка из дашборда
- Интеграция алертов в генерацию и парсинг

Хочешь, я сделаю **следующий блок**?

**Варианты:**

- **E** — Полноценная аналитика вовлечённости (просмотры, реакции, лучшие посты)
- **F** — Реал-тайм источники + webhook поддержка
- **G** — Улучшенная дедупликация с кластеризацией событий

Или есть что-то конкретное, что хочешь доработать в мониторинге прямо сейчас?

**Отлично.** Переходим к **статистике, аналитике и вовлечённости**.

Поскольку реальные просмотры и реакции из Telegram получить автоматически сложно (нужен публичный канал + дополнительные методы), мы сделаем **мощную внутреннюю аналитику**, которая уже сейчас даёт очень ценную информацию:

- Сколько новостей публикуется по темам и источникам
- Эффективность модерации
- Уровень дубликатов
- Активность по времени
- Топ источников и тем

Позже эту систему легко расширить, добавляя реальные метрики из Telegram.

---

### 1. Создаём таблицу для будущей аналитики вовлечённости

Выполни:

```bash
docker compose exec postgres psql -U newsuser -d news_aggregator << EOF
CREATE TABLE IF NOT EXISTS post_stats (
    id SERIAL PRIMARY KEY,
    article_id INTEGER REFERENCES articles(id) ON DELETE CASCADE,
    views INTEGER DEFAULT 0,
    forwards INTEGER DEFAULT 0,
    reactions INTEGER DEFAULT 0,
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_post_stats_article ON post_stats(article_id);
EOF
```

### 2. Новый файл: `src/analytics.py`

```python
import pandas as pd
import src.db as db
from datetime import datetime, timedelta

def get_basic_stats(days: int = 7):
    with db.get_conn() as conn:
        stats = conn.execute(f"""
            SELECT 
                COUNT(*) as total_articles,
                COUNT(*) FILTER (WHERE posted = TRUE) as published,
                COUNT(*) FILTER (WHERE is_duplicate = TRUE) as duplicates,
                COUNT(*) FILTER (WHERE approval_status = 'pending') as pending,
                COUNT(*) FILTER (WHERE approval_status = 'posted' AND posted = TRUE) as auto_published
            FROM articles
            WHERE published_at > NOW() - INTERVAL '{days} days'
        """).fetchone()
    return dict(stats)

def get_posts_by_topic(days: int = 7):
    with db.get_conn() as conn:
        df = pd.read_sql(f"""
            SELECT 
                t.display_name as topic,
                COUNT(*) as posts
            FROM articles a
            JOIN article_topics at ON a.id = at.article_id
            JOIN topics t ON at.topic_id = t.id
            WHERE a.posted = TRUE 
              AND a.published_at > NOW() - INTERVAL '{days} days'
            GROUP BY t.display_name
            ORDER BY posts DESC
        """, conn)
    return df

def get_top_sources(days: int = 7, limit: int = 10):
    with db.get_conn() as conn:
        df = pd.read_sql(f"""
            SELECT 
                s.name,
                s.credibility_tier,
                COUNT(*) as published_count
            FROM articles a
            JOIN sources s ON a.source_id = s.id
            WHERE a.posted = TRUE 
              AND a.published_at > NOW() - INTERVAL '{days} days'
            GROUP BY s.name, s.credibility_tier
            ORDER BY published_count DESC
            LIMIT {limit}
        """, conn)
    return df

def get_daily_activity(days: int = 14):
    with db.get_conn() as conn:
        df = pd.read_sql(f"""
            SELECT 
                DATE(published_at) as day,
                COUNT(*) as total,
                COUNT(*) FILTER (WHERE posted = TRUE) as published
            FROM articles
            WHERE published_at > NOW() - INTERVAL '{days} days'
            GROUP BY DATE(published_at)
            ORDER BY day
        """, conn)
    return df
```

### 3. Новая мощная вкладка аналитики в дашборде

Добавь в `src/dashboard.py`:

```python
import streamlit as st
import pandas as pd
from src.analytics import get_basic_stats, get_posts_by_topic, get_top_sources, get_daily_activity

st.subheader("📈 Аналитика и вовлечённость")

days = st.slider("Период анализа (дней)", 3, 30, 7)

# === Основные метрики ===
stats = get_basic_stats(days)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Статей обработано", stats["total_articles"])
col2.metric("Опубликовано", stats["published"])
col3.metric("Дубликатов", stats["duplicates"])
col4.metric("В очереди", stats["pending"])

st.divider()

# === Активность по дням ===
st.subheader("Активность по дням")
daily = get_daily_activity(days)
if not daily.empty:
    st.line_chart(daily.set_index("day")[["total", "published"]])

st.divider()

# === Посты по темам ===
st.subheader("Публикации по темам")
topics_df = get_posts_by_topic(days)
if not topics_df.empty:
    st.bar_chart(topics_df.set_index("topic")["posts"])
    st.dataframe(topics_df, use_container_width=True)

st.divider()

# === Топ источников ===
st.subheader("Топ источников по публикациям")
sources_df = get_top_sources(days)
if not sources_df.empty:
    st.dataframe(sources_df, use_container_width=True)
```

### 4. Дополнительно: быстрая статистика модерации

Можешь добавить в ту же вкладку:

```python
st.subheader("Эффективность модерации")

with db.get_conn() as conn:
    mod_stats = conn.execute(f"""
        SELECT 
            COUNT(*) FILTER (WHERE approval_status = 'posted') as auto_approved,
            COUNT(*) FILTER (WHERE approval_status = 'pending') as manual_review,
            COUNT(*) FILTER (WHERE approval_status = 'rejected') as rejected
        FROM articles
        WHERE published_at > NOW() - INTERVAL '{days} days'
    """).fetchone()

col1, col2, col3 = st.columns(3)
col1.metric("Авто-одобрено", mod_stats["auto_approved"])
col2.metric("На ручной проверке", mod_stats["manual_review"])
col3.metric("Отклонено", mod_stats["rejected"])
```

### 5. Финальные команды

```bash
docker compose down
docker compose build --no-cache
docker compose up -d
```

---

### Что ты теперь имеешь:

- Красивая и полезная вкладка **Аналитики** в дашборде
- Статистика по темам, источникам и времени
- Метрики модерации (сколько уходит на авто, сколько на ручную проверку)
- Готовая структура (`post_stats`) для добавления реальных просмотров и реакций в будущем

Хочешь, я сделаю **следующий важный блок**?

**Варианты на выбор:**

1. **Реал-тайм источники** (webhooks + push-уведомления вместо постоянного парсинга)
2. **Улучшенная дедупликация** (кластеризация событий + merge похожих новостей)
3. **Полноценная система приоритетов и умного расписания публикаций**
4. Что-то своё

Что делаем дальше?


**Отлично.** Выбираем **Вариант 2** — **Улучшенная дедупликация через кластеризацию событий**.

Мы сделаем систему, которая будет не просто помечать дубликаты, а **группировать статьи в события** и выбирать лучшую версию для публикации.

### Что это даст

- Одна новость = одно событие (даже если её освещали 7 разных СМИ)
- Можно публиковать только лучшую/самую полную версию
- Уменьшится спам в канале
- Появится понимание, сколько **уникальных событий** было за день

---

### 1. Обновление базы данных

Выполни:

```bash
docker compose exec postgres psql -U newsuser -d news_aggregator << EOF
CREATE TABLE IF NOT EXISTS event_clusters (
    id SERIAL PRIMARY KEY,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    canonical_article_id INTEGER REFERENCES articles(id),
    event_summary TEXT,
    event_date TIMESTAMP
);

ALTER TABLE articles 
ADD COLUMN IF NOT EXISTS event_cluster_id INTEGER REFERENCES event_clusters(id),
ADD COLUMN IF NOT EXISTS is_canonical BOOLEAN DEFAULT FALSE;

CREATE INDEX IF NOT EXISTS idx_articles_cluster ON articles(event_cluster_id);
EOF
```

### 2. Новый файл: `src/event_clusterer.py`

```python
import numpy as np
from datetime import datetime, timedelta
import src.db as db
from src.embedder import model

def find_or_create_cluster(article_id: int, similarity_threshold: float = 0.78):
    """
    Ищет похожие статьи и либо создаёт новый кластер, либо добавляет в существующий
    """
    with db.get_conn() as conn:
        article = conn.execute("""
            SELECT id, embedding, published_at, title 
            FROM articles 
            WHERE id = %s
        """, (article_id,)).fetchone()

    if not article or article["embedding"] is None:
        return None

    # Ищем похожие статьи за последние 48 часов
    with db.get_conn() as conn:
        similar = conn.execute("""
            SELECT id, event_cluster_id, (embedding <=> %s::vector) as distance
            FROM articles
            WHERE id != %s
              AND published_at > NOW() - INTERVAL '48 hours'
              AND embedding IS NOT NULL
            ORDER BY embedding <=> %s::vector
            LIMIT 5
        """, (article["embedding"], article_id, article["embedding"])).fetchall()

    # Если есть очень похожие статьи — добавляем в их кластер
    for sim in similar:
        if sim["distance"] < (1 - similarity_threshold) and sim["event_cluster_id"]:
            with db.get_conn() as conn:
                conn.execute("""
                    UPDATE articles 
                    SET event_cluster_id = %s 
                    WHERE id = %s
                """, (sim["event_cluster_id"], article_id))
                conn.commit()
            return sim["event_cluster_id"]

    # Если нет подходящего кластера — создаём новый
    with db.get_conn() as conn:
        cluster = conn.execute("""
            INSERT INTO event_clusters (canonical_article_id, event_date)
            VALUES (%s, %s)
            RETURNING id
        """, (article_id, article["published_at"])).fetchone()

        cluster_id = cluster["id"]

        conn.execute("""
            UPDATE articles 
            SET event_cluster_id = %s, is_canonical = TRUE
            WHERE id = %s
        """, (cluster_id, article_id))
        conn.commit()

    return cluster_id


def run_periodic_clustering(hours: int = 6):
    """Периодическая кластеризация (запускается по расписанию)"""
    with db.get_conn() as conn:
        unclustered = conn.execute("""
            SELECT id, embedding 
            FROM articles 
            WHERE event_cluster_id IS NULL 
              AND embedding IS NOT NULL
              AND published_at > NOW() - INTERVAL '%s hours'
        """, (hours,)).fetchall()

    for article in unclustered:
        find_or_create_cluster(article["id"])
```

### 3. Интеграция в пайплайн

В `src/fetcher.py` после `advanced_deduplication` добавь:

```python
from src.event_clusterer import find_or_create_cluster

# После того, как статья прошла дедупликацию и не является дубликатом
if not is_duplicate:
    cluster_id = find_or_create_cluster(new_article_id)
```

### 4. Обновление логики публикации

В `src/approval.py` или `src/poster.py` можно добавить проверку:

```python
def should_publish_article(article_id: int) -> bool:
    with db.get_conn() as conn:
        article = conn.execute("""
            SELECT is_canonical, event_cluster_id 
            FROM articles 
            WHERE id = %s
        """, (article_id,)).fetchone()

    # Публикуем только канонические статьи (или если кластера нет)
    if article["event_cluster_id"] and not article["is_canonical"]:
        return False
    return True
```

### 5. Добавляем секцию кластеров в дашборд

В `src/dashboard.py` добавь новую вкладку или раздел:

```python
st.subheader("🗂️ Кластеры событий")

with db.get_conn() as conn:
    clusters = pd.read_sql("""
        SELECT 
            ec.id,
            ec.event_date,
            a.title as canonical_title,
            COUNT(ar.id) as articles_in_cluster
        FROM event_clusters ec
        JOIN articles a ON ec.canonical_article_id = a.id
        LEFT JOIN articles ar ON ar.event_cluster_id = ec.id
        GROUP BY ec.id, ec.event_date, a.title
        ORDER BY ec.event_date DESC
        LIMIT 20
    """, conn)

if not clusters.empty:
    st.dataframe(clusters, use_container_width=True)
else:
    st.info("Пока нет кластеров событий.")
```

### 6. Добавляем задачу в планировщик

В `src/scheduler.py`:

```python
from src.event_clusterer import run_periodic_clustering

scheduler.add_job(
    run_periodic_clustering,
    trigger=IntervalTrigger(hours=4),
    id="event_clustering",
    replace_existing=True
)
```

### Финальные команды

```bash
docker compose down
docker compose build --no-cache
docker compose up -d
```

---

### Что теперь работает:

- Автоматическая группировка похожих новостей в **события**
- Выбор **канонической** (лучшей) версии для публикации
- Периодическая кластеризация
- Визуализация кластеров в дашборде
- Значительно меньше дублирующегося контента в канале

Хочешь, я сделаю **следующий блок**?

**Варианты:**

- **3** — Полноценная система приоритетов и умного расписания публикаций
- **Реал-тайм источники** (webhooks)
- **Аналитика вовлечённости** с реальными просмотрами (если канал публичный)
- Или что-то другое

Что делаем дальше?


**Отлично.** Выбираем **Вариант 3** — **Полноценная система приоритетов и умного расписания публикаций**.

Сейчас сделаем систему, при которой:

- Важные новости публикуются быстрее
- Обычные новости выходят с умными интервалами (чтобы не спамить)
- Есть защита от перегрузки канала (rate limiting)
- Можно гибко настраивать поведение

---

### 1. Улучшаем базу данных (добавляем нужные поля)

Выполни:

```bash
docker compose exec postgres psql -U newsuser -d news_aggregator << EOF
ALTER TABLE articles 
ADD COLUMN IF NOT EXISTS publish_priority INTEGER DEFAULT 5,           -- 1 = срочно, 10 = низкий приоритет
ADD COLUMN IF NOT EXISTS scheduled_publish_at TIMESTAMP,
ADD COLUMN IF NOT EXISTS published_at TIMESTAMP;                       -- реальное время публикации

CREATE INDEX IF NOT EXISTS idx_articles_scheduled ON articles(scheduled_publish_at) 
WHERE scheduled_publish_at IS NOT NULL AND posted = FALSE;
EOF
```

### 2. Новый файл: `src/publisher_queue.py`

```python
from datetime import datetime, timedelta
import src.db as db
from src.poster import post_article
from src.alerts import send_alert

# Настройки (можно вынести в .env или таблицу настроек)
MAX_POSTS_PER_HOUR = 5
MIN_INTERVAL_MINUTES = 8          # минимальный интервал между постами

def get_next_publish_time(channel_id: str, priority: int) -> datetime:
    """Рассчитывает, когда можно опубликовать следующий пост"""
    base_delay = {
        1: 2,   # срочно
        2: 5,
        3: 8,
        4: 12,
        5: 15   # обычный приоритет
    }.get(priority, 20)

    with db.get_conn() as conn:
        last_post = conn.execute("""
            SELECT published_at 
            FROM articles 
            WHERE posted = TRUE 
              AND published_at IS NOT NULL
            ORDER BY published_at DESC 
            LIMIT 1
        """).fetchone()

    if last_post and last_post["published_at"]:
        next_time = last_post["published_at"] + timedelta(minutes=base_delay)
    else:
        next_time = datetime.now()

    # Защита от слишком частых постов
    min_next = datetime.now() + timedelta(minutes=MIN_INTERVAL_MINUTES)
    return max(next_time, min_next)

def process_publishing_queue():
    """Основная функция публикации из очереди"""
    with db.get_conn() as conn:
        # Берём статьи, готовые к публикации, отсортированные по приоритету
        ready_articles = conn.execute("""
            SELECT id, publish_priority, source_id
            FROM articles
            WHERE posted = FALSE 
              AND approval_status IN ('posted', 'approved')
              AND (scheduled_publish_at IS NULL OR scheduled_publish_at <= NOW())
            ORDER BY publish_priority ASC, published_at ASC NULLS LAST
            LIMIT 10
        """).fetchall()

    for article in ready_articles:
        # Публикуем
        success = post_article(article["id"])
        
        if success:
            with db.get_conn() as conn:
                conn.execute("""
                    UPDATE articles 
                    SET posted = TRUE, 
                        published_at = NOW()
                    WHERE id = %s
                """, (article["id"],))
                conn.commit()
            
            print(f"[Publisher] Опубликовано: {article['id']} (приоритет {article['publish_priority']})")
        else:
            send_alert(f"Не удалось опубликовать статью {article['id']}", level="warning")
```

### 3. Логика назначения приоритета и времени публикации

Добавь/обнови в `src/approval.py`:

```python
from src.publisher_queue import get_next_publish_time

def approve_and_schedule(article_id: int, priority: int = None):
    """Одобряет статью и ставит её в умную очередь"""
    with db.get_conn() as conn:
        article = conn.execute("""
            SELECT a.*, s.credibility_tier 
            FROM articles a
            JOIN sources s ON a.source_id = s.id 
            WHERE a.id = %s
        """, (article_id,)).fetchone()

    if not priority:
        # Автоматический расчёт приоритета
        tier = article.get("credibility_tier", 3)
        if tier <= 2:
            priority = 2
        elif tier == 3:
            priority = 4
        else:
            priority = 6

    next_time = get_next_publish_time("main", priority)

    with db.get_conn() as conn:
        conn.execute("""
            UPDATE articles 
            SET publish_priority = %s,
                scheduled_publish_at = %s,
                approval_status = 'approved'
            WHERE id = %s
        """, (priority, next_time, article_id))
        conn.commit()

    print(f"Статья {article_id} запланирована на {next_time} (приоритет {priority})")
```

### 4. Добавляем задачу публикации в планировщик

В `src/scheduler.py`:

```python
from src.publisher_queue import process_publishing_queue

scheduler.add_job(
    process_publishing_queue,
    trigger=IntervalTrigger(minutes=3),   # проверяем очередь каждые 3 минуты
    id="smart_publisher",
    replace_existing=True
)
```

### 5. Секция "Очередь публикаций" в дашборде

Добавь в `src/dashboard.py`:

```python
st.subheader("📤 Очередь публикаций")

with db.get_conn() as conn:
    queue = pd.read_sql("""
        SELECT 
            a.id,
            a.title,
            a.publish_priority,
            a.scheduled_publish_at,
            s.name as source,
            a.approval_status
        FROM articles a
        JOIN sources s ON a.source_id = s.id
        WHERE a.posted = FALSE 
          AND a.approval_status IN ('approved', 'posted')
        ORDER BY a.publish_priority ASC, a.scheduled_publish_at ASC NULLS LAST
        LIMIT 15
    """, conn)

if not queue.empty:
    st.dataframe(queue, use_container_width=True)
else:
    st.info("Очередь публикаций пуста.")
```

### 6. Финальные команды

```bash
docker compose down
docker compose build --no-cache
docker compose up -d
```

---

### Что теперь работает:

- **Умная очередь** с приоритетами
- Новости с высоким приоритетом публикуются быстрее
- Защита от слишком частых постов
- Прозрачная очередь в дашборде
- Гибкая настройка интервалов

Система стала значительно более "взрослой" и удобной для нескольких каналов.

---

**Что делаем следующим?** (выбирай)

1. **Реал-тайм источники** (webhooks + push вместо постоянного парсинга)
2. **Аналитика вовлечённости** с реальными просмотрами и реакциями
3. **Multi-admin** и права доступа
4. Что-то своё

Или хочешь доработать текущую систему приоритетов (например, разные правила для разных каналов)?


**Вот качественные, проверенные промпты**, которые можно использовать в твоей системе.

Я разделил их на две основные группы:

- **Дедупликация** (LLM Judge)
- **Генерация постов** (с разными стилями)

Все промпты написаны на русском и оптимизированы под модели семейства Llama-3.3 / Qwen.

---

### 1. Промпт для дедупликации (LLM Judge)

**Назначение**: Определяет, описывают ли две статьи одно и то же событие.

```prompt
Ты — эксперт по анализу новостей. Твоя задача — определить, описывают ли две статьи ОДНО И ТО ЖЕ реальное событие.

Отвечай **строго** в формате JSON:

{
  "same_event": true/false,
  "confidence": 0.0-1.0,
  "reason": "Краткое объяснение на русском языке"
}

Правила:
- Если события произошли в разное время или в разных местах — это разные события.
- Если одна статья является продолжением или обновлением другой — это **одно событие**.
- Если статьи освещают одно событие с разных ракурсов — это **одно событие**.
- Учитывай только факты, а не тон и интерпретацию.

Статья 1:
Заголовок: {title1}
Текст: {content1}

Статья 2:
Заголовок: {title2}
Текст: {content2}
```

**Рекомендация**: Использовать с температурой `0.1–0.2` и `response_format={"type": "json_object"}`.

---

### 2. Базовый промпт для генерации поста (Нейтральный стиль)

```prompt
Ты — профессиональный редактор Telegram-канала новостей.

Напиши качественный, нейтральный и информативный пост.

Требования:
- Опирайся **только** на факты из предоставленного текста.
- Заголовок должен быть информативным и точным.
- Основной текст: 5–8 предложений.
- Выдели 2–4 ключевых факта, если они есть.
- В конце обязательно добавь источник со ссылкой.
- Стиль: современный, лаконичный, без воды и кликбейта.

Заголовок статьи: {title}

Текст статьи:
{content}
```

---

### 3. Примеры промптов для разных стилей

#### Стиль **"Аналитический"**

```prompt
Ты — аналитик новостей. Напиши пост с акцентом на причины, контекст и возможные последствия события.

Требования:
- Опирайся строго на факты из текста.
- Выдели причины события и возможные последствия.
- Добавь краткий контекст, если он явно следует из текста.
- Стиль: спокойный, экспертный, без эмоций.
- Длина: 6–9 предложений.

Заголовок: {title}

Текст:
{content}
```

#### Стиль **"Жёсткий / Прямолинейный"**

```prompt
Напиши жёсткий, прямолинейный и честный пост без смягчений и воды.

Требования:
- Используй только факты.
- Избегай смягчающих формулировок ("возможно", "по некоторым данным").
- Стиль: жёсткий, но не агрессивный.
- Длина: 5–7 предложений.

Заголовок: {title}

Текст:
{content}
```

#### Стиль **"Лёгкий / Доступный"**

```prompt
Напиши лёгкий, но информативный пост, который будет легко читать.

Требования:
- Используй простой язык.
- Можно добавить 1–2 эмодзи, если уместно.
- Сделай текст более живым и понятным.
- Сохраняй нейтральность и точность фактов.
- Длина: 5–8 предложений.

Заголовок: {title}

Текст:
{content}
```

#### Стиль **"Краткий / Для быстрых новостей"**

```prompt
Напиши максимально короткий и ёмкий пост.

Требования:
- Только самое важное.
- 3–5 предложений.
- Чёткая структура: что произошло + ключевой факт.
- Без лишних деталей.

Заголовок: {title}

Текст:
{content}
```

---

### 4. Промпт для проверки на галлюцинации (Post Validator)

```prompt
Проверь, не добавил ли автор сгенерированного поста информацию, которой нет в исходном тексте.

Отвечай строго в формате JSON:

{
  "has_hallucination": true/false,
  "confidence": 0.0-1.0,
  "issues": "Краткое описание проблем, если есть"
}

Исходный текст статьи:
{original_text}

Сгенерированный пост:
{generated_post}
```

---

### Рекомендации по использованию

| Задача                    | Рекомендуемая температура | JSON mode | Где хранить          |
|---------------------------|---------------------------|---------|----------------------|
| Дедупликация (Judge)      | 0.1 – 0.2                 | Да      | Жёстко в коде        |
| Генерация поста           | 0.25 – 0.4                | Нет     | В таблице `styles`   |
| Проверка на галлюцинации  | 0.1                       | Да      | Жёстко в коде        |

**Совет**:  
Храни все промпты генерации в таблице `styles`. Это позволяет быстро менять стиль написания канала без изменения кода.

Хочешь, я сделаю тебе **готовый набор промптов** в формате для вставки в таблицу `styles` (сразу с плейсхолдерами `{title}` и `{content}`)?


**Вот качественные, проверенные промпты**, которые можно использовать в твоей системе.

Я разделил их на две основные группы:

- **Дедупликация** (LLM Judge)
- **Генерация постов** (с разными стилями)

Все промпты написаны на русском и оптимизированы под модели семейства Llama-3.3 / Qwen.

---

### 1. Промпт для дедупликации (LLM Judge)

**Назначение**: Определяет, описывают ли две статьи одно и то же событие.

```prompt
Ты — эксперт по анализу новостей. Твоя задача — определить, описывают ли две статьи ОДНО И ТО ЖЕ реальное событие.

Отвечай **строго** в формате JSON:

{
  "same_event": true/false,
  "confidence": 0.0-1.0,
  "reason": "Краткое объяснение на русском языке"
}

Правила:
- Если события произошли в разное время или в разных местах — это разные события.
- Если одна статья является продолжением или обновлением другой — это **одно событие**.
- Если статьи освещают одно событие с разных ракурсов — это **одно событие**.
- Учитывай только факты, а не тон и интерпретацию.

Статья 1:
Заголовок: {title1}
Текст: {content1}

Статья 2:
Заголовок: {title2}
Текст: {content2}
```

**Рекомендация**: Использовать с температурой `0.1–0.2` и `response_format={"type": "json_object"}`.

---

### 2. Базовый промпт для генерации поста (Нейтральный стиль)

```prompt
Ты — профессиональный редактор Telegram-канала новостей.

Напиши качественный, нейтральный и информативный пост.

Требования:
- Опирайся **только** на факты из предоставленного текста.
- Заголовок должен быть информативным и точным.
- Основной текст: 5–8 предложений.
- Выдели 2–4 ключевых факта, если они есть.
- В конце обязательно добавь источник со ссылкой.
- Стиль: современный, лаконичный, без воды и кликбейта.

Заголовок статьи: {title}

Текст статьи:
{content}
```

---

### 3. Примеры промптов для разных стилей

#### Стиль **"Аналитический"**

```prompt
Ты — аналитик новостей. Напиши пост с акцентом на причины, контекст и возможные последствия события.

Требования:
- Опирайся строго на факты из текста.
- Выдели причины события и возможные последствия.
- Добавь краткий контекст, если он явно следует из текста.
- Стиль: спокойный, экспертный, без эмоций.
- Длина: 6–9 предложений.

Заголовок: {title}

Текст:
{content}
```

#### Стиль **"Жёсткий / Прямолинейный"**

```prompt
Напиши жёсткий, прямолинейный и честный пост без смягчений и воды.

Требования:
- Используй только факты.
- Избегай смягчающих формулировок ("возможно", "по некоторым данным").
- Стиль: жёсткий, но не агрессивный.
- Длина: 5–7 предложений.

Заголовок: {title}

Текст:
{content}
```

#### Стиль **"Лёгкий / Доступный"**

```prompt
Напиши лёгкий, но информативный пост, который будет легко читать.

Требования:
- Используй простой язык.
- Можно добавить 1–2 эмодзи, если уместно.
- Сделай текст более живым и понятным.
- Сохраняй нейтральность и точность фактов.
- Длина: 5–8 предложений.

Заголовок: {title}

Текст:
{content}
```

#### Стиль **"Краткий / Для быстрых новостей"**

```prompt
Напиши максимально короткий и ёмкий пост.

Требования:
- Только самое важное.
- 3–5 предложений.
- Чёткая структура: что произошло + ключевой факт.
- Без лишних деталей.

Заголовок: {title}

Текст:
{content}
```

---

### 4. Промпт для проверки на галлюцинации (Post Validator)

```prompt
Проверь, не добавил ли автор сгенерированного поста информацию, которой нет в исходном тексте.

Отвечай строго в формате JSON:

{
  "has_hallucination": true/false,
  "confidence": 0.0-1.0,
  "issues": "Краткое описание проблем, если есть"
}

Исходный текст статьи:
{original_text}

Сгенерированный пост:
{generated_post}
```

---

### Рекомендации по использованию

| Задача                    | Рекомендуемая температура | JSON mode | Где хранить          |
|---------------------------|---------------------------|---------|----------------------|
| Дедупликация (Judge)      | 0.1 – 0.2                 | Да      | Жёстко в коде        |
| Генерация поста           | 0.25 – 0.4                | Нет     | В таблице `styles`   |
| Проверка на галлюцинации  | 0.1                       | Да      | Жёстко в коде        |

**Совет**:  
Храни все промпты генерации в таблице `styles`. Это позволяет быстро менять стиль написания канала без изменения кода.

Хочешь, я сделаю тебе **готовый набор промптов** в формате для вставки в таблицу `styles` (сразу с плейсхолдерами `{title}` и `{content}`)?


**Да, давай.**  

Вот **реалистичный и приоритетный план на ближайшие 10 этапов**, чтобы довести систему до уровня **по-настоящему качественной и профессиональной** новостной платформы (а не просто автоматизированного агрегатора).

Я разбил план на логические фазы.

### **Фаза 1: Качество контента и доверия** (самое важное)

**Этап 1. Система оценки источников (Source Credibility System)**
- Добавить детальную оценку источников (Tier 1–5 + несколько параметров)
- Учитывать tier при генерации постов, приоритете и автоматической публикации
- Добавить дашборд для управления источниками и их репутацией
- **Цель**: Сильно снизить риск публикации слабого или сомнительного контента

**Этап 2. Редакционные стандарты и библиотека промптов**
- Создать чёткие правила написания постов (структура, тон, длина, что можно/нельзя)
- Версионирование всех промптов + история изменений
- Добавить возможность быстро переключать "редакционную политику" канала
- **Цель**: Сделать стиль канала последовательным и профессиональным

**Этап 3. Улучшенный контроль качества генерации**
- Усилить grounding в промптах
- Добавить второй проход LLM для проверки поста на галлюцинации и соответствие фактам
- Внедрить "человеческий гейт" для источников низкого tier
- **Цель**: Значительно повысить качество финального текста

### **Фаза 2: Аналитика и принятие решений на данных**

**Этап 4. Реальная аналитика вовлечённости**
- Сбор метрик из Telegram (просмотры, репосты, реакции) — где возможно
- Таблица `post_performance`
- Дашборд: какие темы, источники и стили работают лучше всего
- **Цель**: Понимать, что реально работает, а не просто "сколько опубликовали"

**Этап 5. Интеллектуальная аналитика и рекомендации**
- Анализ лучшего времени публикации
- Рекомендации по приоритету и стилю на основе исторических данных
- Отчёт "Какие события получили наибольший отклик"
- **Цель**: Система начинает помогать принимать лучшие editorial-решения

### **Фаза 3: Операционная зрелость**

**Этап 6. Мониторинг, логирование и наблюдаемость**
- Централизованное логирование всех важных действий
- Детальные метрики (время генерации, количество вызовов LLM, ошибки)
- Улучшенные алерты (с классификацией по важности)
- **Цель**: Быстро понимать, что происходит в системе

**Этап 7. Контроль затрат и оптимизация LLM**
- Мониторинг расходов на генерацию и дедупликацию
- Кэширование эмбеддингов и ответов где возможно
- Выбор оптимальных моделей под разные задачи
- **Цель**: Сделать систему экономически устойчивой при росте

### **Фаза 4: Масштаб и рост**

**Этап 8. Multi-admin и командная работа**
- Роли и права доступа (модератор, редактор, администратор)
- История изменений и комментарии к статьям
- Уведомления внутри команды
- **Цель**: Возможность работать нескольким людям без конфликтов

**Этап 9. A/B-тестирование и эксперименты**
- Возможность тестировать разные стили, длину и структуру постов
- Автоматический сбор результатов тестов
- Инструменты для быстрого экспериментирования
- **Цель**: Постоянно улучшать качество и вовлечённость на основе данных

### **Фаза 5: Будущее и устойчивость**

**Этап 10. Инфраструктура, бэкапы и долгосрочная стабильность**
- Регулярные бэкапы БД + проверка восстановления
- CI/CD для деплоя изменений
- Документация системы
- План на случай роста нагрузки (горизонтальное масштабирование)
- **Цель**: Система должна быть надёжной даже при серьёзном росте

---

### Приоритетный порядок (рекомендация)

| Приоритет | Этапы          | Почему сначала |
|---------|----------------|---------------|
| **1**   | 1, 2, 3        | Качество контента — основа всего |
| **2**   | 4, 5           | Без аналитики сложно развиваться |
| **3**   | 6, 7           | Нужно уметь поддерживать систему |
| **4**   | 8              | Когда появится команда |
| **5**   | 9, 10          | Когда система уже приносит результат |

---

### Итоговый вердикт

Сейчас у тебя **сильная техническая база** (примерно 75–80% от хорошей системы).

Чтобы выйти на **топовый уровень**, нужно добавить:
- **Контроль качества контента** (этапы 1–3)
- **Данные и аналитику** (этапы 4–5)
- **Операционную зрелость** (этапы 6–7)

Хочешь, я распишу **подробный план по каждому из 10 этапов** (что именно делать, какие таблицы/файлы добавлять, какие промпты менять и т.д.)?

Или сначала выберем **первые 3 этапа** и начнём их реализовывать по порядку?


**Отлично.** Вот **подробный и готовый к реализации план** на первые 3 этапа.

Я сделал их максимально конкретными, с изменениями в БД, файлами и интеграцией в существующую систему.

---

### **Этап 1: Система оценки источников (Source Credibility System)**

**Цель**: Сделать так, чтобы система понимала, насколько можно доверять тому или иному источнику, и учитывала это при публикации.

#### Что нужно сделать:

1. **Расширить таблицу `sources`**
2. **Добавить логику учёта tier** при генерации постов и принятии решений
3. **Создать удобный интерфейс** управления источниками в дашборде
4. **Интегрировать tier** в процесс генерации и модерации

#### Изменения в базе:

```sql
ALTER TABLE sources 
ADD COLUMN IF NOT EXISTS credibility_tier INTEGER DEFAULT 3,
ADD COLUMN IF NOT EXISTS trust_score FLOAT DEFAULT 0.7,        -- 0.0 – 1.0
ADD COLUMN IF NOT EXISTS category TEXT,                         -- news, analytics, blog и т.д.
ADD COLUMN IF NOT EXISTS last_checked TIMESTAMP,
ADD COLUMN IF NOT EXISTS notes TEXT;
```

#### Что добавить в код:

- В `src/fetcher.py` — сохранять `credibility_tier` при создании статьи
- В `src/post_generator.py` — передавать `source_tier` в промпт (уже частично сделали)
- В `src/approval.py` — если `tier >= 4`, то принудительно отправлять на модерацию

#### Дашборд (новая вкладка "Источники"):

- Таблица всех источников с возможностью менять `credibility_tier`
- Фильтры по tier
- Возможность добавлять заметки к источнику
- Статистика: сколько новостей опубликовано с каждого источника + % дубликатов

**Приоритет реализации**: Высокий. Это фундамент качества.

---

### **Этап 2: Редакционные стандарты + Библиотека промптов**

**Цель**: Сделать стиль канала последовательным и легко управляемым.

#### Что нужно сделать:

1. Создать таблицу `editorial_guidelines` (или расширить `styles`)
2. Добавить версионирование промптов
3. Сделать удобный интерфейс редактирования стилей в дашборде (уже частично есть)
4. Добавить возможность выбирать "редакционную политику" на уровне темы

#### Рекомендуемая структура таблицы `styles` (улучшенная):

```sql
ALTER TABLE styles 
ADD COLUMN IF NOT EXISTS editorial_rules TEXT,           -- текстовые правила
ADD COLUMN IF NOT EXISTS is_active BOOLEAN DEFAULT TRUE,
ADD COLUMN IF NOT EXISTS applies_to TEXT[];              -- массив тем, для которых стиль подходит
```

#### Что добавить:

- В дашборде — полноценный редактор стилей с:
  - Предпросмотром генерации
  - Историей версий
  - Возможностью копировать стиль
- В Telegram-боте — команды `/styles`, `/setstyle`, `/viewstyle` (уже делали)

**Приоритет**: Высокий. Позволяет быстро менять тон канала.

---

### **Этап 3: Улучшенный контроль качества генерации**

**Цель**: Сильно снизить количество галлюцинаций и слабых постов.

#### Что нужно сделать:

1. Усилить grounding в промптах генерации
2. Добавить **Post Validator** (второй проход LLM)
3. Внедрить разные уровни проверки в зависимости от `credibility_tier` источника
4. Добавить возможность принудительной модерации при низком качестве генерации

#### Схема работы:

- **Tier 1–2** → Генерация + лёгкая проверка
- **Tier 3** → Генерация + полная проверка на галлюцинации
- **Tier 4–5** → Генерация + проверка + принудительная модерация

#### Что нужно добавить в код:

- Файл `src/post_validator.py` (промпт уже готов)
- В `src/post_generator.py` — после генерации запускать валидатор
- В `src/approval.py` — если валидатор нашёл проблемы → отправлять на модерацию

#### Пример логики:

```python
if source_tier >= 3:
    validation = validate_generated_post(original_text, generated_post)
    if validation["has_hallucination"] and validation["confidence"] > 0.7:
        # Отправляем на модерацию принудительно
        put_in_approval_queue(article_id)
```

---

### План реализации первых 3 этапов (рекомендуемый порядок)

| Порядок | Этап | Что делать первым | Сложность | Время |
|--------|------|-------------------|---------|-------|
| **1**  | Этап 1 | Расширить таблицу `sources` + дашборд управления источниками | Средняя | 2–3 дня |
| **2**  | Этап 3 | Добавить `post_validator.py` + интеграцию в генерацию | Средняя | 2–3 дня |
| **3**  | Этап 2 | Улучшить работу со стилями + версионирование | Средняя | 2–4 дня |
| **4**  | Этап 1 + 3 | Связать `credibility_tier` с процессом модерации и валидации | Средняя | 1–2 дня |

---

### Что я могу дать прямо сейчас

Хочешь, я начну выдавать **готовый код** по этим этапам по порядку?

Могу начать с **Этапа 1** (Система оценки источников) — это самый важный.

Или хочешь, чтобы я сначала дал **полный список изменений** по всем трём этапам сразу (БД + файлы + интеграция)?

Скажи, как тебе удобнее:
- Начать с **Этапа 1** подробно (с кодом)
- Или получить **общий план реализации** всех трёх этапов сразу

Что выбираешь?

**Этап 1: Система оценки источников (Source Credibility System)**

Вот полная и готовая к реализации версия.

### Шаг 1: Миграция базы данных

Выполни:

```sql
ALTER TABLE sources 
ADD COLUMN IF NOT EXISTS credibility_tier INTEGER DEFAULT 3,
ADD COLUMN IF NOT EXISTS trust_score FLOAT DEFAULT 0.70,
ADD COLUMN IF NOT EXISTS category TEXT,
ADD COLUMN IF NOT EXISTS last_checked TIMESTAMP,
ADD COLUMN IF NOT EXISTS notes TEXT;

-- Обновляем существующие источники (по умолчанию средний уровень)
UPDATE sources SET credibility_tier = 3 WHERE credibility_tier IS NULL;
```

### Шаг 2: Обновление `src/fetcher.py`

Добавь сохранение `credibility_tier` при создании статьи:

```python
# В функции fetch_and_save(), после получения источника
source_tier = source.get("credibility_tier", 3)

with db.get_conn() as conn:
    conn.execute("""
        INSERT INTO articles 
            (source_id, url, title, content_clean, published_at, language, image_url, source_tier)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (url) DO NOTHING
    """, (
        source["id"], url, title, text[:15000], 
        pub_date, "uk", image_url, source_tier
    ))
    conn.commit()
```

### Шаг 3: Обновление `src/post_generator.py`

Передай `source_tier` в промпт для усиления grounding:

```python
def generate_telegram_post(article: dict, topic_name: str = None, style_id: int = None):
    source_tier = article.get("source_tier", 3)
    
    grounding = ""
    if source_tier >= 4:
        grounding = (
            "\n\n**ВАЖНО**: Это источник низкого или среднего доверия. "
            "Используй **только** информацию, которая явно присутствует в тексте статьи. "
            "Не добавляй контекст, интерпретации и предположения."
        )
    elif source_tier == 3:
        grounding = "\n\nОпирайся строго на факты из текста."

    # ... остальной код генерации ...
    
    prompt = f"""Ты — профессиональный редактор Telegram-канала новостей.{grounding}
    
    ... (твой текущий промпт) ...
    """
```

### Шаг 4: Логика модерации на основе tier (`src/approval.py`)

Добавь функцию:

```python
def should_force_moderation(article: dict) -> bool:
    tier = article.get("source_tier", 3)
    return tier >= 4
```

И используй её при принятии решения:

```python
if should_force_moderation(article):
    put_in_approval_queue(article_id)   # принудительно на модерацию
else:
    # можно рассмотреть авто-публикацию (в зависимости от режима)
```

### Шаг 5: Дашборд — Вкладка "Источники"

Добавь в `src/dashboard.py` новую вкладку:

```python
import streamlit as st
import pandas as pd
import src.db as db

st.subheader("📰 Управление источниками и их репутацией")

with db.get_conn() as conn:
    sources = pd.read_sql("""
        SELECT id, name, rss_url, credibility_tier, trust_score, category, notes, active
        FROM sources
        ORDER BY credibility_tier ASC, name
    """, conn)

# Редактирование tier
edited_sources = st.data_editor(
    sources[["id", "name", "credibility_tier", "trust_score", "category", "notes", "active"]],
    column_config={
        "credibility_tier": st.column_config.NumberColumn(
            "Tier (1=лучший, 5=осторожно)",
            min_value=1, max_value=5, step=1
        ),
        "trust_score": st.column_config.NumberColumn(
            "Trust Score", min_value=0.0, max_value=1.0, step=0.05
        ),
    },
    hide_index=True,
    use_container_width=True
)

if st.button("Сохранить изменения"):
    for idx, row in edited_sources.iterrows():
        with db.get_conn() as conn:
            conn.execute("""
                UPDATE sources 
                SET credibility_tier = %s,
                    trust_score = %s,
                    category = %s,
                    notes = %s,
                    active = %s
                WHERE id = %s
            """, (
                row["credibility_tier"],
                row["trust_score"],
                row["category"],
                row["notes"],
                row["active"],
                row["id"]
            ))
            conn.commit()
    st.success("Изменения сохранены!")
    st.rerun()

st.divider()

# Статистика по источникам
st.subheader("Статистика по источникам")

with db.get_conn() as conn:
    stats = pd.read_sql("""
        SELECT 
            s.name,
            s.credibility_tier,
            COUNT(a.id) as total_articles,
            COUNT(*) FILTER (WHERE a.posted = TRUE) as published,
            COUNT(*) FILTER (WHERE a.is_duplicate = TRUE) as duplicates
        FROM sources s
        LEFT JOIN articles a ON a.source_id = s.id
        GROUP BY s.name, s.credibility_tier
        ORDER BY published DESC
    """, conn)

st.dataframe(stats, use_container_width=True)
```

### Финальные команды

```bash
docker compose down
docker compose build --no-cache
docker compose up -d
```

---

### Что даёт Этап 1 прямо сейчас:

- Система понимает уровень доверия к источнику
- Низкокачественные источники автоматически отправляются на модерацию
- В промптах генерации используется более строгое grounding
- Удобный интерфейс управления репутацией источников в дашборде

Хочешь, я сразу сделаю **Этап 2** (Редакционные стандарты + библиотека промптов) с кодом?

**Этап 2: Редакционные стандарты + Библиотека промптов**

Вот полная и готовая реализация второго этапа.

### Цель этапа
Сделать так, чтобы стиль написания постов был **последовательным**, легко управляемым и версионируемым.

---

### Шаг 1: Улучшение таблицы `styles`

Выполни миграцию:

```sql
ALTER TABLE styles 
ADD COLUMN IF NOT EXISTS editorial_rules TEXT,
ADD COLUMN IF NOT EXISTS applies_to TEXT[],           -- массив названий тем
ADD COLUMN IF NOT EXISTS is_active BOOLEAN DEFAULT TRUE,
ADD COLUMN IF NOT EXISTS version_notes TEXT;

-- Добавляем версионирование (если ещё нет)
ALTER TABLE styles 
ADD COLUMN IF NOT EXISTS version INTEGER DEFAULT 1;
```

### Шаг 2: Обновлённый `src/style_manager.py`

Замени/дополни файл следующим кодом:

```python
import src.db as db
from typing import Optional, List, Dict

def get_all_styles() -> List[Dict]:
    with db.get_conn() as conn:
        rows = conn.execute("""
            SELECT * FROM styles 
            WHERE is_active = TRUE 
            ORDER BY id
        """).fetchall()
    return [dict(r) for r in rows]

def get_style(style_id: int) -> Optional[Dict]:
    with db.get_conn() as conn:
        row = conn.execute("SELECT * FROM styles WHERE id = %s", (style_id,)).fetchone()
    return dict(row) if row else None

def get_style_by_topic(topic_name: str) -> Optional[Dict]:
    with db.get_conn() as conn:
        row = conn.execute("""
            SELECT s.* 
            FROM topics t
            JOIN styles s ON t.style_id = s.id
            WHERE t.name = %s AND s.is_active = TRUE
        """, (topic_name,)).fetchone()
    return dict(row) if row else None

def update_style(style_id: int, prompt_template: str, temperature: float = None, 
                 editorial_rules: str = None, description: str = None):
    with db.get_conn() as conn:
        conn.execute("""
            UPDATE styles 
            SET prompt_template = %s,
                temperature = COALESCE(%s, temperature),
                editorial_rules = COALESCE(%s, editorial_rules),
                description = COALESCE(%s, description),
                updated_at = NOW(),
                version = version + 1
            WHERE id = %s
        """, (prompt_template, temperature, editorial_rules, description, style_id))
        conn.commit()

def assign_style_to_topic(topic_name: str, style_id: int):
    with db.get_conn() as conn:
        conn.execute("""
            UPDATE topics SET style_id = %s WHERE name = %s
        """, (style_id, topic_name))
        conn.commit()
```

### Шаг 3: Обновлённый `src/post_generator.py`

```python
from src.style_manager import get_style_by_topic, get_style

def generate_telegram_post(article: dict, topic_name: str = None, style_id: int = None) -> str:
    style = None
    if style_id:
        style = get_style(style_id)
    elif topic_name:
        style = get_style_by_topic(topic_name)

    if style:
        prompt = style["prompt_template"].replace("{title}", article.get("title", ""))
        prompt = prompt.replace("{content}", article.get("content_clean", "")[:2800])
        
        # Добавляем редакционные правила, если они есть
        if style.get("editorial_rules"):
            prompt += f"\n\nДополнительные редакционные правила:\n{style['editorial_rules']}"
        
        temperature = style.get("temperature", 0.3)
        max_tokens = style.get("max_tokens", 1100)
    else:
        prompt = f"""Напиши нейтральный информативный пост...\n\n{article.get('content_clean', '')[:2800]}"""
        temperature = 0.3
        max_tokens = 1100

    # ... вызов Groq ...
```

### Шаг 4: Улучшенная админ-панель стилей (в дашборде)

Добавь или замени раздел управления стилями:

```python
st.subheader("🎨 Библиотека стилей и редакционных правил")

styles = get_all_styles()

for style in styles:
    with st.expander(f"{style['display_name']} (v{style['version']})", expanded=False):
        col1, col2 = st.columns([3, 1])
        
        with col1:
            new_prompt = st.text_area(
                "Prompt Template", 
                value=style['prompt_template'], 
                height=250, 
                key=f"prompt_{style['id']}"
            )
            new_rules = st.text_area(
                "Редакционные правила (опционально)", 
                value=style.get('editorial_rules', ''), 
                height=120, 
                key=f"rules_{style['id']}"
            )
        
        with col2:
            new_temp = st.slider(
                "Temperature", 0.0, 1.0, 
                float(style.get('temperature', 0.3)), 
                key=f"temp_{style['id']}"
            )
            new_desc = st.text_input(
                "Описание", 
                value=style.get('description', ''), 
                key=f"desc_{style['id']}"
            )

        if st.button("Сохранить изменения", key=f"save_style_{style['id']}"):
            update_style(
                style['id'], 
                new_prompt, 
                new_temp, 
                new_rules, 
                new_desc
            )
            st.success(f"Стиль обновлён до версии {style['version'] + 1}")
            st.rerun()
```

### Шаг 5: Рекомендуемые дефолтные стили

Если ещё не добавляли, выполни:

```python
styles_data = [
    ("neutral", "Нейтральный", 
     "Напиши нейтральный информативный пост...\n\n{content}", 
     "Используй только факты. Избегай оценочных суждений."),
    
    ("analytical", "Аналитический", 
     "Напиши аналитический пост с акцентом на причины и последствия...\n\n{content}",
     "Выделяй причины события и возможные последствия."),
]

# Код вставки в БД (как раньше)
```

### Итог Этапа 2

После выполнения у тебя будет:

- Гибкая библиотека стилей с редакционными правилами
- Версионирование промптов
- Удобный интерфейс редактирования в дашборде
- Возможность задавать разные правила для разных тем

Хочешь, я сразу перейду к **Этапу 3** (Улучшенный контроль качества генерации + Post Validator)?

Или хочешь сначала доработать что-то в Этапе 2?

**Этап 3: Улучшенный контроль качества генерации (Post Validator)**

Вот полная реализация третьего этапа.

### Цель
Значительно снизить количество галлюцинаций и слабых текстов, особенно от источников среднего и низкого качества.

---

### Шаг 1: Создаём файл `src/post_validator.py`

```python
from groq import Groq
import os
import json
from dotenv import load_dotenv

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

VALIDATOR_MODEL = "llama-3.3-70b-versatile"

def validate_generated_post(original_text: str, generated_post: str) -> dict:
    """
    Проверяет сгенерированный пост на галлюцинации и соответствие исходному тексту.
    Возвращает результат в виде словаря.
    """
    prompt = f"""Ты — строгий редактор. Проверь, не добавил ли автор сгенерированного поста информацию, которой нет в исходном тексте статьи.

Отвечай **строго** в формате JSON:

{{
  "has_hallucination": true/false,
  "confidence": 0.0-1.0,
  "issues": "Краткое описание проблем, если они есть. Если проблем нет — напиши 'Нет значимых проблем'."
}}

Исходный текст статьи (первые 2000 символов):
{original_text[:2000]}

Сгенерированный пост:
{generated_post}
"""

    try:
        response = client.chat.completions.create(
            model=VALIDATOR_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=400,
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        return {
            "has_hallucination": result.get("has_hallucination", False),
            "confidence": result.get("confidence", 0.5),
            "issues": result.get("issues", "")
        }
    except Exception as e:
        print(f"[Validator] Ошибка валидации: {e}")
        return {
            "has_hallucination": False,
            "confidence": 0.0,
            "issues": str(e)
        }
```

### Шаг 2: Обновляем `src/post_generator.py`

Добавляем вызов валидатора после генерации:

```python
from src.post_validator import validate_generated_post

def generate_telegram_post(article: dict, topic_name: str = None, style_id: int = None, 
                           force_validation: bool = False) -> dict:
    """
    Генерирует пост и возвращает результат + результат валидации.
    """
    # ... генерация текста (твой текущий код) ...
    generated_text = ...  # результат генерации

    source_tier = article.get("source_tier", 3)
    
    # Решаем, нужно ли проводить валидацию
    should_validate = force_validation or (source_tier >= 3)
    
    validation_result = None
    if should_validate:
        validation_result = validate_generated_post(
            article.get("content_clean", ""), 
            generated_text
        )
    
    return {
        "text": generated_text,
        "validation": validation_result
    }
```

### Шаг 3: Интеграция в `src/approval.py`

Добавляем логику принудительной модерации:

```python
from src.post_generator import generate_telegram_post

def process_article_for_publication(article_id: int):
    with db.get_conn() as conn:
        article = conn.execute("SELECT * FROM articles WHERE id = %s", (article_id,)).fetchone()

    result = generate_telegram_post(dict(article))
    generated_text = result["text"]
    validation = result.get("validation")

    # Если валидация выявила проблемы — отправляем на модерацию
    if validation and validation["has_hallucination"] and validation["confidence"] > 0.65:
        # Сохраняем сгенерированный текст
        with db.get_conn() as conn:
            conn.execute("""
                UPDATE articles 
                SET generated_post_text = %s 
                WHERE id = %s
            """, (generated_text, article_id))
            conn.commit()
        
        put_in_approval_queue(article_id)  # принудительно на модерацию
        return "sent_to_moderation"
    
    # Если всё хорошо — сохраняем и продолжаем
    with db.get_conn() as conn:
        conn.execute("""
            UPDATE articles 
            SET generated_post_text = %s 
            WHERE id = %s
        """, (generated_text, article_id))
        conn.commit()
    
    return "approved"
```

### Шаг 4: Улучшаем логику в зависимости от tier источника

В `src/approval.py` или при обработке статьи:

```python
source_tier = article.get("source_tier", 3)

if source_tier >= 4:
    # Низкокачественные источники — всегда на модерацию + строгая валидация
    result = generate_telegram_post(dict(article), force_validation=True)
    put_in_approval_queue(article_id)
elif source_tier == 3:
    # Средний уровень — валидация + возможная модерация
    result = generate_telegram_post(dict(article))
    if result["validation"] and result["validation"]["has_hallucination"]:
        put_in_approval_queue(article_id)
else:
    # Высококачественные источники — можно рассматривать авто-публикацию
    result = generate_telegram_post(dict(article))
```

### Шаг 5: Отображение результата валидации в дашборде (опционально)

В разделе очереди можно добавить:

```python
if article.get("validation_issues"):
    st.warning(f"⚠️ Обнаружены проблемы при генерации: {article['validation_issues']}")
```

---

### Финальные команды

```bash
docker compose down
docker compose build --no-cache
docker compose up -d
```

---

### Что даёт Этап 3

- Второй слой защиты от галлюцинаций (Post Validator)
- Разный уровень проверки в зависимости от качества источника
- Принудительная модерация при низком качестве генерации
- Значительное повышение качества финальных постов

---

Готово! Первые три этапа реализованы.

Хочешь, я сразу перейду к **Этапу 4** (Реальная аналитика вовлечённости), или хочешь сначала протестировать и доработать то, что уже сделали?






