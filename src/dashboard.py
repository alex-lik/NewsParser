"""Streamlit moderation dashboard for NewsParser."""

import os
import sys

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

tab_moderation, tab_topics = st.tabs(["Модерация", "Темы и каналы"])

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
    st.subheader("Все темы")

    if not all_topics:
        st.info("Темы не найдены в базе данных.")
    else:
        topics_for_table = [
            {
                "ID": t["id"],
                "Название": t["name"],
                "Отображаемое имя": t["display_name"],
                "Channel ID": t["channel_id"] or "—",
                "Ключевые слова": t["keywords"] or "—",
                "Приоритет": t["priority"],
                "Активна": "✅" if t["active"] else "❌",
                "Style ID": t["style_id"] if t["style_id"] else "—",
            }
            for t in all_topics
        ]
        st.dataframe(topics_for_table, use_container_width=True)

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
