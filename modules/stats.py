"""Estadísticas calculadas a partir de los originales publicados."""
from collections import Counter
from datetime import date, timedelta
from math import ceil

from .article import parse, words
from .paths import CONFIG, URL, save

START = "<!-- posse:stats -->"
END = "<!-- /posse:stats -->"
GOAL = 365


def calculate(root, today=None):
    today = today or date.today()
    days = Counter()
    categories = Counter()
    total = 0
    for path in (root / "articles").glob("*.md"):
        text = path.read_text(encoding="utf-8")
        a = parse(text)
        day = date.fromisoformat(a["date"])
        if day > today:
            continue
        days[day] += 1
        categories[a["category"]] += 1
        total += words(text)

    previous = None
    run = best = 0
    for day in sorted(days):
        run = run + 1 if previous == day - timedelta(days=1) else 1
        best = max(best, run)
        previous = day
    if previous is None or (today - previous).days > 1:
        run = 0
    return dict(count=sum(days.values()), words=total, minutes=ceil(total / 200),
                current=run, best=best, year=today.year, categories=categories,
                annual=sum(n for d, n in days.items() if d.year == today.year))


def render(data):
    progress = min(data["annual"] / GOAL, 1)
    filled = int(progress * 30)
    bar = "█" * filled + "░" * (30 - filled)
    count = f'{data["words"]:,}'.replace(",", ".")
    def days(n):
        return f"{n} día" if n == 1 else f"{n} días"
    rows = ["Estadísticas de publicación", "",
            f'📚 Artículos publicados    {data["count"]}',
            f'📝 Palabras escritas       {count}',
            f'📖 Lectura estimada        {data["minutes"]} min',
            f'🔥 Racha actual            {days(data["current"])}',
            f'🏆 Mejor racha             {days(data["best"])}',
            f'📅 Objetivo de {data["year"]}        {data["annual"]} / {GOAL} artículos',
            "", f"{bar} {progress:.1%}".replace(".", ","), "",
            "Artículos por categoría", ""]
    counts = data["categories"]
    peak = max(counts.values(), default=1)
    for name in CONFIG["colores"]:
        n = counts[name]
        rows.append(f"{name.capitalize():14} {n:4}  " + "█" * ceil(15 * n / peak))
    return "\n".join(line.rstrip() for line in rows)


def update_readme(root):
    path = root / "README.md"
    text = path.read_text(encoding="utf-8") if path.exists() else f"# [Publicaciones]({URL})\n"
    section = f"{START}\n```text\n{render(calculate(root))}\n```\n{END}"
    if START in text or END in text:
        if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
            raise ValueError("Revisa los marcadores de estadísticas del README de publicaciones.")
        text = text.split(START)[0] + section + text.split(END)[1]
    else:
        text = text.rstrip() + "\n\n" + section + "\n"
    save(path, text)
