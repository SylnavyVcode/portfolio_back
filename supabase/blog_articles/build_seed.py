"""Génère ../seed_blog_data.sql à partir des articles Markdown de ce dossier.

Usage : python build_seed.py
Chaque article a deux fichiers (<slug>.fr.md et <slug>.en.md) et une entrée
dans articles.json. Le script s'arrête si un titre, un extrait ou un bloc de
code n'est pas valide. Il n'écrit que le fichier SQL, jamais dans la base.
"""

import json
import re
from pathlib import Path

FOLDER = Path(__file__).resolve().parent
OUTPUT = FOLDER.parent / "seed_blog_data.sql"
LANGS = ("fr", "en")
WORDS_PER_MINUTE = 160  # lecture technique, code compris
TITLE_MAX = 65
EXCERPT_RANGE = (140, 160)
AUTHOR = "(select id from auth.users where email = 'valmymabika@gmail.com' limit 1)"

# Articles déjà en ligne : slug -> image partagée à remplacer.
OLD_IMAGES = {
    "react-best-practices": "/react_js_image.jpg",
    "playwright-automation": "/selenium_automatisation.png",
    "python-data-analysis": "/automatisation.jpg",
    "nestjs-api": "/react_js_image.jpg",
    "freelance-tips": "/bureau.jpg",
    "docker-deployment": "/automatisation.jpg",
}


def image_path(slug: str) -> str:
    return f"/images/blog/{slug}.webp"


def split_blocks(markdown: str) -> list[str]:
    """Découpe sur les lignes vides, sans jamais couper un bloc de code."""
    blocks, current, in_code = [], [], False
    for line in markdown.strip().splitlines():
        if line.startswith("```"):
            in_code = not in_code
        if line.strip() or in_code:
            current.append(line)
        elif current:
            blocks.append("\n".join(current))
            current = []
    if in_code:
        raise ValueError("bloc de code non fermé")
    if current:
        blocks.append("\n".join(current))
    return blocks


def load_articles() -> list[dict]:
    articles = json.loads((FOLDER / "articles.json").read_text(encoding="utf-8"))
    for article in articles:
        slug = article["slug"]
        article["content"] = {}
        for lang in LANGS:
            text = (FOLDER / f"{slug}.{lang}.md").read_text(encoding="utf-8")
            article["content"][lang] = split_blocks(text)
        words = len(" ".join(article["content"]["fr"]).split())
        article["read_time"] = max(1, round(words / WORDS_PER_MINUTE))
        validate(article)
    return articles


def validate(article: dict) -> None:
    slug = article["slug"]
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
        raise ValueError(f"{slug} : slug invalide")
    for lang in LANGS:
        title, excerpt = article["title"][lang], article["excerpt"][lang]
        if len(title) > TITLE_MAX:
            raise ValueError(f"{slug}.{lang} : titre de {len(title)} caractères")
        if not EXCERPT_RANGE[0] <= len(excerpt) <= EXCERPT_RANGE[1]:
            raise ValueError(f"{slug}.{lang} : extrait de {len(excerpt)} caractères")


def quote(value: str) -> str:
    if "$seed$" in value:
        raise ValueError("le texte contient le délimiteur $seed$")
    return f"$seed${value}$seed$"


def to_row(article: dict) -> str:
    def pair(field: str) -> str:
        return ", ".join(quote(article[field][lang]) for lang in LANGS)

    contents = [
        quote(json.dumps(article["content"][lang], ensure_ascii=False)) + "::jsonb"
        for lang in LANGS
    ]
    values = [
        quote(article["slug"]),
        "'published'",
        pair("category"),
        pair("title"),
        pair("excerpt"),
        *contents,
        quote(image_path(article["slug"])),
        str(article["read_time"]),
        str(article["featured"]).lower(),
        AUTHOR,
        quote(article["published_at"]) + "::timestamptz",
    ]
    return "(\n  " + ",\n  ".join(values) + "\n)"


def build_sql(articles: list[dict]) -> str:
    rows = ",\n".join(to_row(article) for article in articles)
    updates = "\n".join(
        f"update public.blog_posts set image_url = '{image_path(slug)}'\n"
        f"  where slug = '{slug}' and image_url = '{old}';"
        for slug, old in OLD_IMAGES.items()
    )
    return f"""-- ============================================================================
-- SEED BLOG DATA — {len(articles)} articles : data, automatisation, statistiques, tests, web.
-- Fichier généré par blog_articles/build_seed.py : ne pas le modifier à la main.
-- Idempotent : les slugs déjà présents sont ignorés, et l'image d'un ancien
-- article n'est changée que si elle a encore sa valeur d'origine.
-- À lancer APRÈS la mise en ligne du front, qui fournit /images/blog/*.webp.
-- ============================================================================

begin;

insert into public.blog_posts (
  slug, status,
  category_fr, category_en,
  title_fr, title_en,
  excerpt_fr, excerpt_en,
  content_fr, content_en,
  image_url, read_time, featured,
  author_id, published_at
) values
{rows}
on conflict (slug) do nothing;

-- Une image distincte pour chaque ancien article.
{updates}

commit;
"""


if __name__ == "__main__":
    loaded = load_articles()
    OUTPUT.write_text(build_sql(loaded), encoding="utf-8")
    for item in loaded:
        print(f"{item['slug']} : {item['read_time']} min")
