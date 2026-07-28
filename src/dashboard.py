"""Streamlit moderation dashboard for NewsParser."""

import hashlib
import hmac
import html
import json
import os
import sys
from datetime import datetime, timezone

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

from src.db import (
    approve_article,
    get_articles_for_review,
    get_conn,
    get_sources,
    mark_as_duplicate,
)
from src.fetcher import fetch_and_save
from src.deduper import mark_duplicates
from src import style_manager
from src.analytics import get_basic_stats, get_posts_by_topic, get_top_sources, get_daily_activity
from src.poster import publish_article as _publish_article
from src.post_generator import generate_post as _generate_post
from src.db import save_generated_post
from src import moderation_settings as mod_settings
from src import auto_moderator

# ── Auth config ───────────────────────────────────────────────────────────────
AUTH_USERNAME = os.environ.get("AUTH_USERNAME", "")


def _get_password_hash() -> str:
    """Recompute hash each call so env changes in runtime are picked up."""
    pw = os.environ.get("AUTH_PASSWORD", "")
    return hashlib.sha256(pw.encode()).hexdigest() if pw else ""


def _check_password() -> bool:
    """Check if the user is authenticated via session state."""
    pw_hash = _get_password_hash()
    if not AUTH_USERNAME or not pw_hash:
        st.error("❌ Авторизация не настроена. Добавьте AUTH_USERNAME и AUTH_PASSWORD в .env")
        return False

    if st.session_state.get("authenticated"):
        return True

    st.markdown("""
    <style>
    .stApp { max-width: 400px; margin: 12vh auto; }
    .login-title { text-align: center; font-size: 1.8em; margin-bottom: 1em; }
    </style>
    <div class="login-title">📰 News Aggregator</div>
    """, unsafe_allow_html=True)

    with st.form("login_form"):
        username = st.text_input("Логин", placeholder="Имя пользователя")
        password = st.text_input("Пароль", type="password", placeholder="••••••••")
        submitted = st.form_submit_button("Войти", type="primary", use_container_width=True)

        if submitted:
            user_ok = hmac.compare_digest(username.encode(), AUTH_USERNAME.encode())
            pass_ok = hmac.compare_digest(
                hashlib.sha256(password.encode()).hexdigest().encode(),
                pw_hash.encode(),
            )
            if user_ok and pass_ok:
                st.session_state["authenticated"] = True
                st.rerun()
            else:
                st.error("Неверный логин или пароль")

    return False

SOURCE_COLORS = {
    "BBC Ukrainian": "#E3F2FD",
    "УНИАН": "#FFEBEE",
    "Украинская правда": "#FFF8E1",
    "Reuters World": "#F5F5F5",
    "Deutsche Welle": "#E0F7FA",
    "Европейская правда": "#E8F5E9",
    "Радио Свобода": "#FFF3E0",
    "Интерфакс-Украина": "#F3E5F5",
    "ЛIГАБiзнесIнформ": "#E0F2F1",
    "Слово i Дiло": "#FCE4EC",
}

DEFAULT_SOURCE_COLOR = "#F5F5F5"


def _generate_post_with_feedback(article: dict, feedback: str) -> str | None:
    """Regenerate a post, optionally incorporating user feedback.

    Feedback is injected into the article's content_clean as a [USER FEEDBACK]
    prefix so the LLM sees it without us having to thread it through the prompt
    template machinery. Empty feedback = plain generate_post.
    """
    from src.post_generator import generate_post
    if feedback:
        art2 = dict(article)
        original = art2.get("content_clean", "")
        art2["content_clean"] = (
            f"[USER FEEDBACK FROM PREVIOUS ATTEMPT: {feedback}]\n\n{original}"
        )
        return generate_post(art2)
    return generate_post(article)


def _source_badge_html(name: str) -> str:
    color = SOURCE_COLORS.get(name, DEFAULT_SOURCE_COLOR)
    # HTML-escape the name to prevent XSS if DB ever contains malicious data
    safe_name = html.escape(name)
    return (
        f'<span class="article-source-badge" style="background-color:{color};'
        f'color:#000000;'
        f'padding:2px 8px;border-radius:4px;'
        f'font-size:0.85em;font-weight:600;'
        f'display:inline-block;margin-right:4px;">'
        f"{safe_name}</span>"
    )


def _validate_source_url(url: str) -> str | None:
    """SSRF guard for source RSS URLs. Returns error message or None if safe."""
    if not url:
        return "URL пустой"
    try:
        from urllib.parse import urlparse
        parsed = urlparse(url)
    except Exception as e:
        return f"Некорректный URL: {e}"
    if parsed.scheme not in ("http", "https"):
        return f"Схема {parsed.scheme!r} не разрешена (только http/https)"
    host = (parsed.hostname or "").lower()
    # Block loopback + link-local (AWS metadata 169.254.x.x) + common private nets
    try:
        import ipaddress
        ip = ipaddress.ip_address(host)
        if ip.is_loopback or ip.is_link_local or ip.is_private or ip.is_reserved:
            return f"IP {host!r} заблокирован (SSRF)"
    except ValueError:
        # not an IP literal — it's a hostname; do string-based blocklist
        blocked_hosts = {"localhost", "ip6-localhost", "ip6-loopback"}
        if host in blocked_hosts or host.endswith(".internal") or host.endswith(".local"):
            return f"Хост {host!r} заблокирован (SSRF)"
    return None


