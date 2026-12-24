"""Creates the two invented sample files: uv run python -m samples.make_files

All people are invented. The addresses end in example.com and the phone numbers use 555-01xx,
which nobody can own.
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook

from app.cleaning.values import SPECIALTIES, STATES, is_valid_id

TARGET = Path(__file__).parent.parent / "app" / "static" / "samples"
FIRST = (
    "Mira Jonas Tessa Omar Lina Victor Hana Felix Nora Ravi Clara Diego Ines Paul Yuki Marta "
    "Samir Greta Leon Aisha Bruno Elif Hugo Priya"
).split()
LAST = (
    "Falkner Okoro Lindgren McAllen Petrov Sandoval Brandt Iyer Moreau Tanaka Whitlock Novak "
    "Osei Hartley Dubois Karlsen Reyes O'Hara Vance Castell Nakamura Bellamy Thorne Quist"
).split()


def make_id(rng: random.Random, start: str = "") -> str:
    digits = start + "".join(rng.choices("0123456789", k=7 - len(start)))
    return next(digits + last for last in "0123456789" if is_valid_id(digits + last))


def make_people(rng: random.Random, count: int) -> list[dict]:
    people = []
    for index in range(count):
        first, last = FIRST[index % len(FIRST)], LAST[(index * 7) % len(LAST)]
        people.append(
            {
                "id": make_id(rng, "0" if index % 6 == 0 else rng.choice("12345")),
                "first": first,
                "last": last,
                "specialty": rng.choice(SPECIALTIES),
                "state": rng.choice(["TX", "CA", "OH", "NY", "FL", "WA"]),
                "start": date(2021, 1, 4) + timedelta(days=rng.randrange(1500)),
                "phone": f"{rng.choice([512, 415, 614, 212])}55501{index:02}",
                "email": f"{first}.{last}@example.com".lower().replace("'", ""),
                "open": rng.random() < 0.6,
            }
        )
    return people


def make_roster(rng: random.Random) -> None:
    """Excel file from a clinic: typed by hand."""
    people = make_people(rng, 24)
    book = Workbook()
    sheet = book.active
    sheet.append(["Riverbend Clinics: provider roster"])
    sheet.append([])
    sheet.append(
        ["Provider No", "First Name", "Surname", "Field of practice", "State", "On board since",
         "Until", "E-Mail", "Direct line", "Fax", "Taking new patients?", "Comment"]
    )  # fmt: skip
    odd = {1: "heart doctor", 4: "Peds", 7: "Dermatolgy", 10: "skin specialist", 13: "Shrink"}
    for index, person in enumerate(people):
        phone = person["phone"]
        sheet.append(
            [
                int(person["id"]),  # Excel loses the zeros at the start.
                person["first"].upper() if index % 5 == 2 else person["first"],
                person["last"].upper() if index % 5 == 2 else person["last"],
                odd.get(index, person["specialty"]),
                STATES[person["state"]].replace("_", " ") if index % 3 == 0 else person["state"],
                person["start"]
                if index % 4
                else person["start"].strftime("%B %d, %Y").replace(" 0", " "),
                person["start"] + timedelta(days=730) if index % 5 == 0 else None,
                person["email"],
                f"{phone[:3]}.{phone[3:6]}.{phone[6:]}" if index % 2 else f"+1 {phone}",
                f"{phone[:3]}-555-0199",
                rng.choice(["Y", "yes"]) if person["open"] else rng.choice(["N", "no"]),
                "back office will confirm" if index == 6 else None,
            ]
        )
    sheet["H9"] = "nora.moreau@example"  # Not complete
    sheet["G9"] = date(2019, 1, 1)  # Before the start
    sheet["C18"] = None
    sheet.append([cell.value for cell in sheet[8]])  # An exact copy
    sheet.append(["Total: 24 providers"])
    book.save(TARGET / "clinic-roster.xlsx")


def make_export(rng: random.Random) -> None:
    """CSV file from another system: short names, full names, dates that start with the day."""
    people = make_people(rng, 30)[6:]
    short = {
        "Cardiology": "cardio", "Orthopedics": "Ortho", "Obstetrics and Gynecology": "OB/GYN",
        "Emergency Medicine": "ER physician", "Family Medicine": "GP",
    }  # fmt: skip
    lines = [["prv_nr", "prv_nm", "dob", "spec_cd", "st", "eff_dt", "trm_dt", "tel1", "mail"]]
    for index, person in enumerate(people):
        phone = person["phone"]
        start = person["start"]
        lines.append(
            [
                f"PRV-{person['id'][:4]} {person['id'][4:]}" if index % 4 == 0 else person["id"],
                f"{person['last']}, {person['first']}{' MD' if index % 7 == 3 else ''}",
                f"{rng.randint(10, 28)}/{rng.randint(1, 12):02}/{rng.randint(1958, 1990)}",
                short.get(person["specialty"], person["specialty"]),
                person["state"].lower() if index % 5 == 0 else person["state"],
                start.strftime("%d/%m/%Y"),
                (start + timedelta(days=1095)).strftime("%d/%m/%Y") if index % 6 == 0 else "n/a",
                f"({phone[:3]}) {phone[3:6]}-{phone[6:]}" if index % 3 else phone,
                person["email"],
            ]
        )
    lines[5][0] = lines[5][0][:-1] + str((int(lines[5][0][-1]) + 3) % 10)  # Wrong check digit
    lines[9][1] = "Ana Maria del Castillo"  # Where does the last name start?
    lines[14][7] = "555-0114"  # Without an area code
    lines[17][3] = "Front desk"  # Not a specialty
    lines.append([*lines[3][:8], "new.address@example.com"])  # Same ID, other email
    with open(TARGET / "partner-export.csv", "w", newline="") as file:
        csv.writer(file, delimiter=";").writerows(lines)


if __name__ == "__main__":
    TARGET.mkdir(exist_ok=True)
    make_roster(random.Random(11))
    make_export(random.Random(23))
