"""A/B test for prompt candidates.

Runs multiple prompt variants against the same sample articles via real LLM
(Groq/OpenAI provider chain) and produces a report comparing:
- format compliance (uses HTML <b>, no Markdown **, no * bullets)
- length (target range)
- CTA presence (forbidden generic phrases)
- factual coverage (mentions at least one concrete fact from the article)

The best variant is selected by a simple weighted score.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

# add project root to path so src.* imports work
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.llm_provider import chat_completion

# load .env
from dotenv import load_dotenv
load_dotenv()

SAMPLES_PATH = Path("/tmp/newsparser_samples.json")

# Forbidden phrases that signal lazy / templated copy
FORBIDDEN_CTA = [
    "следите за последними новостями",
    "следите за обновлениями",
    "подписывайтесь на канал",
    "подписывайтесь на наш канал",
    "оставайтесь с нами",
    "будьте в курсе",
    "не пропустите",
    "читайте также",
]

# Patterns indicating Markdown in HTML-mode output (these render as literal text)
MARKDOWN_BOLD = re.compile(r"\*\*[^*]+\*\*")
MARKDOWN_ITALIC = re.compile(r"(?<!\*)\*[^*]+\*(?!\*)")
MARKDOWN_HEADER = re.compile(r"^#{1,6}\s", re.MULTILINE)
MARKDOWN_BULLET = re.compile(r"^\s*[\*\-]\s", re.MULTILINE)

# Patterns indicating Telegram-HTML (the parse_mode we use)
HTML_BOLD = re.compile(r"<b>[^<]+</b>")
HTML_ITALIC = re.compile(r"<i>[^<]+</i>")


def load_samples() -> list[dict[str, Any]]:
    return json.loads(SAMPLES_PATH.read_text(encoding="utf-8"))


def clean_json(raw: str) -> str | None:
    """Strip code fences / extra prose and return the JSON object string."""
    raw = raw.strip()
    # remove leading ```json or ``` fences
    raw = re.sub(r"^```(?:json)?\s*", "", raw)
    raw = re.sub(r"\s*```$", "", raw)
    # find first { ... last }
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end == -1 or end < start:
        return None
    return raw[start : end + 1]


def call_llm(system_prompt: str, user_msg: str) -> str | None:
    """Call chat_completion with a system+user pair. Returns assistant text or None."""
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_msg},
    ]
    out = chat_completion(messages=messages, temperature=0.4, max_tokens=900)
    if not out:
        return None
    return out.strip()


def extract_post_text(raw: str) -> str | None:
    """Pull post_text field out of LLM JSON response."""
    cleaned = clean_json(raw)
    if not cleaned:
        return None
    try:
        obj = json.loads(cleaned)
    except Exception:
        # Sometimes LLM returns a bare string instead of JSON. Use it if so.
        return cleaned if cleaned.strip() else None
    return obj.get("post_text") if isinstance(obj, dict) else None


def evaluate(post: str, article: dict[str, Any]) -> dict[str, Any]:
    """Score a generated post. Higher = better. Range roughly 0–10."""
    if not post:
        return {"score": 0.0, "issues": ["empty"], "word_count": 0, "format_ok": False}

    issues: list[str] = []
    score = 0.0

    # 1. format compliance (+3 max)
    if HTML_BOLD.search(post):
        score += 1.5
    else:
        issues.append("no_html_bold")
    if HTML_ITALIC.search(post):
        score += 0.3
    if MARKDOWN_BOLD.search(post):
        score -= 2.0
        issues.append("markdown_bold_visible")
    if MARKDOWN_HEADER.search(post):
        score -= 1.0
        issues.append("markdown_header")
    # bullets: prefer • or — over * -
    has_markdown_bullet = bool(MARKDOWN_BULLET.search(post))
    if has_markdown_bullet:
        score -= 1.5
        issues.append("markdown_bullet")
    if re.search(r"<br\s*/?>", post):
        score -= 0.5
        issues.append("uses_br_tag")

    # 2. CTA garbage (-2 per match)
    post_lower = post.lower()
    cta_hits = sum(1 for p in FORBIDDEN_CTA if p in post_lower)
    if cta_hits:
        score -= 2.0 * cta_hits
        issues.append(f"cta_garbage_x{cta_hits}")

    # 3. length (+1.5 max)
    word_count = len(post.split())
    if 80 <= word_count <= 250:
        score += 1.5
    elif 50 <= word_count < 80 or 250 < word_count <= 350:
        score += 0.5
    elif word_count < 30 or word_count > 500:
        score -= 1.0
        issues.append(f"length_{word_count}")

    # 4. factual coverage (+2 max): substantive phrase overlap with article
    article_words = set(w.lower() for w in re.findall(r"[а-яіїєґa-z]{4,}", article.get("content", "")))
    post_words = set(w.lower() for w in re.findall(r"[а-яіїєґa-z]{4,}", post))
    overlap = len(article_words & post_words)
    if overlap >= 8:
        score += 2.0
    elif overlap >= 4:
        score += 1.0
    elif overlap >= 2:
        score += 0.3
    else:
        issues.append("low_fact_overlap")

    # 5. proper nouns — only count capitalized words that appear at the START
    # of a sentence in the article (these are sentence-initial words, not names).
    # To find "real" proper nouns in the article, look for capitalized words
    # that follow another capitalized word (compound names like "Андрей Пышный")
    # or appear inside a sentence (not at its start).
    def _extract_real_names(text: str) -> set[str]:
        names = set()
        # Words preceded by another capitalized word (multi-word proper nouns)
        for m in re.finditer(
            r"\b([А-ЯІЇЄҐ][а-яіїєґА-ЯІЇЄҐ']+)\s+([А-ЯІЇЄҐ][а-яіїєґА-ЯІЇЄҐ']+)\b", text
        ):
            names.add(m.group(1))
            names.add(m.group(2))
        return names

    article_names = _extract_real_names(article.get("content", ""))
    post_names = _extract_real_names(post)
    invented_names = {n for n in post_names if n not in article_names and len(n) >= 4}
    if invented_names:
        score -= 0.7 * len(invented_names)
        issues.append(f"invented_names_{sorted(invented_names)[:3]}")

    # 6. structure (+1 max): short headline-ish first line + body
    lines = [l for l in post.splitlines() if l.strip()]
    if lines and len(lines[0]) <= 120:
        score += 0.5
    if len(lines) >= 3:
        score += 0.5

    # 7. emoji presence (+0.5, not required but nice)
    if re.search(r"[\U0001F300-\U0001FAFF\U00002600-\U000027BF]", post):
        score += 0.5

    return {
        "score": round(score, 2),
        "issues": issues,
        "word_count": word_count,
        "format_ok": not issues,
    }


# ── Prompt variants ───────────────────────────────────────────────────────────

VARIANT_A_CURRENT = """You are a neutral Telegram news channel copywriter. Given a news article, create a concise, factual, and balanced post. The post should: 1. Start with a clear, factual headline 2. Include 5-8 sentences covering the key facts without bias 3. Use neutral tone — neither alarmist nor dismissive 4. End with a brief takeaway or broader context 5. Be 150-300 words in the article's original language 6. Use clean Markdown formatting (bold, italic) Respond ONLY with valid JSON: {"post_text": string}"""