def _get_all_topics() -> list[dict]:
    """Fetch all topics from the database."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT id, name, display_name, channel_id, keywords, priority, active, style_id "
            "FROM topics ORDER BY priority, name"
        ).fetchall()
    return list(rows)


def _get_articles_for_review_filtered(topic_ids: list[int]) -> list[dict]:
    """Fetch articles for review filtered by topic IDs via article_topics."""
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT DISTINCT a.*, s.name AS source_name
               FROM articles a
               JOIN sources s ON a.source_id = s.id
               JOIN article_topics at ON a.id = at.article_id
               WHERE a.is_duplicate = FALSE
                 AND a.posted = FALSE
                 AND at.topic_id = ANY(%s)
               ORDER BY a.published_at DESC
               LIMIT 50""",
            (topic_ids,),
        ).fetchall()
    return list(rows)


def _get_articles_for_review() -> list[dict]:
    """Fetch articles for review (no filter)."""
    return get_articles_for_review()


st.set_page_config(page_title="News Aggregator — Модерация", layout="wide")

# ── Auth guard ────────────────────────────────────────────────────────────────
if not _check_password():
    st.stop()

# ── Custom CSS для совместимости тем ──────────────────────────────────────────
st.markdown("""
<style>
/* Принудительный цвет текста для всех элементов — решает white-on-white */
.stApp, .stMarkdown, .stText, div, p, h1, h2, h3, h4, h5, h6,
.stDataFrame, .stTable, [data-testid="stColumn"], [data-testid="column"] {
    color: inherit !important;
}
/* Прозрачный фон для source badges */
div:has(> span[style*="background-color"]) {
    background: transparent !important;
}
/* Стили для источников: гарантируем читаемый ТЕКСТ (background остаётся
   inline — задаётся по имени источника через SOURCE_COLORS).
   !important нужен, иначе правило color: inherit !important выше
   перебивает inline color:#000. */
.article-source-badge {
    color: #000000 !important;
    padding: 2px 8px !important;
    border-radius: 4px !important;
    font-size: 0.85em !important;
    font-weight: 600 !important;
    display: inline-block !important;
    margin-right: 4px !important;
}
.article-source-badge * {
    color: #000000 !important;
}
/* data_editor тёмный текст на любом фоне */
[data-testid="stDataFrame"] td {
    color: #31333F !important;
}
/* Sidebar — белый текст на тёмном фоне */
[data-testid="stSidebar"] .stMarkdown, [data-testid="stSidebar"] p, [data-testid="stSidebar"] span {
    color: #fafafa !important;
}
</style>
""", unsafe_allow_html=True)

st.title("📰 News Aggregator — Модерация")

tab_moderation, tab_topics, tab_styles, tab_clusters, tab_sources, tab_analytics, tab_modstats, tab_settings = st.tabs([
    "Модерация", "Темы и каналы", "Стили шаблонов", "Кластеры", "Источники", "Аналитика", "Статистика модерации", "⚙️ Настройки"
])

