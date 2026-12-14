"""Choose catalogue emojis when seeding ingredients."""

from unicodedata import lookup

from .matching import clean, singular
from .reading import key as ingredient_key

# Single-character emoji in Unicode 16's food, drink and animal subgroups.
# A Unicode name can exist for an unrelated symbol such as LEG.
_EMOJI_RANGES = (
    (0x2615, 0x2615),
    (0x1F32D, 0x1F330),
    (0x1F336, 0x1F336),
    (0x1F33D, 0x1F33D),
    (0x1F345, 0x1F373),
    (0x1F375, 0x1F37C),
    (0x1F37E, 0x1F37F),
    (0x1F382, 0x1F382),
    (0x1F400, 0x1F43F),
    (0x1F54A, 0x1F54A),
    (0x1F577, 0x1F577),
    (0x1F942, 0x1F943),
    (0x1F950, 0x1F961),
    (0x1F963, 0x1F96F),
    (0x1F980, 0x1F9AE),
    (0x1F9C0, 0x1F9CB),
    (0x1FAB0, 0x1FAB3),
    (0x1FAB6, 0x1FAB6),
    (0x1FAB8, 0x1FAB8),
    (0x1FABC, 0x1FABD),
    (0x1FABF, 0x1FABF),
    (0x1FACE, 0x1FAD8),
    (0x1FADA, 0x1FADC),
)

_CATEGORY_EMOJIS = {
    "Vegetables": lookup("LEAFY GREEN"),
    "Fruit": lookup("RED APPLE"),
    "Meat & fish": lookup("MEAT ON BONE"),
    "Dairy & eggs": lookup("CHEESE WEDGE"),
    "Grains & pasta": lookup("EAR OF RICE"),
    "Pantry & baking": "\U0001FAD9",  # JAR's name requires Unicode 14 or later.
    "Spices & sauces": lookup("SALT SHAKER"),
}

_NAME_EXCEPTIONS = {
    "chicken wing": "CHICKEN",
    "cooking wine": "WINE GLASS",
    "egg plant": "AUBERGINE",
    "peanut butter": "PEANUTS",
}


def _name_variants(name):
    """Try the spelling as given, then a singular and a regular plural."""
    root = singular(name)
    if root.endswith("y") and len(root) > 1 and root[-2] not in "aeiou":
        plural = root[:-1] + "ies"
    elif root.endswith(("s", "x", "z", "ch", "sh", "o")):
        plural = root + "es"
    else:
        plural = root + "s"
    return dict.fromkeys((name, root, plural))


def choose_emoji(name, category):
    """Try the whole ingredient, then its words from right to left."""
    name = clean(name)
    exception = _NAME_EXCEPTIONS.get(ingredient_key(name))
    if exception is not None:
        return lookup(exception)

    for part in (name, *reversed(name.split())):
        for candidate in _name_variants(part):
            try:
                symbol = lookup(candidate.upper())
            except KeyError:
                continue
            if len(symbol) != 1:
                continue
            code_point = ord(symbol)
            if any(start <= code_point <= end for start, end in _EMOJI_RANGES):
                # These characters default to text unless followed by U+FE0F.
                if code_point in (0x1F336, 0x1F43F, 0x1F54A, 0x1F577):
                    return symbol + "\uFE0F"
                return symbol
    return _CATEGORY_EMOJIS.get(category)
