#!/usr/bin/env bash
set -euo pipefail

usage() {
    echo "Usage: $0 {fetch|dashboard|rebuild|psql}"
    exit 1
}

case "${1:-}" in
    fetch)
        docker compose run --rm app python src/main.py
        ;;
    dashboard)
        docker compose run --rm -p 8501:8501 app \
            streamlit run src/dashboard.py --server.port=8501 --server.address=0.0.0.0
        ;;
    rebuild)
        docker compose build && docker compose up -d
        ;;
    psql)
        docker compose exec postgres psql -U "${POSTGRES_USER:-newsuser}" -d "${POSTGRES_DB:-news_aggregator}"
        ;;
    *)
        usage
        ;;
esac
