from nostr_sdk import Coordinate, Nip19Coordinate, Kind, Tag, EventBuilder


def sign(keys, a, info):
    pub = keys.public_key()
    coord = Coordinate(Kind(30023), pub, a["slug"])
    ref = Nip19Coordinate(coord).to_bech32()
    tags = [Tag.parse(["a", f"30023:{pub.to_hex()}:{a['slug']}"])]
    tags += [Tag.parse(["t", t]) for t in a["tags"]]
    content = "\n\n".join([a["title"], a["summary"], "nostr:" + ref,
                            " ".join("#" + t for t in a["tags"])])
    return keys.sign_event(EventBuilder(Kind(1), content).tags(tags).finalize_unsigned(pub))
