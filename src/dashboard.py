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

st.set_page_config(page_title="News Aggregator — Модерация", layout="wide")

st.title("📰 News Aggregator — Модерация")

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

articles = get_articles_for_review()
if not articles:
    st.info("Нет статей для модерации.")
for art in articles:
    with st.container(border=True):
        st.markdown(f"**{art['title']}**")
        source = art.get("source_name", "—")
        published = art.get("published_at", "—")
        st.caption(f"Источник: {source} | Дата: {published}")
        preview = (art.get("content_clean") or "")[:200]
        if preview:
            st.text(preview + ("..." if len(art.get("content_clean") or "") > 200 else ""))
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

with st.sidebar:
    st.subheader("Статистика")
    from src.db import get_conn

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
        st.markdown(f"- {s['name']}")
