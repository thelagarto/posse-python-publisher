from nostr_sdk import Kind, EventBuilder, Tag, Timestamp


def sign(keys, a, info):
    tags = [["d", a["slug"]], ["title", a["title"]], ["summary", a["summary"]],
            ["image", info["image"]], ["published_at", str(info["published_at"])]]
    tags += [["t", t] for t in a["tags"]]
    builder = EventBuilder(Kind(30023), a["body"]).tags([Tag.parse(t) for t in tags])
    builder = builder.custom_created_at(Timestamp.from_secs(info["created_at"]))
    return keys.sign_event(builder.finalize_unsigned(keys.public_key()))
