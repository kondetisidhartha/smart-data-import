"""The fields of the clean table."""

from collections.abc import Callable
from dataclasses import dataclass

from .values import (
    DateOrder,
    Problem,
    UnclearDateError,
    clean_date,
    clean_email,
    clean_id,
    clean_name,
    clean_phone,
    clean_specialty,
    clean_state,
    clean_yes_no,
    split_name,
)


@dataclass(frozen=True)
class Field:
    name: str
    label: str
    about: str  # Also tells the AI what belongs here
    clean: Callable[[str], str] | None  # None: a date, which also needs the order
    is_required: bool = True

    def apply(self, text: str, order: DateOrder | None) -> str:
        return self.clean(text) if self.clean else clean_date(text, order)


FIELDS = {
    field.name: field
    for field in (
        Field("provider_id", "Provider ID", "Number of the provider, 8 digits", clean_id),
        Field("first_name", "First name", "Given name of the provider", clean_name),
        Field("last_name", "Last name", "Family name of the provider", clean_name),
        Field("specialty", "Specialty", "Medical field, like Cardiology", clean_specialty),
        Field("state", "State", "US state where the provider works", clean_state),
        Field("start_date", "Start date", "First day of the contract", None),
        Field("end_date", "End date", "Last day of the contract", None, False),
        Field("email", "Email", "Email address of the provider", clean_email, False),
        Field("phone", "Phone", "Phone number of the provider, not a fax", clean_phone, False),
        Field(
            "new_patients",
            "New patients",
            "Does the provider accept new patients?",
            clean_yes_no,
            False,
        ),  # fmt: skip
    )
}

# One column of the file can also hold the first and the last name together.
FULL_NAME = "full_name"
TARGETS = {FULL_NAME: "First and last name together in one column"} | {
    field.name: field.about for field in FIELDS.values()
}


def share_that_fits(target: str, values: list[str]) -> float:
    """How many of the values could belong to this field? Unclear dates are still dates."""

    def fits(text: str) -> bool:
        try:
            if target == FULL_NAME:
                split_name(text)
            else:
                FIELDS[target].apply(text, None)
        except UnclearDateError:
            return True
        except Problem:
            return False
        return True

    return sum(map(fits, values)) / len(values) if values else 0.0