# Variant B: minimal fix — explicit HTML, forbid CTA, keep current structure
VARIANT_B_HTML = """You are a neutral Telegram news channel copywriter. Given a news article, create a concise, factual, and balanced post.

CRITICAL FORMATTING RULES:
- The output is sent to Telegram with parse_mode=HTML
- Use <b>...</b> for bold, <i>...</i> for italic — NEVER use Markdown ** or *
- NEVER use Markdown bullets (* item, - item) — Telegram will render them as italic. If you need a list, use • prefix or write flowing prose
- NEVER start a heading with # — that's Markdown, not HTML
- Write the headline inline as the first sentence or short line

CONTENT RULES:
- Stay strictly within facts stated in the article. Do NOT invent details, numbers, or context not in the source.
- Do NOT add a "Следите за новостями" / "Подписывайтесь" CTA at the end. End with a fact-based sentence or a single contextual sentence.
- Match the article's original language
- Length: 100-200 words

Respond ONLY with valid JSON: {"post_text": string}"""

# Variant C: structured — explicit format template, hard rules, anti-hallucination
VARIANT_C_STRUCTURED = """You are a Telegram news channel editor for a Ukrainian/Russian audience. Given a news article, write a Telegram post.

OUTPUT FORMAT (strictly HTML, the channel uses parse_mode=HTML):
<b>{headline with 1-2 emojis}</b>

{2-4 sentences of core facts in plain text — no markup}

{optional: a list of 2-4 short fact points, each line prefixed with • and a space}

{1 closing sentence with broader context or implication}

EXAMPLE OUTPUT (correct):
<b>🇺🇦 В Україні з'явилася нова пам'ятна монета</b>

Нацбанк вводить в обіг монету номіналом 10 гривень, присвячену загиблим у полоні. Аверс — як у звичайної монети 2018 року, на реверсі — розірваний ланцюг із силуетами птахів.

• Тираж — 2 мільйони штук
• Присвячена Дню пам'яті захисників і цивільних, загиблих у полоні
• Голова НБУ назвав випуск нагадуванням про злочини Росії проти України

Монета з'явиться в обігу найближчим часом.

HARD RULES:
1. Output is HTML, NOT Markdown. Use <b> for bold (NEVER **word**). Use plain line breaks between paragraphs, do NOT use <br>.
2. NEVER use Markdown bullets (-, *). Use • for bullets or write prose.
3. NEVER write "Следите за новостями" / "Подписывайтесь" / "Читайте также" / "Будьте в курсе" — no CTA garbage.
4. Every fact in the post MUST appear in the article. If the article lacks specifics, write a shorter post — do NOT invent numbers, names, or details.
5. Quote real numbers, names, quotes from the article when they exist. They make the post credible.
6. Do NOT add a "Основные детали:" intro line — go straight into facts.
7. Match the article's original language (uk / ru). Preserve proper nouns exactly as written.
8. Length: 100-180 words. Headline in <b>...</b> on first line.

Respond ONLY with valid JSON: {"post_text": string}"""


