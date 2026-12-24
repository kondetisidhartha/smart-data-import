import pytest

from app.cleaning import values as v
from app.cleaning.values import Problem


@pytest.mark.parametrize(
    ("clean", "text", "expected"),
    [
        (v.clean_id, "12345674", "12345674"),
        (v.clean_id, "PRV-1234 5674", "12345674"),
        (v.clean_id, "1234566", "01234566"),  # Excel has removed the zero.
        (v.clean_name, "Dr. ANNA O'HARA", "Anna O'Hara"),
        (v.clean_name, "MCALLEN, MD", "McAllen"),
        (v.clean_name, "van der Berg", "van der Berg"),
        (v.clean_name, "Zoë", "Zoë"),
        (v.clean_specialty, "obstetrics & gynecology", "Obstetrics and Gynecology"),
        (v.clean_email, "<Anna@Example.com>", "anna@example.com"),
        (v.clean_phone, "+1 512.555.0101", "(512) 555-0101"),
        (v.clean_state, "new york", "NY"),
        (v.clean_state, "tx", "TX"),
        (v.clean_yes_no, "Y", "Yes"),
        (v.clean_yes_no, "0", "No"),
    ],
)
def test_values_are_written_in_one_way(clean, text, expected):
    assert clean(text) == expected


@pytest.mark.parametrize(
    ("clean", "text", "problem"),
    [
        (v.clean_id, "12345675", "check digit"),
        (v.clean_id, "1234567", "8 digits"),  # A zero at the start would not make it valid.
        (v.clean_id, "١٢٣٤٥٦٧٤", "8 digits"),
        (v.clean_name, "Anna 2", "not look like a name"),
        (v.clean_name, "=1+1", "not look like a name"),
        (v.clean_specialty, "heart doctor", "not on the list"),
        (v.clean_email, "anna@example", "not a complete"),
        (v.clean_phone, "555-0101", "10 digits"),
        (v.clean_phone, "512 555 0101 ext 4", "letters"),
        (v.clean_state, "Bavaria", "not a US state"),
        (v.clean_yes_no, "maybe", "Yes or No"),
    ],
)
def test_nothing_is_guessed(clean, text, problem):
    with pytest.raises(Problem, match=problem):
        clean(text)


@pytest.mark.parametrize(
    ("text", "order", "expected"),
    [
        ("2025-04-03", None, "2025-04-03"),
        ("2025-04-03 00:00:00", None, "2025-04-03"),
        ("23/04/2025", None, "2025-04-23"),
        ("04/23/25", None, "2025-04-23"),
        ("03/04/2025", "day", "2025-04-03"),
        ("03/04/2025", "month", "2025-03-04"),
        ("03.04.2025", "month", "2025-04-03"),  # Dots always mean that the day is first.
        ("April 3rd, 2025", None, "2025-04-03"),
        ("3-Apr-25", None, "2025-04-03"),
        ("45750", None, "2025-04-03"),  # The way Excel counts days
    ],
)
def test_dates(text, order, expected):
    assert v.clean_date(text, order) == expected


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("03/04/2025", "Which number"),
        ("31/02/2025", "does not exist"),
        ("2025-02-30", "does not exist"),
        ("soon", "not a date"),
        ("01/01/1890", "year"),
    ],
)
def test_wrong_and_unclear_dates(text, problem):
    with pytest.raises(Problem, match=problem):
        v.clean_date(text, None)


def test_the_order_of_dates_needs_a_proof():
    assert v.find_date_order(["03/04/2025", "23/04/2025"]) == ("day", "23/04/2025")
    assert v.find_date_order(["03/04/2025", "04/23/2025"]) == ("month", "04/23/2025")
    assert v.find_date_order(["03/04/2025", "23.04.2025"]) == (None, "")
    assert v.find_date_order(["23/04/2025", "04/23/2025"])[0] is None


def test_names_are_only_split_when_it_is_clear():
    assert v.split_name("Weber, Anna Maria") == ("Anna Maria", "Weber")
    assert v.split_name("Dr. Anna Weber, MD") == ("Anna", "Weber")
    with pytest.raises(Problem):
        v.split_name("Ana Maria del Castillo")
