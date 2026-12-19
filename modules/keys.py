from nostr_sdk import Keys
from .paths import KEY


def identity():
    if KEY.is_symlink() or not KEY.is_file() or KEY.stat().st_mode & 0o077:
        raise ValueError("Revisa keys/autor.key y aplica chmod 600 al archivo.")
    try:
        with KEY.open() as f:
            npub, hexpub, secret = f.readline().split()
        keys = Keys.parse(secret)
        pub = keys.public_key()
        if secret.startswith("nsec1") and pub.to_bech32() == npub and pub.to_hex() == hexpub.lower():
            return keys
    except Exception:
        pass
    raise ValueError("No se pudo validar la identidad de autor.key.")