# Variant D: same as C but explicitly anti-hallucination emphasis (Rule 4 reinforced + Rule 5 added)
VARIANT_D_ANTIHALLU = """You are a Telegram news channel editor. Given a news article, write a Telegram post based ONLY on the article.

OUTPUT FORMAT (strictly HTML, parse_mode=HTML):
<b>{headline with 1-2 emojis}</b>

{2-4 sentences covering core facts in plain text}

{optional: 2-4 bullet points, each prefixed with • }

{1 closing sentence with context or implication}

ANTI-HALLUCINATION RULES (CRITICAL):
1. EVERY FACT IN THE POST MUST BE EXPLICITLY STATED IN THE SOURCE ARTICLE.
2. If a number, name, or detail is NOT in the article — DO NOT invent it. Either omit it or write a shorter post.
3. Quote real numbers, real names, real quotes from the article whenever possible — this makes the post credible and verifiable.
4. Do NOT speculate about causes, consequences, or future events not mentioned in the article.
5. If the article is short / vague, your post must be short. Do NOT pad with generic filler.

FORMAT RULES:
1. Output is HTML. Use <b>...</b> for bold (NEVER **word**). Use plain newlines between paragraphs, do NOT use <br>.
2. NEVER use Markdown bullets (-, *). Use • for bullets or write flowing prose.
3. NEVER write CTA garbage: "Следите за новостями" / "Подписывайтесь" / "Читайте также" / "Будьте в курсе".
4. Do NOT use "Основные детали:" or other generic intros — start directly with facts.
5. Match the article's original language (uk / ru). Preserve proper nouns (names of people, places) exactly as written in the article.
6. Length: 80-180 words. Headline in <b>...</b> on first line.

Respond ONLY with valid JSON: {"post_text": string}"""


