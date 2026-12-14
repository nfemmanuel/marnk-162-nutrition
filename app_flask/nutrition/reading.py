"""Read the names a user types as names our recipes use (NUT-60).

Three steps, no AI model: drop words like "fresh", swap another name for ours
with data/synonyms.csv ("zucchini" -> "courgettes"), and fix a close typo with
difflib ("chiken" -> "chicken"). A name with a word we still don't know is
reported back to the user and not used for matching.
"""

import csv
import difflib
from pathlib import Path

from .db import db
from .matching import clean, singular
from .models import Ingredient, RecipeIngredient

# Words that describe an ingredient but don't change which one it is
FILLER = {
    "fresh", "chopped", "diced", "sliced", "large", "small", "medium", "ripe",
    "finely", "roughly", "thinly", "grated", "peeled", "organic",
}

# Shorter words are only kept if we know them: "pear" must not become "pea"
MIN_TYPO_LENGTH = 5


def key(name):
    """Return a name with each word in singular form, to look up synonyms."""
    return " ".join(singular(word) for word in name.split())


with open(Path(__file__).parent / "data" / "synonyms.csv", newline="") as file:
    SYNONYMS = {key(row["typed"]): row["ours"] for row in csv.DictReader(file)}


def known_words():
    """Return every word in our recipe and ingredient names, in singular form."""
    names = list(db.session.execute(db.select(RecipeIngredient.name)).scalars())
    names += db.session.execute(db.select(Ingredient.name)).scalars()
    return sorted({singular(word) for name in names for word in clean(name).split()})


def fix_word(word, words):
    """Return the word if we know it, else the closest known word, else None."""
    if singular(word) in words:
        return word
    if len(word) < MIN_TYPO_LENGTH:
        return None
    close = difflib.get_close_matches(word, words, n=1, cutoff=0.8)
    return close[0] if close else None


def read_name(name, words):
    """Return one typed name as our name, or None if a word can't be read."""
    name = " ".join(word for word in clean(name).split() if word not in FILLER)
    name = SYNONYMS.get(key(name), name)
    fixed = [fix_word(word, words) for word in name.split()]
    if not fixed or None in fixed:
        return None
    return " ".join(fixed)


def read(names):
    """Split typed names into (names we read, names we didn't recognise)."""
    words = known_words()
    read_names, unknown = [], []
    for name in names:
        ours = read_name(name, words)
        if ours:
            read_names.append(ours)
        else:
            unknown.append(name)
    return read_names, unknown


def read_keeping_catalogue(names):
    """Like read(), but a name that is exactly a catalogue name is kept as it is.

    "diced tomatoes" is its own catalogue ingredient, so it must not be read
    as "tomatoes". Matching ignores case and outer spaces. The order is kept.
    """
    catalogue = {name.lower() for name in db.session.scalars(db.select(Ingredient.name))}
    others = [name for name in names if name.strip().lower() not in catalogue]
    read_names, unknown = read(others) if others else ([], [])
    read_names = iter(read_names)
    unknown_set = set(unknown)
    kept = []
    for name in names:
        if name.strip().lower() in catalogue:
            kept.append(name.strip().lower())
        elif name not in unknown_set:
            kept.append(next(read_names))
    return kept, unknown

