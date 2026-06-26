# NewsParser

Парсер новостей из RSS-лент и Telegram-каналов.

## Структура

```
NewsParser/
├── main.py               # Точка входа — парсит RSS-ленты из конфига
├── config.py              # Загрузка конфига из config.yml
├── config.yml             # Список RSS-источников
├── my_groups.py           # Просмотр каналов/групп Telegram-аккаунта
├── requirements.txt       # Зависимости
├── parser/
│   ├── rss.py             # Парсинг RSS через feedparser
│   ├── html.py            # (заготовка) Парсинг HTML-страниц
│   └── tg.py              # (заготовка) Парсинг Telegram-каналов
└── .venv/                 # Виртуальное окружение (telethon 1.39)
```

## Установка

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Использование

### RSS-парсер

```bash
source .venv/bin/activate
python3 main.py
```

Источники настраиваются в `config.yml` — список RSS-ссылок.

### Просмотр Telegram-подписок

Скрипт `my_groups.py` показывает список каналов, групп и их подписчиков для аккаунта, авторизованного через Telethon.

**Зависимость:** использует `.session` файлы из `/home/dev/tg_invite_parser/accounts/`.

```bash
source .venv/bin/activate
python3 my_groups.py
```

**Важно:** при несовместимости версий telethon со старыми `.session` файлами нужно пропатчить SQLite-базу сессии — удалить лишние колонки `takeout_id` и `tmp_auth_key` из таблицы `sessions`.

## Конфигурация

`config.yml`:
```yaml
rss:
  - https://rss.unian.net/site/news_rus.rss
  # - https://www.pravda.com.ua/rus/rss-info/
  # ...
```

## Планы

- [x] RSS-парсер (feedparser)
- [ ] Парсинг HTML-страниц новостей
- [ ] Парсинг постов из Telegram-каналов (Telethon)
- [ ] Нормализация и дедупликация новостей
- [ ] Аггрегация в общую ленту
