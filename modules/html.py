from hashlib import sha256
import markdown
from jinja2 import Environment, FileSystemLoader
from .paths import BASE, URL, save
from .article import parse
from .rss import render


def build(root, text, a, png):
    doc = root / "docs"
    slug = a["slug"]
    rev = sha256(text.encode() + png).hexdigest()
    env = Environment(loader=FileSystemLoader(BASE / "templates"), autoescape=True)
    save(root / f"articles/{slug}.md", text)
    save(root / f"images/{slug}.png", png)
    save(doc / f"images/{slug}.png", png)
    items = [parse(p.read_text()) for p in sorted((root / "articles").glob("*.md"))]
    items.sort(key=lambda i: i["date"], reverse=True)
    save(doc / f"articles/{slug}/index.html", env.get_template("article.html").render(
        a=a, link=URL + f"articles/{slug}/", image=URL + f"images/{slug}.png",
        revision=rev, content=markdown.markdown(a["body"], extensions=["fenced_code", "tables"])))
    save(doc / "index.html", env.get_template("index.html").render(articles=items))
    save(doc / "css/style.css", (BASE / "templates/style.css").read_bytes())
    save(doc / "rss.xml", render(items))
    save(doc / ".nojekyll", "")
    return rev
