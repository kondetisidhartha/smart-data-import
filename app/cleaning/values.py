"""Cleans one value at a time. A value that cannot be cleaned safely raises a Problem."""

import re
from datetime import date, datetime, timedelta
from typing import Literal

DateOrder = Literal["day", "month"]  # What comes first in 03/04/2025?

SPECIALTIES = [
    "Cardiology", "Dermatology", "Emergency Medicine", "Family Medicine", "Internal Medicine",
    "Neurology", "Obstetrics and Gynecology", "Oncology", "Orthopedics", "Pediatrics",
    "Psychiatry", "Radiology",
]  # fmt: skip

STATES = dict(
    pair.split(":")
    for pair in (
        "AL:Alabama AK:Alaska AZ:Arizona AR:Arkansas CA:California CO:Colorado CT:Connecticut "
        "DE:Delaware DC:District_of_Columbia FL:Florida GA:Georgia HI:Hawaii ID:Idaho "
        "IL:Illinois IN:Indiana IA:Iowa KS:Kansas KY:Kentucky LA:Louisiana ME:Maine MD:Maryland "
        "MA:Massachusetts MI:Michigan MN:Minnesota MS:Mississippi MO:Missouri MT:Montana "
        "NE:Nebraska NV:Nevada NH:New_Hampshire NJ:New_Jersey NM:New_Mexico NY:New_York "
        "NC:North_Carolina ND:North_Dakota OH:Ohio OK:Oklahoma OR:Oregon PA:Pennsylvania "
        "RI:Rhode_Island SC:South_Carolina SD:South_Dakota TN:Tennessee TX:Texas UT:Utah "
        "VT:Vermont VA:Virginia WA:Washington WV:West_Virginia WI:Wisconsin WY:Wyoming"
    ).split()
)
STATE_CODES = {name.replace("_", " ").lower(): code for code, name in STATES.items()}

EMPTY = {"", "-", "--", "n/a", "na", "none", "null", "?", "tbd", "unknown"}
YES, NO = {"yes", "y", "true", "1", "x", "ja"}, {"no", "n", "false", "0", "nein"}


class Problem(ValueError):
    """The text is shown to the visitor."""


class UnclearDateError(Problem):
    """A real date, but day and month could be swapped."""


def is_valid_id(digits: str) -> bool:
    """The last of the 8 digits is a check digit (Luhn), so most typing mistakes are noticed."""
    if not re.fullmatch(r"[0-9]{8}", digits):
        return False
    total = 0
    for place, digit in enumerate(reversed(digits)):
        number = int(digit) * (2 if place % 2 else 1)
        total += number - 9 if number > 9 else number
    return total % 10 == 0


def clean_id(text: str) -> str:
    digits = re.sub(r"^(id|prv|no)\b|[\s.\-#]", "", text, flags=re.I)
    if is_valid_id(digits):
        return digits
    # Excel turns 01234567 into the number 1234567. The check digit proves what was lost.
    if re.fullmatch(r"[0-9]{5,7}", digits) and is_valid_id(digits.zfill(8)):
        return digits.zfill(8)
    if re.fullmatch(r"[0-9]{8}", digits):
        raise Problem("The check digit is wrong, so there is a typing mistake in this ID.")
    raise Problem("An ID has 8 digits.")


def clean_name(text: str) -> str:
    name = re.sub(r"^(dr|prof|mr|mrs|ms)\b\.?\s*", "", text, flags=re.I)
    name = re.sub(r",?\s*\b(md|do|phd|m\.d\.|d\.o\.)$", "", name, flags=re.I).strip()
    if not re.fullmatch(r"[^\W\d_](?:[^\W\d_]|[ .'’\-])*", name):
        raise Problem("This does not look like a name.")
    if name.isupper() and len(name) > 2 or name.islower():
        name = re.sub(r"[^\W\d_]+", lambda word: word[0].capitalize(), name.lower())
        name = re.sub(r"\bMc([a-z])", lambda match: f"Mc{match[1].upper()}", name)
    return name