# ── Модерация tab ──────────────────────────────────────────────────────────────
with tab_moderation:
    col_scrape, col_dedup = st.columns(2)
    with col_scrape:
        if st.button("🔄 Спарсить новые новости", use_container_width=True):
            progress_bar = st.progress(0.0, text="Готовлюсь…")
            status = st.status("Идёт парсинг…", expanded=True)
            try:
                def _fetch_cb(p: float, msg: str) -> None:
                    progress_bar.progress(min(max(p, 0.0), 1.0), text=msg)

                fetch_and_save(progress_cb=_fetch_cb)

                status.update(label="Парсинг RSS завершён, проверяю дубликаты…")
                def _dedup_cb(p: float, msg: str) -> None:
                    # dedup runs after fetch (which already reached 1.0), so shift to 0..0.1
                    progress_bar.progress(min(0.9 + p * 0.1, 1.0), text=msg)

                mark_duplicates(progress_cb=_dedup_cb)
                status.update(label="✅ Готово", state="complete")
            except Exception as e:
                status.update(label=f"❌ Ошибка: {e}", state="error")
                st.error(f"❌ Ошибка при парсинге: {e}")
            st.rerun()
    with col_dedup:
        if st.button("🔍 Проверить дубликаты", use_container_width=True):
            progress_bar = st.progress(0.0, text="Готовлюсь…")
            status = st.status("Идёт дедупликация…", expanded=True)
            try:
                mark_duplicates(progress_cb=lambda p, msg: progress_bar.progress(p, text=msg))
                status.update(label="✅ Дедупликация завершена", state="complete")
            except Exception as e:
                status.update(label=f"❌ Ошибка: {e}", state="error")
                st.error(f"❌ Ошибка дедупликации: {e}")
            st.rerun()

    st.divider()

    # Topic filter
    all_topics = _get_all_topics()
    topic_display_names = [t["display_name"] for t in all_topics]
    topic_id_map = {t["display_name"]: t["id"] for t in all_topics}

    selected_topics = st.multiselect(
        "Фильтр по темам",
        options=topic_display_names,
        default=[],
        key="topic_filter",
    )

    if selected_topics:
        topic_ids = [topic_id_map[name] for name in selected_topics]
        articles = _get_articles_for_review_filtered(topic_ids)
    else:
        articles = _get_articles_for_review()

    if not articles:
        st.info("Нет статей для модерации.")
    for art in articles:
        with st.container(border=True):
            st.markdown(f"**{art['title']}**")
            source = art.get("source_name", "—")
            published = art.get("published_at", "—")
            st.markdown(
                _source_badge_html(source) + f"&nbsp; Дата: {html.escape(str(published))}",
                unsafe_allow_html=True,
            )
            # Show validation warning if present
            validation_issues = art.get("validation_issues")
            if validation_issues:
                try:
                    issues_list = json.loads(validation_issues) if isinstance(validation_issues, str) else validation_issues
                    if issues_list:
                        st.warning("⚠️ " + "; ".join(issues_list) if isinstance(issues_list, list) else f"⚠️ {validation_issues}")
                except (json.JSONDecodeError, TypeError):
                    st.warning(f"⚠️ {validation_issues}")
            full_text = art.get("content_clean") or ""
            preview = full_text[:200]
            if preview:
                st.text(preview + ("..." if len(full_text) > 200 else ""))
            if full_text:
                with st.expander("▶️ Читать полностью"):
                    st.write(full_text)
            url = art.get("url", "")
            if url:
                st.markdown(f"[Открыть статью]({url})")
            col_approve, col_dup = st.columns(2)
            with col_approve:
                settings = mod_settings.get_settings()
                preview_mode = settings["preview_mode_enabled"]
                # LLM auto-moderation hint (only shown if enabled)
                if settings["auto_moderation_enabled"] and art.get("source_tier", 3) >= settings["auto_moderation_min_tier"]:
                    if st.button("🤖 LLM-проверка", key=f"llm_check_{art['id']}", use_container_width=True):
                        with st.spinner("LLM проверяет статью..."):
                            verdict = auto_moderator.moderate_article(art)
                        if verdict["verdict"] == "approve":
                            st.success(f"✅ LLM: одобрить ({verdict['confidence']:.0%}). {verdict['reason']}")
                        elif verdict["verdict"] == "reject":
                            st.error(f"❌ LLM: отклонить ({verdict['confidence']:.0%}). {verdict['reason']}")
                        else:
                            st.warning(f"⚠️ LLM: не уверен. {verdict['reason']}")
                if preview_mode:
                    preview_key = f"preview_{art['id']}"
                    if st.button("✍️ Подготовить к публикации", key=f"prepare_{art['id']}", use_container_width=True):
                        st.session_state[preview_key] = "loading"
                        st.rerun()
                else:
                    # Old single-click approve flow (when preview disabled)
                    if st.button("✅ Одобрить и опубликовать", key=f"approve_{art['id']}", use_container_width=True):
                        with st.spinner("Генерация и публикация..."):
                            post_text = _generate_post(art)
                            if post_text:
                                save_generated_post(art["id"], post_text)
                                art_dict = dict(art)
                                art_dict["generated_post_text"] = post_text
                                ok = _publish_article(art_dict)
                                if ok:
                                    st.success("✅ Опубликовано")
                                else:
                                    st.warning("⚠️ Публикация не удалась")
                            else:
                                st.error("❌ Не удалось сгенерировать пост")
                        st.rerun()
            with col_dup:
                if st.button("❌ Дубль", key=f"dub_{art['id']}", use_container_width=True):
                    mark_as_duplicate(art["id"])
                    st.rerun()

            # ── Preview / edit / publish flow ─────────────────────────────────
            if st.session_state.get(preview_key) == "loading":
                st.session_state[preview_key] = "editing"
                with st.spinner("Генерация поста..."):
                    post_text = _generate_post(art)
                if not post_text:
                    st.error("❌ Не удалось сгенерировать пост")
                    st.session_state[preview_key] = "error"
                    st.rerun()
                try:
                    save_generated_post(art["id"], post_text)
                except Exception as e:
                    st.error(f"❌ Ошибка сохранения: {e}")
                    st.session_state[preview_key] = "error"
                    st.rerun()
                st.session_state[f"post_{art['id']}"] = post_text
                st.rerun()

            if st.session_state.get(preview_key) == "editing":
                st.divider()
                st.markdown("**📝 Предпросмотр поста (можно редактировать):**")
                post_key = f"post_{art['id']}"
                edited_post = st.text_area(
                    "Текст поста",
                    value=st.session_state.get(post_key, ""),
                    height=240,
                    key=f"editor_{art['id']}",
                )
                # Auto-save edits to the same session_state key
                st.session_state[post_key] = edited_post

                feedback_key = f"feedback_{art['id']}"
                feedback = st.text_input(
                    "💬 Что не нравится? (для регенерации)",
                    key=feedback_key,
                    placeholder="например: слишком формально, добавь эмодзи, перепиши первый абзац",
                )

                bcol1, bcol2, bcol3 = st.columns(3)
                with bcol1:
                    if st.button("✅ Опубликовать", key=f"pub_{art['id']}", type="primary", use_container_width=True):
                        art_dict = dict(art)
                        art_dict["generated_post_text"] = edited_post
                        # Persist any final edits before publishing
                        try:
                            save_generated_post(art["id"], edited_post)
                        except Exception as e:
                            st.error(f"❌ Ошибка сохранения: {e}")
                            st.stop()
                        with st.spinner("Публикация в канале..."):
                            try:
                                ok = _publish_article(art_dict)
                            except Exception as e:
                                st.error(f"❌ Публикация упала: {e}")
                                st.stop()
                        if ok:
                            st.success("✅ Опубликовано в канале!")
                            st.session_state[preview_key] = "published"
                        else:
                            st.warning("⚠️ Не удалось опубликовать")
                with bcol2:
                    if st.button("🔄 Регенерировать", key=f"regen_{art['id']}", use_container_width=True):
                        # Build a feedback-augmented prompt
                        art_for_regen = dict(art)
                        if feedback:
                            art_for_regen["_user_feedback"] = feedback
                        with st.spinner("Регенерация..."):
                            new_text = _generate_post_with_feedback(art_for_regen, feedback)
                        if new_text:
                            st.session_state[post_key] = new_text
                            try:
                                save_generated_post(art["id"], new_text)
                            except Exception:
                                pass
                            st.success("♻️ Пост перегенерирован")
                            st.rerun()
                        else:
                            st.error("❌ Не удалось перегенерировать")
                with bcol3:
                    if st.button("❌ Отклонить", key=f"rej_{art['id']}", use_container_width=True):
                        from src.db import set_approval_status
                        set_approval_status(art["id"], "rejected")
                        st.session_state[preview_key] = "rejected"
                        st.info("Статья отклонена")
                        st.rerun()

