# Changelog

All notable changes to this project will be documented in this file. See [standard-version](https://github.com/conventional-changelog/standard-version) for commit guidelines.

## [1.4.0](https://github.com/alex-lik/NewsParser/compare/v1.3.0...v1.4.0) (2026-07-28)


### Features

* chunked FAISS+PCA embedding dedup at scale ([f58dfc0](https://github.com/alex-lik/NewsParser/commit/f58dfc0b5a831063286cf998faea74038c526088))
* classifier v2 with rules-based backend + fact extraction ([bad0ac4](https://github.com/alex-lik/NewsParser/commit/bad0ac4f3509b0654f110259d4d9a74fd8bc2fd1))
* per-source scheduled fetcher with cron matching ([14575a2](https://github.com/alex-lik/NewsParser/commit/14575a2b04493d98ac1a71d746d14143d6f0de02))
* per-source scheduling columns + DB helpers ([7ccf3bf](https://github.com/alex-lik/NewsParser/commit/7ccf3bf7478ee218f8fcaa87579e6a2d93f9537e))
* post generation prompts rewritten + dashboard progress bar ([27f1670](https://github.com/alex-lik/NewsParser/commit/27f16702838a5851851d020de53a246d4a8c8c9b)), closes [#848](https://github.com/alex-lik/NewsParser/issues/848) [#848](https://github.com/alex-lik/NewsParser/issues/848)
* rules-based fallback post template when all LLMs fail ([cd0fa38](https://github.com/alex-lik/NewsParser/commit/cd0fa381ab861bbec496206b7b8ae57516dd707d))
* sources tab exposes schedule_cron + schedule_enabled ([139545c](https://github.com/alex-lik/NewsParser/commit/139545ca2f295dcc4a460cd868f513ed96015a4f))
* video digest pipeline (Edge TTS + ffmpeg, no GPU) ([ed22478](https://github.com/alex-lik/NewsParser/commit/ed22478435a56e856dd368469830221de45388b7))


### Bug Fixes

* stop spamming TG alerts on non-fatal RSS bozo errors ([53b289d](https://github.com/alex-lik/NewsParser/commit/53b289dece1192843950429f8bfc704ea983229a))

## [1.3.0](https://github.com/alex-lik/NewsParser/compare/v1.2.0...v1.3.0) (2026-07-21)


### Features

* 5 features for top-tier news channel ([f059467](https://github.com/alex-lik/NewsParser/commit/f0594679e094235c3bb91eb901111d75afe36a3d))
* features 6-12 — LLM fallback, batch embed, editorial calendar, TG sources, A/B headlines, claim verification, multi-channel curation ([dfe455c](https://github.com/alex-lik/NewsParser/commit/dfe455c9ce6194b6848be5ab6aab60feedde8cc2))


### Bug Fixes

* источники в sidebar + white-on-white + полноценный auto-approve ([e7ae721](https://github.com/alex-lik/NewsParser/commit/e7ae72116e1878a723f3044c8f3fce3dc80833c0)), closes [#000000](https://github.com/alex-lik/NewsParser/issues/000000) [#000000](https://github.com/alex-lik/NewsParser/issues/000000)

## [1.2.0](https://github.com/alex-lik/NewsParser/compare/v1.1.0...v1.2.0) (2026-07-21)


### Features

* GROQ_API_KEY + dashboard-сервис в docker-compose + ADMIN_CHAT_ID ([d80baea](https://github.com/alex-lik/NewsParser/commit/d80baea97ec32babaf7a5b32ba72870fd245f03d))
* OpenAI Embeddings API вместо локальной модели Qwen3-4B ([6425dd0](https://github.com/alex-lik/NewsParser/commit/6425dd09ccb9a0f7b82dc71885c417c59fe38bd6))
* встроенная авторизация + фикс approve (без хардкода пароля) ([7e2f536](https://github.com/alex-lik/NewsParser/commit/7e2f5363097553da078e7d186971f2f7aae93c01))
* режимы модерации — auto-LLM + preview-before-publish + settings UI ([8fe7365](https://github.com/alex-lik/NewsParser/commit/8fe736534f6571805cc369ea9cefc254fddc226f)), closes [#000](https://github.com/alex-lik/NewsParser/issues/000)


### Bug Fixes

* код-ревью — security и логика (P0/P1) ([8d2b78c](https://github.com/alex-lik/NewsParser/commit/8d2b78c757e5407ba14e2394420b6d8ac68bda9d))
* код-ревью раунд 2 — SSRF guard, XSS escape, race protection ([c7272a4](https://github.com/alex-lik/NewsParser/commit/c7272a43b3312d125f126e3167f3484be7f06acc))

## 1.1.0 (2026-07-20)


### Features

* AB.1 — Telegram admin bot ([b380468](https://github.com/alex-lik/NewsParser/commit/b380468fe7fb3da79b0e4fc352c368ae1d36e124))
* AB.2 — inline-кнопки approve/reject/edit ([6843d73](https://github.com/alex-lik/NewsParser/commit/6843d73f3f437ecb2fe8308844da06330b97123d))
* AB.4 — интеграция approval + admin_bot ([3223066](https://github.com/alex-lik/NewsParser/commit/3223066c177856906daebd5660b1abecc56d5e50))
* add Qwen3 article embeddings ([525ef7c](https://github.com/alex-lik/NewsParser/commit/525ef7c058d50a2f31f563ef1413111346dd82cc))
* AN.1, SC.5, MA.1, MA.2 — final batch ([400ab75](https://github.com/alex-lik/NewsParser/commit/400ab7555d8102f07819045f8d6f8e01f79b766c))
* AN.2+AN.3 — analytics and moderation stats tabs ([ba18e85](https://github.com/alex-lik/NewsParser/commit/ba18e8582607d718a438c3ee1f728ae1a1f88c99))
* EC.1 — event clustering module ([8cfcaf6](https://github.com/alex-lik/NewsParser/commit/8cfcaf63fff88ba7a81293f06ecc67a9fdba24d2))
* EC.2 — clustering after dedup ([c22b3bb](https://github.com/alex-lik/NewsParser/commit/c22b3bbc6eb76143dab66176c354f1135cf86118))
* EC.3 — publish only canonical cluster articles ([383afbf](https://github.com/alex-lik/NewsParser/commit/383afbfa3141e46486acaf10d427076f0a2a53e5))
* EC.4 — clusters tab in dashboard ([afe5c5e](https://github.com/alex-lik/NewsParser/commit/afe5c5e2b0f98b2b0b46fca78411c88d83c93c05))
* fase 0.1 — docker-compose.yml + Dockerfile + .env verified ([ed8c181](https://github.com/alex-lik/NewsParser/commit/ed8c181fb2b7bd09180a097afa5d5286c64645ef))
* fase 0.4 — Docker Compose build + PostgreSQL+pgvector ([0632e6f](https://github.com/alex-lik/NewsParser/commit/0632e6fed21c4502edee77033d5645fc2df882c2))
* fase 1.1 — src/db.py PostgreSQL+pgvector ([83e3ffb](https://github.com/alex-lik/NewsParser/commit/83e3ffbf44482a7f5e88a9f60864d6372e0ce064))
* fase 1.2 — src/fetcher.py RSS + trafilatura ([8429dbc](https://github.com/alex-lik/NewsParser/commit/8429dbc53b6146cd6b286dafa6b99ee90d422468))
* fase 1.3 — src/deduper.py title-based dedup ([e575985](https://github.com/alex-lik/NewsParser/commit/e575985dcd2dd6946d2d8be58045431a9d3782db))
* fase 1.4 — src/dashboard.py Streamlit ([f657f3f](https://github.com/alex-lik/NewsParser/commit/f657f3f92f301c85e5c9ec465b259f5609a09c44))
* fase 1.5 — src/poster.py TG publishing ([b7a1e82](https://github.com/alex-lik/NewsParser/commit/b7a1e82b108d44bb9d4fa2a37f36c57054b2fa79))
* fase 1.6 — src/main.py entry point (fetch→dedup→publish) ([3ac6802](https://github.com/alex-lik/NewsParser/commit/3ac6802f2f43990c39b6f0f9e376802f75af090d))
* M.1+M.2+M.3 — изображения статей ([997e438](https://github.com/alex-lik/NewsParser/commit/997e438b4028238ace46875484c3f3b1fdca3cdc))
* MO.1 — alerts module for TG notifications ([38709ac](https://github.com/alex-lik/NewsParser/commit/38709ac31d3718f3cf48ee64961bd125cc02437c))
* MO.2 — system health checks ([1e44fa7](https://github.com/alex-lik/NewsParser/commit/1e44fa75a7add07d685b763419b6809dc0783c9f))
* MO.3 — system health section in dashboard sidebar ([73af163](https://github.com/alex-lik/NewsParser/commit/73af163ab7e8b4073e0c64521aa06b7538b5875e))
* MO.4 — alert integration in fetcher, post_generator, poster ([9ccf68b](https://github.com/alex-lik/NewsParser/commit/9ccf68ba9f6484c5735ee25751bff2c7d279e04a))
* PQ.1 — priority-based publisher queue ([491e12d](https://github.com/alex-lik/NewsParser/commit/491e12d3d4698ec88376b09f6ba6826d340d1df2))
* PQ.2 — priority calculation algorithm ([f063340](https://github.com/alex-lik/NewsParser/commit/f063340edd4dca2754eddfa58b41d848b98638b6))
* PQ.3 — approve_and_schedule function ([89e4405](https://github.com/alex-lik/NewsParser/commit/89e4405cb11610487ede50083d2a14be5acfb621))
* PV.1 — post hallucination validator ([fa3a5ea](https://github.com/alex-lik/NewsParser/commit/fa3a5ea6d874f8eb5fc509aa218122d7af633e66))
* PV.3 — validation integration in post_generator ([31c660b](https://github.com/alex-lik/NewsParser/commit/31c660b8bbeaaea18c2d144fd0283d89265c2fdb))
* PV.4 — validation issues warning in dashboard ([578ab6e](https://github.com/alex-lik/NewsParser/commit/578ab6e19b79438faeabe3e026e98ce49501a025))
* S.1 — styles table schema and FK in topics ([4a8ea81](https://github.com/alex-lik/NewsParser/commit/4a8ea8119d6cbe7431759f3aa0318b7b593f9992))
* S.2 — style_manager.py CRUD for styles ([dd3a4d7](https://github.com/alex-lik/NewsParser/commit/dd3a4d7db61798953ad17821a14686742f8ea508))
* S.3 — style-based post generation ([453b0f5](https://github.com/alex-lik/NewsParser/commit/453b0f5d694f5cbfda12cd95145d9ee51046c5d7))
* S.4 — style editor tab in dashboard ([baf3544](https://github.com/alex-lik/NewsParser/commit/baf3544affe603b8205680bb3692a82963ecf0b2))
* S.5 — admin bot style commands ([a6517c6](https://github.com/alex-lik/NewsParser/commit/a6517c6b773000d940b8909490c92277d2a11f2f))
* S.6 — 5 style prompt templates + seed script ([449a06f](https://github.com/alex-lik/NewsParser/commit/449a06fedd7136ef5d6f1f4da7eec9ea43f6dba5))
* SC.1 — DB migration for credibility tier columns ([9d08dee](https://github.com/alex-lik/NewsParser/commit/9d08dee8b3fe9292a996859f118b70a149f3951c))
* SC.2 — store source_tier on article insert ([8ba2157](https://github.com/alex-lik/NewsParser/commit/8ba2157530e9f36b35dfcd8501ef9d16fdd81b83))
* SC.3+SC.4 — tier-based generation and moderation ([585946c](https://github.com/alex-lik/NewsParser/commit/585946ca72e2dfccfed60087f580e1a148c77176))
* TC.2+TC.3 — темы и классификатор ([03b3ef9](https://github.com/alex-lik/NewsParser/commit/03b3ef9437f3eebe0dade6b15e6e1f635fb2a059))
* TC.4 — topic-based channel routing in poster ([32ac98b](https://github.com/alex-lik/NewsParser/commit/32ac98b6447c362d048f30be9018424010c35e38))
* TC.5 — dashboard topics tab and filter ([fb2b856](https://github.com/alex-lik/NewsParser/commit/fb2b856d40d7aa936303c89e7fc43608beb940ce))
* TC.6 — topic add/edit form in dashboard ([f6eb7ee](https://github.com/alex-lik/NewsParser/commit/f6eb7ee8a5391ec1dd21adf524f431ec18a429db))
* фаза 1 — RSS fetch + trafilatura + SQLite + dedup + Streamlit dashboard ([f58df0a](https://github.com/alex-lik/NewsParser/commit/f58df0a129841620b818e25ae963e43a43ed41ee))
* Фаза 1.7 — docker compose build + test ([909ecda](https://github.com/alex-lik/NewsParser/commit/909ecda370907ade5fd9aa4cbef5cecd24761ee6))
* Фаза 1+.1 — улучшить dashboard.py ([c08271a](https://github.com/alex-lik/NewsParser/commit/c08271a72905ae48d6db6f8b097d6f626348297d))
* Фаза 1+.2 — APScheduler авто-парсинг ([aab9fc1](https://github.com/alex-lik/NewsParser/commit/aab9fc137f333b26b4008dfbea8e37b57341934e))
* Фаза 1+.3 — интеграция scheduler в main.py ([f79b1d1](https://github.com/alex-lik/NewsParser/commit/f79b1d1f32de2a6c53c43bdb8730831bc1183118))
* Фаза 2.2 — векторный поиск deduper.py + embedder ([bda3b4d](https://github.com/alex-lik/NewsParser/commit/bda3b4dc71f872c176f8d397bbdeb60def95cf98))
* Фаза 2.3 — Groq LLM judge ([522d136](https://github.com/alex-lik/NewsParser/commit/522d1362fa575da8c9868c9887741ffe79c7abc7))
* Фаза 3.1 — src/post_generator.py (Groq LLM) ([8acf470](https://github.com/alex-lik/NewsParser/commit/8acf4709ddbf4540e91ea4ad2b7bfd3102479d5a))
* Фаза 3.2 — poster.py авто-публикация ([9113a9a](https://github.com/alex-lik/NewsParser/commit/9113a9a161645181998d7926cc32008c38e591f7))
* Фаза 3.3 — scheduler полный авто-цикл ([e3636c1](https://github.com/alex-lik/NewsParser/commit/e3636c188d425053a9b777620827a11cbb7ba523))
* Фаза 3.4 — гибридная система approval ([12dab31](https://github.com/alex-lik/NewsParser/commit/12dab3187b1a9582dc6d845b64f40e1767e8ea93))


### Bug Fixes

* TC.4 — publish_article fallback to TG_CHANNEL_ID ([ac21a8a](https://github.com/alex-lik/NewsParser/commit/ac21a8ac878a34f1d09dcae1d10e75983ce878f4))
* код-ревью — исправление P0/P1 проблем (раунды 1 и 2) ([2bf7008](https://github.com/alex-lik/NewsParser/commit/2bf700865f4a11a2f93788b3338dd42bb88e9eb5))
* порог векторной дедупы 0.18→0.12 + LIMIT 20→5 ([8a1426c](https://github.com/alex-lik/NewsParser/commit/8a1426cca28ce9af0fed8e983a05379629d5a74d))
* убрать debug-мусор, разнести rss/tg по --source, добавить telethon в deps ([02d6215](https://github.com/alex-lik/NewsParser/commit/02d62152182e52e0476aa0c3781fe0cea751e657))