def split_name(text: str) -> tuple[str, str]:
    """Returns the first and the last name."""
    text = re.sub(r",?\s*\b(md|do|phd|m\.d\.|d\.o\.)$", "", text, flags=re.I)
    text = re.sub(r"^(dr|prof|mr|mrs|ms)\b\.?\s*", "", text, flags=re.I).strip()
    if text.count(",") == 1:
        last, first = (part.strip() for part in text.split(","))
        return first, last
    parts = text.split()
    if len(parts) == 2:
        return parts[0], parts[1]
    raise Problem("It is not clear where the last name starts.")


def clean_specialty(text: str) -> str:
    for specialty in SPECIALTIES:
        if text.lower().replace("&", "and") == specialty.lower():
            return specialty
    raise Problem("This is not on the list of specialties.")


def clean_email(text: str) -> str:
    email = re.sub(r"^mailto:", "", text, flags=re.I).strip("<> ").lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9._%+\-]*@[a-z0-9\-]+(\.[a-z0-9\-]+)*\.[a-z]{2,}", email):
        raise Problem("This is not a complete email address.")
    return email


def clean_phone(text: str) -> str:
    if re.search(r"[^\W\d_]", text):
        raise Problem("There are letters in this phone number.")
    digits = re.sub(r"[^0-9]", "", text)
    if len(digits) == 11 and digits[0] == "1":
        digits = digits[1:]
    if len(digits) != 10 or digits[0] in "01":
        raise Problem("A US phone number has 10 digits.")
    return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"


def clean_state(text: str) -> str:
    if text.upper() in STATES:
        return text.upper()
    code = STATE_CODES.get(text.lower())
    if not code:
        raise Problem("This is not a US state.")
    return code


def clean_yes_no(text: str) -> str:
    if text.lower() in YES:
        return "Yes"
    if text.lower() in NO:
        return "No"
    raise Problem("Please write Yes or No.")


NUMERIC_DATE = re.compile(r"(\d{1,2})([/.\-])(\d{1,2})\2(\d{4}|\d{2})")
WORD_DATES = [f"{words} %{year}" for words in ("%d %b", "%d %B", "%b %d", "%B %d") for year in "Yy"]


def clean_date(text: str, order: DateOrder | None) -> str:
    result = read_date(text, order)
    if not 1950 <= result.year <= 2100:
        raise Problem("The year of this date looks wrong.")
    return result.isoformat()


def read_date(text: str, order: DateOrder | None) -> date:
    text = re.sub(r"[ T]\d{1,2}:\d{2}(:\d{2})?$", "", text)
    try:
        if re.fullmatch(r"\d{4}-\d{1,2}-\d{1,2}", text):
            return date(*map(int, text.split("-")))
        if re.fullmatch(r"[2-6]\d{4}", text):  # Excel counts the days since 1899-12-30.
            return date(1899, 12, 30) + timedelta(days=int(text))
        if match := NUMERIC_DATE.fullmatch(text):
            first, mark, second, year = int(match[1]), match[2], int(match[3]), int(match[4])
            year += 0 if year > 99 else 2000 if year <= 50 else 1900
            if mark == ".":
                order = "day"  # Dates with dots always start with the day.
            elif first > 12 or first == second:
                order = "day"
            elif second > 12:
                order = "month"
            if not order:
                raise UnclearDateError("Which number is the day, and which one is the month?")
            day, month = (first, second) if order == "day" else (second, first)
            return date(year, month, day)
    except ValueError as problem:
        if isinstance(problem, Problem):
            raise
        raise Problem("This date does not exist.") from problem
    words = " ".join(re.sub(r"[,.\-]|(?<=\d)(st|nd|rd|th)\b", " ", text).split())
    for pattern in WORD_DATES:
        try:
            return datetime.strptime(words, pattern).date()
        except ValueError:
            continue
    raise Problem("This is not a date.")


def find_date_order(values: list[str]) -> tuple[DateOrder | None, str]:
    """Looks for a date that only works one way, like 23/04/2025. Also returns that date."""
    found: dict[DateOrder, str] = {}
    for text in values:
        match = NUMERIC_DATE.match(text)
        if match and match[2] != ".":
            if int(match[1]) > 12:
                found.setdefault("day", text)
            elif int(match[3]) > 12:
                found.setdefault("month", text)
    if len(found) == 1:
        return next(iter(found.items()))
    return None, " and ".join(found.values())  # Both ways are in use, or there is no proof.
