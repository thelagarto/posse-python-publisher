import xml.etree.ElementTree as ET
from .paths import URL


def render(items):
    root = ET.Element("rss", version="2.0")
    channel = ET.SubElement(root, "channel")
    for k, v in dict(title="Publicaciones", link=URL, description="Artículos recientes").items():
        ET.SubElement(channel, k).text = v
    for a in items:
        item = ET.SubElement(channel, "item")
        link = URL + "articles/" + a["slug"] + "/"
        for k, v in dict(title=a["title"], description=a["summary"], link=link, guid=link).items():
            ET.SubElement(item, k).text = v
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)