# ── Темы и каналы tab ──────────────────────────────────────────────────────────
with tab_topics:
    st.subheader("Добавить / редактировать тему")

    if "edit_topic_id" not in st.session_state:
        st.session_state["edit_topic_id"] = None
    if "edit_topic_data" not in st.session_state:
        st.session_state["edit_topic_data"] = {}

    _edit_id = st.session_state["edit_topic_id"]
    _ed = st.session_state["edit_topic_data"]

    if _edit_id is not None:
        st.info(f"Редактирование темы ID {_edit_id}. Нажмите «Отмена» для возврата к добавлению.")

    with st.form("topic_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        with c1:
            name = st.text_input("Название (topic code, Latin)", value=_ed.get("name", ""))
        with c2:
            display_name = st.text_input("Отображаемое имя", value=_ed.get("display_name", ""))
        c3, c4 = st.columns(2)
        with c3:
            channel_id = st.text_input("Канал Telegram (@ или ID)", value=_ed.get("channel_id", ""))
        with c4:
            priority = st.number_input("Приоритет (1–10)", min_value=1, max_value=10, value=int(_ed.get("priority", 3)))
        keywords = st.text_input("Ключевые слова (через запятую)", value=_ed.get("keywords", ""))
        active = st.checkbox("Активна", value=bool(_ed.get("active", True)))

        form_cols = st.columns(2)
        with form_cols[0]:
            submitted = st.form_submit_button(
                "Обновить тему" if _edit_id is not None else "Добавить тему",
                use_container_width=True,
            )
        with form_cols[1]:
            cancel_edit = st.form_submit_button("Отмена", use_container_width=True) if _edit_id is not None else False

    if _edit_id is not None and cancel_edit:
        st.session_state["edit_topic_id"] = None
        st.session_state["edit_topic_data"] = {}
        st.rerun()

    if submitted:
        if not name or not display_name:
            st.error("Название и отображаемое имя обязательны.")
        else:
            with get_conn() as conn:
                try:
                    if _edit_id is not None:
                        conn.execute(
                            """UPDATE topics
                               SET name=%s, display_name=%s, channel_id=%s,
                                   priority=%s, keywords=%s, active=%s
                               WHERE id=%s""",
                            (name, display_name, channel_id or None, priority, keywords or None, active, _edit_id),
                        )
                        st.success(f"Тема «{display_name}» обновлена.")
                    else:
                        conn.execute(
                            """INSERT INTO topics (name, display_name, channel_id, priority, keywords, active)
                               VALUES (%s, %s, %s, %s, %s, %s)""",
                            (name, display_name, channel_id or None, priority, keywords or None, active),
                        )
                        st.success(f"Тема «{display_name}» добавлена.")
                    st.session_state["edit_topic_data"] = {}
                    st.rerun()
                except Exception as e:
                    st.error(f"Ошибка: {e}")

    st.divider()
    st.subheader("Все темы")

    all_topics = _get_all_topics()

    if not all_topics:
        st.info("Темы не найдены в базе данных.")
    else:
        for t in all_topics:
            row_cols = st.columns([6, 1])
            with row_cols[0]:
                st.markdown(
                    f"**{t['display_name']}** ({t['name']}) — приоритет {t['priority']} "
                    f"— {'✅' if t['active'] else '❌'} "
                    f"— канал: {t['channel_id'] or '—'}"
                )
            with row_cols[1]:
                if st.button("✏️ Edit", key=f"edit_{t['id']}"):
                    st.session_state["edit_topic_id"] = t["id"]
                    st.session_state["edit_topic_data"] = {
                        "name": t["name"],
                        "display_name": t["display_name"],
                        "channel_id": t["channel_id"] or "",
                        "priority": t["priority"],
                        "keywords": t["keywords"] or "",
                        "active": t["active"],
                    }
                    st.rerun()

        st.divider()
        topics_for_table = [
            {
                "ID": t["id"],
                "Название": t["name"],
                "Отображаемое имя": t["display_name"],
                "Channel ID": t["channel_id"] or "—",
                "Ключевые слова": t["keywords"] or "—",
                "Приоритет": t["priority"],
                "Активна": "✅" if t["active"] else "❌",
            }
            for t in all_topics
        ]
        st.dataframe(topics_for_table, use_container_width=True)

# ── Стили шаблонов tab ────────────────────────────────────────────────────────
with tab_styles:
    st.subheader("Стили шаблонов")
    st.info(
        "**Как применяются стили:**\n\n"
        "1. При генерации поста сначала ищется стиль, привязанный к теме статьи "
        "(`topics.style_id`).\n"
        "2. Если у статьи несколько тем — берётся стиль темы с наивысшим `priority`.\n"
        "3. Если ни одна тема не имеет стиля — используется **стиль по умолчанию** "
        "(настраивается во вкладке «⚙️ Настройки»).\n"
        "4. Если и он не задан — встроенный SYSTEM_PROMPT.\n\n"
        "Стиль управляет: системным промптом, temperature, max_tokens, "
        "editorial_rules (видны при редактировании)."
    )

    st.divider()
    st.subheader("Создать новый стиль")

    with st.form("new_style_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        with c1:
            new_name = st.text_input("Название (код)", key="new_style_name")
        with c2:
            new_display_name = st.text_input("Отображаемое имя", key="new_style_display_name")
        new_prompt_template = st.text_area("Шаблон промпта", key="new_style_prompt")
        c3, c4 = st.columns(2)
        with c3:
            new_temperature = st.slider("Temperature", 0.0, 1.0, 0.3, 0.1, key="new_style_temp")
        with c4:
            new_max_tokens = st.number_input("Max tokens", 100, 4000, 1100, key="new_style_max_tokens")
        new_editorial_rules = st.text_area("Правила редактирования", key="new_style_rules")
        new_description = st.text_input("Описание", key="new_style_desc")

        if st.form_submit_button("Добавить", use_container_width=True):
            if not new_name or not new_display_name:
                st.error("Название и отображаемое имя обязательны.")
            else:
                style_manager.create_style(
                    name=new_name,
                    display_name=new_display_name,
                    prompt_template=new_prompt_template,
                    temperature=new_temperature,
                    max_tokens=new_max_tokens,
                    editorial_rules=new_editorial_rules,
                    description=new_description,
                )
                st.success(f"Стиль «{new_display_name}» создан.")
                st.rerun()

    st.divider()
    st.subheader("Все стили")

    all_styles = style_manager.get_all_styles()

    if not all_styles:
        st.info("Стили не найдены.")
    else:
        if "open_style_expander" not in st.session_state:
            st.session_state["open_style_expander"] = None

        for s in all_styles:
            is_open = st.session_state["open_style_expander"] == s["id"]
            with st.expander(f"{s['display_name']} (v{s.get('version', '?')})", expanded=is_open):
                f1, f2 = st.columns(2)
                with f1:
                    s_name = st.text_input("Название (код)", value=s["name"], key=f"s_name_{s['id']}")
                with f2:
                    s_display_name = st.text_input("Отображаемое имя", value=s["display_name"], key=f"s_disp_{s['id']}")
                s_prompt = st.text_area("Шаблон промпта", value=s["prompt_template"] or "", key=f"s_prompt_{s['id']}")
                t1, t2 = st.columns(2)
                with t1:
                    s_temp = st.slider("Temperature", 0.0, 1.0, float(s["temperature"] or 0.3), 0.1, key=f"s_temp_{s['id']}")
                with t2:
                    s_max = st.number_input("Max tokens", 100, 4000, int(s["max_tokens"] or 1100), key=f"s_max_{s['id']}")
                s_rules = st.text_area("Правила редактирования", value=s["editorial_rules"] or "", key=f"s_rules_{s['id']}")
                s_desc = st.text_input("Описание", value=s["description"] or "", key=f"s_desc_{s['id']}")

                if st.button("Сохранить", key=f"s_save_{s['id']}", use_container_width=True):
                    style_manager.update_style(
                        s["id"],
                        name=s_name,
                        display_name=s_display_name,
                        prompt_template=s_prompt,
                        temperature=s_temp,
                        max_tokens=s_max,
                        editorial_rules=s_rules,
                        description=s_desc,
                    )
                    st.success(f"Стиль «{s_display_name}» обновлён.")
                    st.rerun()

# ── Кластеры tab ──────────────────────────────────────────────────────────────
with tab_clusters:
    st.subheader("🧩 Кластеры событий")
    st.info(
        "**Что это:** Когда несколько источников пишут про одно и то же событие "
        "(например, «Зеленский встретился с Макроном» — УНИАН, УП, BBC, Reuters), "
        "система объединяет их в один **кластер**.\n\n"
        "**Зачем:** Чтобы не публиковать 5 одинаковых постов в канал. "
        "Публикуется только **каноническая** статья кластера (выбирается автоматически), "
        "остальные скрываются.\n\n"
        "**Алгоритм:** Сначала делается embedding (векторное представление) "
        "текста через OpenAI API, потом близкие по смыслу статьи "
        "(cosine similarity) объединяются через DBSCAN.\n\n"
        "**Что здесь можно:** посмотреть кластеры, увидеть какая статья каноническая, "
        "переназначить каноничность вручную (кнопка «Сделать канонической»)."
    )
    st.divider()
    if "clusters_initialized" not in st.session_state:
        st.session_state["clusters_initialized"] = True

    with get_conn() as conn:
        clusters = list(
            conn.execute("SELECT * FROM event_clusters ORDER BY created_at DESC").fetchall()
        )

    if not clusters:
        st.info("Нет кластеров.")
    else:
        for cluster in clusters:
            with st.expander(f"{cluster['title']} ({cluster['cluster_size']} статей)"):
                with get_conn() as conn:
                    articles = list(
                        conn.execute(
                            """SELECT a.id, a.title, a.is_canonical, a.published_at,
                                      s.name AS source_name
                               FROM articles a
                               JOIN sources s ON a.source_id = s.id
                               WHERE a.event_cluster_id = %s
                               ORDER BY a.is_canonical DESC, a.published_at ASC""",
                            (cluster["id"],),
                        ).fetchall()
                    )

                if not articles:
                    st.caption("Нет статей в этом кластере.")
                else:
                    for art in articles:
                        canonical_mark = "✅" if art["is_canonical"] else ""
                        cols = st.columns([4, 2, 2, 1, 2])
                        with cols[0]:
                            st.markdown(f"**{art['title']}**")
                        with cols[1]:
                            st.markdown(art["source_name"] or "—")
                        with cols[2]:
                            st.markdown(str(art["published_at"]) if art["published_at"] else "—")
                        with cols[3]:
                            if canonical_mark:
                                st.markdown(canonical_mark)
                        with cols[4]:
                            if not art["is_canonical"]:
                                if st.button(
                                    "Сделать канонической",
                                    key=f"make_canonical_{art['id']}",
                                    use_container_width=True,
                                ):
                                    with get_conn() as conn:
                                        conn.execute(
                                            "UPDATE articles SET is_canonical = FALSE WHERE event_cluster_id = %s",
                                            (cluster["id"],),
                                        )
                                        conn.execute(
                                            "UPDATE articles SET is_canonical = TRUE WHERE id = %s",
                                            (art["id"],),
                                        )
                                    st.rerun()
                        st.divider()

# ── Источники tab ──────────────────────────────────────────────────────────────
with tab_sources:
    st.subheader("Управление источниками")

    if "sources_editor_data" not in st.session_state:
        with get_conn() as conn:
            rows = list(conn.execute("SELECT * FROM sources ORDER BY name").fetchall())
            st.session_state.sources_editor_data = rows

    sources = st.session_state.sources_editor_data
    if not sources:
        st.info("Нет источников.")
    else:
        # Prepare data for the editor
        editor_data = []
        for s in sources:
            editor_data.append({
                "id": s["id"],
                "name": s["name"],
                "rss_url": s["rss_url"],
                "credibility_tier": s["credibility_tier"],
                "trust_score": s["trust_score"],
                "category": s["category"],
                "notes": s["notes"],
                "active": s["active"],
                "schedule_cron": s.get("schedule_cron") or "",
                "schedule_enabled": s.get("schedule_enabled", True),
            })

        edited_df = st.data_editor(
            editor_data,
            column_config={
                "id": st.column_config.NumberColumn("ID", disabled=True),
                "name": "Название",
                "rss_url": "RSS URL",
                "credibility_tier": st.column_config.NumberColumn("Уровень доверия", min_value=1, max_value=5, step=1),
                "trust_score": st.column_config.NumberColumn("Оценка доверия", min_value=0.0, max_value=10.0, step=0.1, format="%.1f"),
                "category": "Категория",
                "notes": "Заметки",
                "active": st.column_config.CheckboxColumn("Активен"),
                "schedule_cron": st.column_config.TextColumn(
                    "Cron (5 полей: min hour day month weekday)",
                    help="Пусто = использовать общий крон. Примеры: '*/15 * * * *', '0 9 * * *'",
                    placeholder="*/15 * * * *",
                ),
                "schedule_enabled": st.column_config.CheckboxColumn("Расписание активно", default=True),
            },
            hide_index=True,
            use_container_width=True,
            key="sources_editor",
        )

        if st.button("Сохранить изменения", type="primary", use_container_width=True):
            with get_conn() as conn:
                errors = 0
                for row in edited_df:
                    rss_url = (row.get("rss_url") or "").strip()
                    err = _validate_source_url(rss_url)
                    if err:
                        st.error(f"ID={row.get('id')}: {err}")
                        errors += 1
                        continue

                    # Validate cron — 5 fields, all integers or wildcards
                    cron_str = (row.get("schedule_cron") or "").strip() or None
                    if cron_str:
                        import re as _re
                        cron_ok = _re.match(r"^[\d\*\/\,\-\s]+$", cron_str)
                        if not cron_ok or len(cron_str.split()) != 5:
                            st.error(
                                f"ID={row.get('id')}: некорректный cron '{cron_str}'. "
                                f"Нужно 5 полей (min hour day month weekday), например '*/15 * * * *'."
                            )
                            errors += 1
                            continue

                    try:
                        conn.execute(
                            """UPDATE sources
                               SET name = %s, rss_url = %s, credibility_tier = %s,
                                   trust_score = %s, category = %s, notes = %s,
                                   active = %s,
                                   schedule_cron = %s,
                                   schedule_enabled = %s
                               WHERE id = %s""",
                            (
                                row["name"],
                                rss_url,
                                row["credibility_tier"],
                                row["trust_score"],
                                row["category"],
                                row["notes"],
                                row["active"],
                                cron_str,
                                row["schedule_enabled"],
                                row["id"],
                            ),
                        )
                    except Exception as e:
                        errors += 1
                        st.error(f"Ошибка обновления источника #{row.get('id', '?')}: {e}")
            if errors == 0:
                st.success(f"✅ Все {len(edited_df)} источников сохранены.")
                st.rerun()
            else:
                st.warning(f"Сохранено с {errors} ошибками.")

# ── Аналитика tab ──────────────────────────────────────────────────────────────
with tab_analytics:
    st.subheader("Аналитика")
    days = st.slider("Период (дней)", min_value=3, max_value=30, value=7)
    col1, col2, col3, col4 = st.columns(4)
    try:
        stats = get_basic_stats(days)
        col1.metric("Всего статей", stats.get("total_articles", 0))
        col2.metric("Опубликовано", stats.get("published", 0))
        col3.metric("Дубликаты", stats.get("duplicates", 0))
        col4.metric("Ожидают", stats.get("pending", 0))
    except Exception as e:
        st.error(f"Ошибка загрузки статистики: {e}")

    st.subheader("По темам")
    try:
        topics = get_posts_by_topic(days)
        if topics:
            st.dataframe(topics, use_container_width=True)
        else:
            st.info("Нет данных по темам за выбранный период.")
    except Exception as e:
        st.error(f"Ошибка загрузки тем: {e}")

    st.subheader("Топ источников")
    try:
        sources = get_top_sources(days)
        if sources:
            st.dataframe(sources, use_container_width=True)
        else:
            st.info("Нет данных по источникам.")
    except Exception as e:
        st.error(f"Ошибка загрузки источников: {e}")

    st.subheader("Активность по дням")
    try:
        daily = get_daily_activity(days)
        if daily:
            st.bar_chart(
                data={d["date"]: d["count"] for d in daily},
                use_container_width=True,
            )
        else:
            st.info("Нет данных по дням.")
    except Exception as e:
        st.error(f"Ошибка загрузки активности: {e}")

# ── Статистика модерации tab ──────────────────────────────────────────────────
with tab_modstats:
    st.subheader("Статистика модерации")
    mdays = st.slider("Период (дней)", min_value=3, max_value=30, value=7, key="modstats_days")
    try:
        stats = get_basic_stats(mdays)
        total = stats.get("total_articles", 1)
        published = stats.get("published", 0)
        approval_rate = round(published / total * 100, 1) if total else 0
        col1, col2, col3 = st.columns(3)
        col1.metric("Всего статей", total)
        col2.metric("Опубликовано", published)
        col3.metric("Процент одобрения", f"{approval_rate}%")
    except Exception as e:
        st.error(f"Ошибка: {e}")

    try:
        with get_conn() as conn:
            pending = conn.execute(
                "SELECT COUNT(*) AS cnt FROM articles WHERE approval_status = 'pending'"
            ).fetchone()["cnt"]
            auto = conn.execute(
                "SELECT COUNT(*) AS cnt FROM articles WHERE approval_status = 'auto'"
            ).fetchone()["cnt"]
            rejected = conn.execute(
                "SELECT COUNT(*) AS cnt FROM articles WHERE approval_status = 'rejected'"
            ).fetchone()["cnt"]
        col1, col2, col3 = st.columns(3)
        col1.metric("На модерации", pending)
        col2.metric("Авто-одобрено", auto)
        col3.metric("Отклонено", rejected)
    except Exception as e:
        st.error(f"Ошибка статусов: {e}")

# ── Sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.subheader(f"👤 {AUTH_USERNAME}")
    if st.button("🚪 Выйти", use_container_width=True):
        st.session_state.pop("authenticated", None)
        st.rerun()
    st.divider()
    st.subheader("Статистика")
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total,
                COUNT(*) FILTER (WHERE is_duplicate = FALSE AND posted = FALSE) AS pending,
                COUNT(*) FILTER (WHERE posted = TRUE) AS approved,
                COUNT(*) FILTER (WHERE posted = TRUE AND is_duplicate = FALSE) AS published
            FROM articles
            """
        ).fetchone()

    st.metric("Всего статей", row["total"])
    st.metric("Ожидают модерации", row["pending"])
    st.metric("Одобрено", row["approved"])
    st.metric("Опубликовано", row["published"])

    # ── Состояние системы ──────────────────────────────────────────────────────
    st.subheader("Состояние системы")
    try:
        # Check DB
        db_ok = True
        with get_conn() as c2:
            c2.execute("SELECT 1")
        st.success("✅ БД: подключена")
    except Exception as e:
        db_ok = False
        st.error(f"❌ БД: {e}")

    try:
        with get_conn() as c3:
            last = c3.execute(
                "SELECT published_at, source_id FROM articles ORDER BY published_at DESC LIMIT 1"
            ).fetchone()
        if last and last["published_at"]:
            hours_ago = (datetime.now(timezone.utc) - 
                         (last["published_at"].replace(tzinfo=timezone.utc) 
                          if hasattr(last["published_at"], "tzinfo") and last["published_at"].tzinfo is None 
                          else last["published_at"])).total_seconds() / 3600
            st.metric("Последняя статья", f"{hours_ago:.1f} ч назад")
        else:
            st.info("Нет статей")
    except Exception as e:
        st.error(f"Ошибка: {e}")

    try:
        now = datetime.now(timezone.utc)
        midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
        c4 = get_conn()
        today_count = c4.execute(
            "SELECT COUNT(*) AS cnt FROM articles WHERE published_at >= %s",
            (midnight,),
        ).fetchone()["cnt"]
        c4.close()
        st.metric("За сегодня", today_count)
    except Exception:
        pass

    st.divider()
    st.subheader("Источники")
    sources = get_sources(active_only=True)
    for s in sources:
        name = s["name"]
        color = SOURCE_COLORS.get(name, DEFAULT_SOURCE_COLOR)
        # Force dark text on light backgrounds (was the white-on-white bug).
        st.markdown(
            f'<span class="article-source-badge" style="background-color:{color};'
            f'color:#000000;'
            f'padding:2px 8px;border-radius:4px;'
            f'font-size:0.9em;font-weight:600;display:inline-block;'
            f'margin-bottom:4px;">{html.escape(name)}</span>',
            unsafe_allow_html=True,
        )
    if not sources:
        st.info("Нет активных источников.")


# ── Настройки модерации tab ────────────────────────────────────────────────────
with tab_settings:
    st.subheader("⚙️ Настройки модерации")
    st.caption("Глобальные переключатели режимов. Изменения применяются сразу.")

    current = mod_settings.get_settings()
    all_styles = style_manager.get_all_styles()
    style_options = {0: "— Не задан (используется встроенный SYSTEM_PROMPT) —"}
    for s in all_styles:
        style_options[s["id"]] = f"#{s['id']} · {s['display_name']}"

    with st.form("settings_form"):
        st.markdown("##### 🤖 LLM-автомодерация")
        st.caption(
            "Когда включено — на странице модерации появляется кнопка «LLM-проверка». "
            "LLM оценивает статью и говорит «одобрить» / «отклонить» / «не уверен». "
            "Решение остаётся за вами — это подсказка, а не автопилот."
        )
        auto_on = st.checkbox(
            "Включить LLM-автомодерацию",
            value=current["auto_moderation_enabled"],
        )
        auto_min_tier = st.slider(
            "Минимальный source_tier для LLM-проверки (1=низкий, 5=высокий)",
            min_value=1, max_value=5,
            value=current["auto_moderation_min_tier"],
        )

        st.markdown("##### 👁 Режим предпросмотра")
        st.caption(
            "Если включено — кнопка «Подготовить к публикации» сначала показывает "
            "сгенерированный пост в редакторе. Можно править, попросить регенерацию "
            "(с комментарием что не так), отклонить или опубликовать."
        )
        preview_on = st.checkbox(
            "Включить режим предпросмотра перед публикацией",
            value=current["preview_mode_enabled"],
        )

        st.markdown("##### 🎨 Стиль по умолчанию")
        st.caption(
            "Используется когда у статьи нет темы со своим стилем. "
            "Темы со стилем имеют приоритет."
        )
        default_style_id = st.selectbox(
            "Стиль по умолчанию",
            options=list(style_options.keys()),
            format_func=lambda x: style_options[x],
            index=list(style_options.keys()).index(current["default_style_id"] or 0)
                if (current["default_style_id"] or 0) in style_options else 0,
        )

        if st.form_submit_button("💾 Сохранить", type="primary", use_container_width=True):
            mod_settings.update_settings(
                auto_moderation_enabled=auto_on,
                auto_moderation_min_tier=auto_min_tier,
                preview_mode_enabled=preview_on,
                default_style_id=default_style_id if default_style_id != 0 else None,
            )
            st.success("✅ Настройки сохранены")
            st.rerun()

    st.divider()
    st.markdown("##### ▶️ Запустить автопроверку сейчас")
    st.caption(
        "Прогоняет **все** ожидающие статьи через LLM. Если LLM говорит «одобрить» "
        "с высокой уверенностью — пост генерится и публикуется. «Отклонить» — "
        "помечается как rejected. «Не уверен» — остаётся в очереди на ручную проверку."
    )
    col_run1, col_run2 = st.columns(2)
    with col_run1:
        run_limit = st.number_input("Лимит статей за прогон", 1, 200, 20, key="run_limit")
    with col_run2:
        run_min_conf = st.slider("Мин. уверенность для автодействия", 0.0, 1.0, 0.7, 0.05, key="run_min_conf")

    cc1, cc2 = st.columns(2)
    with cc1:
        if st.button("🔍 Dry-run (только посмотреть)", use_container_width=True):
            from src.auto_approve_pipeline import run_auto_approve
            with st.spinner(f"Прогоняю {run_limit} статей через LLM (без публикации)..."):
                try:
                    stats = run_auto_approve(limit=int(run_limit), min_confidence=run_min_conf, dry_run=True)
                    st.info(f"📊 {stats}")
                except Exception as e:
                    st.error(f"Ошибка: {e}")
    with cc2:
        if st.button("▶️ Запустить автопроверку (с публикацией)", type="primary", use_container_width=True):
            from src.auto_approve_pipeline import run_auto_approve
            with st.spinner(f"Автопроверка {run_limit} статей + публикация..."):
                try:
                    stats = run_auto_approve(limit=int(run_limit), min_confidence=run_min_conf, dry_run=False)
                    st.success(f"✅ Готово: {stats}")
                except Exception as e:
                    st.error(f"Ошибка: {e}")

    st.divider()
    st.markdown("##### Текущие значения")
    st.json(current)

    st.subheader("Источники")
    sources = get_sources(active_only=True)
    for s in sources:
        name = s["name"]
        color = SOURCE_COLORS.get(name, DEFAULT_SOURCE_COLOR)
        # Force dark text on light backgrounds (was the white-on-white bug).
        st.markdown(
            f'<span class="article-source-badge" style="background-color:{color};'
            f'color:#000000;'
            f'padding:2px 8px;border-radius:4px;'
            f'font-size:0.9em;font-weight:600;display:inline-block;'
            f'margin-bottom:4px;">{html.escape(name)}</span>',
            unsafe_allow_html=True,
        )
