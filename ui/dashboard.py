"""Streamlit dashboard for article moderation.

Run: streamlit run ui/dashboard.py --server.port 8501
"""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import streamlit as st
from storage.db import (
    init_db,
    get_unprocessed_articles,
    get_articles_by_status,
    approve_article,
    mark_duplicate,
    count_articles,
    get_all_sources,
)
from dedup.deduper import run_dedup
from publisher.tg_bot import publish_approved


st.set_page_config(
    page_title="NewsParser — Moderation",
    page_icon="📰",
    layout="wide",
)


def main():
    st.title("📰 NewsParser — Модерация новостей")

    # Init DB on first load
    if "db_inited" not in st.session_state:
        init_db()
        st.session_state.db_inited = True

    # Stats row
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Всего", count_articles())
    col2.metric("Новых", count_articles("new"))
    col3.metric("Утверждено", count_articles("approved"))
    col4.metric("Опубликовано", count_articles("published"))

    # Sidebar — actions
    st.sidebar.header("Действия")
    if st.sidebar.button("🔄 Запустить дедупликацию"):
        with st.spinner("Дедупликация..."):
            stats = run_dedup(batch_size=100)
            st.sidebar.success(
                f"Всего: {stats['total']}, "
                f"URL-дублей: {stats['url_dup']}, "
                f"Title-дублей: {stats['title_dup']}, "
                f"Новых: {stats['new']}"
            )
            st.rerun()

    if st.sidebar.button("📤 Опубликовать утверждённые"):
        with st.spinner("Публикация в Telegram..."):
            stats = publish_approved(batch_size=10)
            st.sidebar.info(
                f"Найдено: {stats['found']}, "
                f"Опубликовано: {stats['published']}, "
                f"Пропущено: {stats['skipped']}"
            )
            st.rerun()

    st.sidebar.divider()
    st.sidebar.caption(
        "Источники: " + ", ".join(s["name"] for s in get_all_sources())
    )

    # Tabs
    tab1, tab2, tab3 = st.tabs(["📥 Новые", "✅ Утверждённые", "📤 Опубликованные"])

    with tab1:
        articles = get_unprocessed_articles(limit=100)
        if not articles:
            st.info("Нет новых новостей. Запустите сбор → `python main.py --fetch`")
        for art in articles:
            with st.container(border=True):
                col_a, col_b = st.columns([4, 1])
                with col_a:
                    st.markdown(f"**{art['title'] or 'Без заголовка'}**")
                    st.caption(
                        f"📅 {art['published_at'] or '—'}"
                        f"  |  🏷 {art['source_name']}"
                    )
                    summary = (art.get("summary") or art.get("content_clean") or "")[:300]
                    if summary:
                        st.text(summary[:200] + ("…" if len(summary) > 200 else ""))
                    if art.get("url"):
                        st.markdown(f"[🔗 Открыть]({art['url']})")
                with col_b:
                    if st.button("✅", key=f"app_{art['id']}"):
                        approve_article(art["id"])
                        st.success("Утверждено!")
                        st.rerun()
                    if st.button("❌ Дубль", key=f"dup_{art['id']}"):
                        mark_duplicate(art["id"], -1)
                        st.info("Помечено дубликатом")
                        st.rerun()

    with tab2:
        articles = get_articles_by_status("approved", limit=100)
        if not articles:
            st.info("Нет утверждённых новостей")
        for art in articles:
            with st.container(border=True):
                st.markdown(f"**{art['title']}**")
                st.caption(
                    f"📅 {art['published_at'] or '—'} | 🏷 {art['source_name']}"
                )
                if art.get("url"):
                    st.markdown(f"[🔗 Открыть]({art['url']})")

    with tab3:
        articles = get_articles_by_status("published", limit=100)
        if not articles:
            st.info("Нет опубликованных новостей")
        for art in articles:
            with st.container(border=True):
                st.markdown(f"**{art['title']}**")
                st.caption(f"🏷 {art['source_name']}")


if __name__ == "__main__":
    main()