# Variant E: re-read + extract concrete facts explicitly
VARIANT_E_FACT_FIRST = """You are a Telegram news channel editor. Given a news article, write a Telegram post.

STEP 1 — READ CAREFULLY:
Before writing, identify the 3-5 most concrete facts in the article (numbers, dates, names, quotes, places, amounts). You MUST use at least 3 of them in your post.

STEP 2 — OUTPUT FORMAT (strictly HTML, parse_mode=HTML):
<b>{headline with 1-2 emojis}</b>

{2-4 sentences: lead with the strongest concrete fact from the article}

{optional: 2-4 bullet points, each prefixed with • — each bullet should contain a specific number, name, or quote from the article}

{1 closing sentence with context or implication}

ANTI-HALLUCINATION RULES (CRITICAL):
1. EVERY FACT IN THE POST MUST BE EXPLICITLY STATED IN THE SOURCE ARTICLE.
2. If you do not remember a name, number, or detail — DO NOT invent it. Either skip it or write a shorter post.
3. Use the actual names and numbers from the article (people's full names, exact figures, exact dates).
4. Do NOT speculate about causes, consequences, or future events not mentioned in the article.

FORMAT RULES:
1. Output is HTML. Use <b>...</b> for bold (NEVER **word**). Use plain newlines between paragraphs, do NOT use <br>.
2. NEVER use Markdown bullets (-, *). Use • for bullets or write flowing prose.
3. NEVER write CTA garbage: "Следите за новостями" / "Подписывайтесь" / "Читайте также" / "Будьте в курсе".
4. Do NOT use "Основные детали:" or other generic intros — start directly with the lead fact.
5. Match the article's original language (uk / ru). Preserve proper nouns (people's names, place names) exactly as written.
6. Length: 80-180 words. Headline in <b>...</b> on first line.

Respond ONLY with valid JSON: {"post_text": string}"""


# Variant F: C's structure + D's anti-hallucination emphasis + explicit "do not invent" example
VARIANT_F_FINAL = """You are a Telegram news channel editor for a Ukrainian/Russian audience. Given a news article, write a Telegram post based ONLY on facts in the article.

ANTI-HALLUCINATION RULES (CRITICAL — read these carefully):
1. EVERY fact in your post MUST appear in the source article. If you are not 100% sure a name, number, or detail is in the article — DO NOT WRITE IT. Either skip it or write a shorter post.
2. If the article mentions a person's name, you may use it. If you don't remember the full name, write just the surname or a generic term ("актриса", "експерт").
3. NEVER invent names, ages, dates, places, statistics, or quotes that aren't in the article.
4. NEVER speculate about causes, consequences, or future events not mentioned in the article.
5. If the article is short or vague, write a short post. Do NOT pad with generic filler ("развитие", "важный шаг", "ситуация подчеркивает").

OUTPUT FORMAT (strictly HTML — the channel uses parse_mode=HTML):
<b>{headline with 1-2 emojis}</b>

{2-4 sentences of core facts in plain text — lead with the strongest concrete fact from the article}

{optional: 2-4 bullet points, each prefixed with • and a space — each bullet should contain a specific number, name, or quote from the article}

{1 closing sentence with context or implication from the article}

EXAMPLE OF GOOD POST (use real numbers and names from the article):
<b>🇺🇦 В Україні з'явилася нова пам'ятна монета</b>

Нацбанк вводить в обіг монету номіналом 10 гривень, присвячену загиблим у полоні. Аверс — як у звичайної монети 2018 року, на реверсі — розірваний ланцюг із силуетами птахів.

• Тираж — 2 мільйони штук
• Присвячена Дню пам'яті захисників і цивільних, загиблих у полоні
• Голова НБУ назвав випуск нагадуванням про злочини Росії

Монета з'явиться в обігу найближчим часом.

EXAMPLE OF BAD POST (NEVER write like this):
<b>Анонсовано нову монету</b>  ← OK headline
Подробиці будуть оголошені пізніше.  ← BAD: vague, no facts
Очікується, що монета стане символом країни.  ← BAD: speculation
Монета зміцнить фінансову систему.  ← BAD: speculation not in article

FORMAT RULES:
1. Output is HTML, NOT Markdown. Use <b> for bold (NEVER **word**). Use plain newlines between paragraphs, do NOT use <br>.
2. NEVER use Markdown bullets (-, *). Use • for bullets or write flowing prose.
3. NEVER write CTA garbage: "Следите за новостями" / "Подписывайтесь" / "Читайте также" / "Будьте в курсе".
4. Do NOT use "Основные детали:" or other generic intros — start directly with facts.
5. Match the article's original language (uk / ru). Preserve proper nouns (people's names, place names) exactly as written.
6. Length: 80-180 words. Headline in <b>...</b> on first line.

Respond ONLY with valid JSON: {"post_text": string}"""


