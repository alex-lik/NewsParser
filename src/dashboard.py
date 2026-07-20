"""Streamlit moderation dashboard for NewsParser."""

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


def _source_badge_html(name: str) -> str:
    color = SOURCE_COLORS.get(name, DEFAULT_SOURCE_COLOR)
    return (
        f'<span style="background-color:{color};'
        f'padding:2px 8px;border-radius:4px;'
        f'font-size:0.85em;font-weight:600;'
        f'display:inline-block;margin-right:4px;">'
        f"{name}</span>"
    )


def _get_all_topics() -> list[dict]:
    """Fetch all topics from the database."""
    conn = get_conn()
    rows = conn.execute(
        "SELECT id, name, display_name, channel_id, keywords, priority, active, style_id "
        "FROM topics ORDER BY priority, name"
    ).fetchall()
    conn.close()
    return list(rows)


def _get_articles_for_review_filtered(topic_ids: list[int]) -> list[dict]:
    """Fetch articles for review filtered by topic IDs via article_topics."""
    conn = get_conn()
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
    conn.close()
    return list(rows)


def _get_articles_for_review() -> list[dict]:
    """Fetch articles for review (no filter)."""
    return get_articles_for_review()


st.set_page_config(page_title="News Aggregator — Модерация", layout="wide")

st.title("📰 News Aggregator — Модерация")

tab_moderation, tab_topics, tab_styles, tab_clusters, tab_sources = st.tabs(["Модерация", "Темы и каналы", "Стили шаблонов", "Кластеры", "Источники"])

# ── Модерация tab ──────────────────────────────────────────────────────────────
with tab_moderation:
    col_scrape, col_dedup = st.columns(2)
    with col_scrape:
        if st.button("🔄 Спарсить новые новости", use_container_width=True):
            with st.spinner("Загрузка новостей..."):
                fetch_and_save()
                mark_duplicates()
            st.rerun()
    with col_dedup:
        if st.button("🔍 Проверить дубликаты", use_container_width=True):
            with st.spinner("Проверка дубликатов..."):
                mark_duplicates()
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
                _source_badge_html(source) + f"&nbsp; Дата: {published}",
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
                if st.button("✅ Одобрить", key=f"approve_{art['id']}", use_container_width=True):
                    approve_article(art["id"])
                    st.rerun()
            with col_dup:
                if st.button("❌ Дубль", key=f"dub_{art['id']}", use_container_width=True):
                    mark_as_duplicate(art["id"])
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
            conn = get_conn()
            try:
                if _edit_id is not None:
                    conn.execute(
                        """UPDATE topics
                           SET name=%s, display_name=%s, channel_id=%s,
                               priority=%s, keywords=%s, active=%s
                           WHERE id=%s""",
                        (name, display_name, channel_id or None, priority, keywords or None, active, _edit_id),
                    )
                    st.success(f"Тема «{display_name}» (ID {_edit_id}) обновлена.")
                    st.session_state["edit_topic_id"] = None
                    st.session_state["edit_topic_data"] = {}
                else:
                    conn.execute(
                        """INSERT INTO topics (name, display_name, channel_id, priority, keywords, active)
                           VALUES (%s, %s, %s, %s, %s, %s)""",
                        (name, display_name, channel_id or None, priority, keywords or None, active),
                    )
                    st.success(f"Тема «{display_name}» добавлена.")
                st.rerun()
            except Exception as exc:
                st.error(f"Ошибка БД: {exc}")
            finally:
                conn.close()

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
    if "clusters_initialized" not in st.session_state:
        st.session_state["clusters_initialized"] = True

    conn = get_conn()
    clusters = list(
        conn.execute("SELECT * FROM event_clusters ORDER BY created_at DESC").fetchall()
    )
    conn.close()

    if not clusters:
        st.info("Нет кластеров.")
    else:
        for cluster in clusters:
            with st.expander(f"{cluster['title']} ({cluster['cluster_size']} статей)"):
                conn = get_conn()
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
                conn.close()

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
                                    conn = get_conn()
                                    conn.execute(
                                        "UPDATE articles SET is_canonical = FALSE WHERE event_cluster_id = %s",
                                        (cluster["id"],),
                                    )
                                    conn.execute(
                                        "UPDATE articles SET is_canonical = TRUE WHERE id = %s",
                                        (art["id"],),
                                    )
                                    conn.close()
                                    st.rerun()
                        st.divider()

# ── Источники tab ──────────────────────────────────────────────────────────────
with tab_sources:
    st.subheader("Управление источниками")

    conn = get_conn()
    sources = list(conn.execute("SELECT * FROM sources ORDER BY name").fetchall())
    conn.close()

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
            },
            hide_index=True,
            use_container_width=True,
            key="source_editor",
        )

        if st.button("Сохранить изменения", type="primary", use_container_width=True):
            conn = get_conn()
            errors = 0
            for row in edited_df:
                try:
                    conn.execute(
                        """UPDATE sources
                           SET name = %s, rss_url = %s, credibility_tier = %s,
                               trust_score = %s, category = %s, notes = %s, active = %s
                           WHERE id = %s""",
                        (
                            row["name"],
                            row["rss_url"],
                            row["credibility_tier"],
                            row["trust_score"],
                            row["category"],
                            row["notes"],
                            row["active"],
                            row["id"],
                        ),
                    )
                except Exception as e:
                    errors += 1
                    st.error(f"Ошибка обновления источника #{row.get('id', '?')}: {e}")
            conn.close()
            if errors == 0:
                st.success(f"✅ Все {len(edited_df)} источников сохранены.")
                st.rerun()
            else:
                st.warning(f"Сохранено с {errors} ошибками.")

# ── Sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.subheader("Статистика")
    conn = get_conn()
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
    conn.close()

    st.metric("Всего статей", row["total"])
    st.metric("Ожидают модерации", row["pending"])
    st.metric("Одобрено", row["approved"])
    st.metric("Опубликовано", row["published"])

    # ── Состояние системы ──────────────────────────────────────────────────────
    st.subheader("Состояние системы")
    try:
        # Check DB
        db_ok = True
        c2 = get_conn()
        c2.execute("SELECT 1")
        c2.close()
        st.success("✅ БД: подключена")
    except Exception as e:
        db_ok = False
        st.error(f"❌ БД: {e}")

    try:
        c3 = get_conn()
        last = c3.execute(
            "SELECT published_at, source_id FROM articles ORDER BY published_at DESC LIMIT 1"
        ).fetchone()
        c3.close()
        if last and last["published_at"]:
            hours_ago = (datetime.now(timezone.utc) - last["published_at"]).total_seconds() / 3600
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

    st.subheader("Источники")
    sources = get_sources(active_only=True)
    for s in sources:
        name = s["name"]
        color = SOURCE_COLORS.get(name, DEFAULT_SOURCE_COLOR)
        st.markdown(
            f'<span style="background-color:{color};'
            f'padding:2px 8px;border-radius:4px;'
            f'font-size:0.9em;display:inline-block;'
            f'margin-bottom:4px;">{name}</span>',
            unsafe_allow_html=True,
        )
