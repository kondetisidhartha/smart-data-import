"""Invented tables with the right answers. The names are as people and old systems write them."""

import random

from app.cleaning.values import SPECIALTIES, STATES
from samples.make_files import make_people


def _dates(person: dict) -> str:
    return person["start"].strftime("%m/%d/%Y")


# How the values of each kind of column look. The kinds after the empty line belong to no field.
VALUES = {
    "provider_id": lambda p, r: p["id"],
    "first_name": lambda p, r: p["first"],
    "last_name": lambda p, r: p["last"],
    "full_name": lambda p, r: f"{p['last']}, {p['first']}",
    "specialty": lambda p, r: p["specialty"],
    "state": lambda p, r: p["state"],
    "start_date": lambda p, r: _dates(p),
    "end_date": lambda p, r: _dates(p),
    "email": lambda p, r: p["email"],
    "phone": lambda p, r: p["phone"],
    "new_patients": lambda p, r: "Y" if p["open"] else "N",
    #
    "fax": lambda p, r: p["phone"][:6] + "0199",
    "birthday": lambda p, r: f"{r.randint(1, 12)}/{r.randint(1, 28)}/{r.randint(1955, 1990)}",
    "yes_no": lambda p, r: r.choice("YN"),
    "note": lambda p, r: r.choice(["call first", "see contract", "moved office", "ok"]),
    "number": lambda p, r: str(r.randint(100, 999)),
    "city": lambda p, r: r.choice(["Springfield", "Riverton", "Fairview", "Lakeside"]),
    "other_state": lambda p, r: r.choice(list(STATES)),
    "slang": lambda p, r: r.choice(["cardio", "ortho", "peds", "derm", "GP"]),
}
FIELDS_WITH_OTHER_VALUES = {"slang": "specialty"}

# Name of the column : kind of the values
COLUMN_CASES = {
    "clear": "Provider ID:provider_id | First Name:first_name | Last Name:last_name | Specialty:specialty | State:state | Start Date:start_date | End Date:end_date | Email:email | Phone:phone",
    "everyday": "ID no.:provider_id | Forename:first_name | Family name:last_name | Area of medicine:specialty | Based in:state | Joined:start_date | Left:end_date | Contact mail:email | Mobile:phone | Room:number",
    "old system": "PROV_KEY:provider_id | F_NM:first_name | L_NM:last_name | SPCLTY:specialty | ST_CD:state | EFF_DT:start_date | TERM_DT:end_date | EML_ADDR:email | PH_NBR:phone | FX_NBR:fax",
    "German": "Nummer:provider_id | Vorname:first_name | Nachname:last_name | Fachgebiet:specialty | Bundesstaat:state | Beginn:start_date | Ende:end_date | Telefon:phone | Geburtstag:birthday",
    "Spanish": "Código:provider_id | Nombre:first_name | Apellido:last_name | Especialidad:slang | Estado:state | Fecha de inicio:start_date | Correo:email | Teléfono:phone | Ciudad:city",
    "full name": "Physician:full_name | Dept:specialty | Region:state | Hired:start_date | Contract ends:end_date | Tel:phone | Telefax:fax | Remarks:note",
    "similar dates": "Provider number:provider_id | Name:full_name | Practice:slang | State:state | DOB:birthday | Active from:start_date | Active to:end_date | Last call:birthday",
    "similar answers": "No:provider_id | First:first_name | Last:last_name | Discipline:specialty | State:state | Since:start_date | Panel open:new_patients | Board certified:yes_no | Parking:yes_no",
    "similar states": "Prov ID:provider_id | Given:first_name | Surname:last_name | Specialism:slang | Work state:state | Birth state:other_state | Go-live:start_date | Accepting?:new_patients",
    "contacts": "Ref:provider_id | Doctor:full_name | Field:specialty | ST:state | From:start_date | Until:end_date | Office line:phone | Fax line:fax | Mailbox:email | Assistant present:yes_no",
}  # fmt: skip

WORD_CASES = {
    "heart specialist": "Cardiology", "cards": "Cardiology", "Kardiologie": "Cardiology",
    "skin doctor": "Dermatology", "derm": "Dermatology", "ED physician": "Emergency Medicine",
    "A&E": "Emergency Medicine", "family doctor": "Family Medicine", "GP": "Family Medicine",
    "internist": "Internal Medicine", "neuro": "Neurology", "brain and nerves": "Neurology",
    "OBGYN": "Obstetrics and Gynecology", "women's health": "Obstetrics and Gynecology",
    "cancer care": "Oncology", "ortho": "Orthopedics", "bone surgeon": "Orthopedics",
    "peds": "Pediatrics", "children's doctor": "Pediatrics", "mental health": "Psychiatry",
    "x-ray and imaging": "Radiology", "Pediatrcs": "Pediatrics", "Radiolgy": "Radiology",
    # Not on the list, or not a specialty at all
    "dentist": None, "receptionist": None, "eye doctor": None, "see contract": None,
    "Texas": None, "urologist": None, "n.n.": None,
}  # fmt: skip

assert set(WORD_CASES.values()) - {None} <= set(SPECIALTIES)


def make_table(case: str) -> tuple[list[str], list[list[str]], list[str]]:
    """Returns the names of the columns, the rows, and the right field for every column."""
    rng = random.Random(case)
    parts = [part.strip().rsplit(":", 1) for part in COLUMN_CASES[case].split("|")]
    rows = [[VALUES[kind](person, rng) for _, kind in parts] for person in make_people(rng, 20)]
    answers = [
        FIELDS_WITH_OTHER_VALUES.get(kind, kind if list(VALUES).index(kind) < 11 else "ignore")
        for _, kind in parts
    ]
    return [name for name, _ in parts], rows, answers