VARIANTS = {
    "A_current_baseline": VARIANT_A_CURRENT,
    "B_html_minimal_fix": VARIANT_B_HTML,
    "C_structured_full": VARIANT_C_STRUCTURED,
    "D_antihallu": VARIANT_D_ANTIHALLU,
    "E_fact_first": VARIANT_E_FACT_FIRST,
    "F_final_combined": VARIANT_F_FINAL,
}


def user_msg(article: dict[str, Any]) -> str:
    return (
        f"Title: {article.get('title', '')}\n"
        f"Source: {article.get('source_name', '')}\n"
        f"Published: {article.get('published_at', '')}\n\n"
        f"Content:\n{article.get('content', '')}"
    )


def run_variant(
    name: str,
    prompt: str,
    samples: list[dict[str, Any]],
) -> dict[str, Any]:
    print(f"\n=== Variant {name} ===")
    results: list[dict[str, Any]] = []
    for s in samples:
        article = {
            "title": s["title"],
            "source_name": "test",
            "published_at": "",
            "content_clean": s["content"],
            "source_tier": 3,
        }
        raw = call_llm(prompt, user_msg(article))
        post = extract_post_text(raw or "")
        if post is None:
            print(f"  #{s['id']}: PARSE FAIL  raw={(raw or '')[:100]!r}")
            results.append({"id": s["id"], "score": 0.0, "issues": ["parse_fail"], "word_count": 0, "format_ok": False})
            continue
        ev = evaluate(post, s)
        ev["id"] = s["id"]
        ev["post"] = post
        ev.setdefault("word_count", 0)
        ev.setdefault("format_ok", False)
        results.append(ev)
        print(f"  #{s['id']}: score={ev['score']:5.2f} wc={ev['word_count']:3d} issues={ev['issues']}")

    avg = sum(r["score"] for r in results) / len(results) if results else 0.0
    fmt_ok = sum(1 for r in results if r.get("format_ok"))
    print(f"  >>> avg score: {avg:.2f}  format-ok: {fmt_ok}/{len(results)}")
    return {"name": name, "avg_score": avg, "format_ok": fmt_ok, "n": len(results), "results": results}


def main() -> None:
    samples = load_samples()
    if not samples:
        print("No samples loaded — run baseline first.")
        sys.exit(1)
    print(f"Loaded {len(samples)} sample articles.")

    summaries = []
    for name, prompt in VARIANTS.items():
        s = run_variant(name, prompt, samples)
        summaries.append({"name": name, "avg_score": s["avg_score"], "format_ok": s["format_ok"], "n": s["n"]})

    print("\n=== SUMMARY ===")
    for s in sorted(summaries, key=lambda x: -x["avg_score"]):
        print(f"  {s['name']:30s}  score={s['avg_score']:.2f}  fmt_ok={s['format_ok']}/{s['n']}")

    Path("/tmp/newsparser_prompt_results.json").write_text(
        json.dumps(summaries, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
