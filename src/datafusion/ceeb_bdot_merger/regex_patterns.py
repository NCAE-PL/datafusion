"""Centralized regular-expression patterns used when cleaning addresses.

Patterns are grouped by address component: street names, house numbers,
slashes, dashes and extraction of address parts.
"""

# -----------------------------
# Regex pattern classes
# -----------------------------
# Centralized patterns grouped by category for easier maintenance.


class StreetPatterns:
    """Regex patterns for street name processing."""

    # Keep street prefixes separate from address-number extraction. The more
    # specific abbreviation normalization is handled by the cleaner.
    ABBREVIATIONS = r"^(?:ul\.|ulica\b)\s*"
    LEADING_WHITESPACE = r"^\s"
    ENDS_WITH_NUMBER = r"^\w.*\d+$"
    # A trailing number block is moved to the house-number column when empty.
    TRAILING_NUMBER_BLOCK = r"\s+\d+.*$"
    POLISH_NUMBER_SUFFIXES = r"(?<=\d)\s*-\s*(?:go|tej|tych|tego|tę|tą|ci|cie|im|ich|oma|ą|e|i|y|a)\b"
    BRACKET_CONTENT = r"\s*\([^)]*\)"


class HouseNumberPatterns:
    """Regex patterns for house number processing."""

    NO_NUMBER = r"\d"
    TOO_MANY_LETTERS = r"[a-zA-Z]{3,}"
    # Remove oficyna and everything following it from the house number.
    OFICINA_BLOCK = r"oficyna.*"
    PAREN_CONTENT = r"\(.*"
    # Patterns identifying plots, allotments and other non-building records.
    ROD_DZIALKA = r"(?:\b(?:działk[ai]?|dzialk[ai]?|rod|altanka|altana|garaż|r\.o\.d)\b|\bdz\.(?!\w)|-$)"
    REDUNDANT_INFO = r"lokal.*|\s*-*\s*front.*|lok.*|bud.*|paw.*|pawilon.*"
    TRAILING_DASH = r"-$"
    NUMBER_DASH_DESCRIPTION = r"^(\d+)\s*-\s*(?!\d+$)(?!\d+[a-zA-Z]$)(?![a-zA-Z]$)[^-]+$"
    PUNCT_TO_REMOVE = r" |_|--|'|^-$|^,|\s"


class SlashPatterns:
    """Regex patterns for slash processing in house numbers."""

    IN_NUMBER = r"/"
    SUFFIX_CAPTURE = r"/(.+)$"
    AND_AFTER = r"/.+$"


class DashPatterns:
    """Regex patterns for dash processing in house numbers."""

    SINGLE_DASH_RANGE = r"^[^-]*-[^-]*$"
    NUMBER_BEFORE_DASH = r"(\d+)-"
    NUMBER_AFTER_DASH = r"-(\d+)"
    LETTERS_BEFORE_DASH = r"([a-zA-Z]+)-"
    LETTERS_AFTER_DASH = r"-\d*([a-zA-Z]+)"


class ExtractionPatterns:
    """Regex patterns for extracting address components."""

    BASE_NUMBER = r"\d+"
    COMMA_NUMBER_LETTERS = r"\d+[a-zA-Z]+\s*,[a-zA-Z]"
    LEADING_NUMBER = r"^(\d+)"
    ADDR_NUMBER_EXTRACT = r"(\s+\d+.* $|\s$)"
    ADDR_STREET_EXTRACT = r"(.*\w)(?=\s+\d+.*$)"
    I_ORAZ = r" i | oraz "
