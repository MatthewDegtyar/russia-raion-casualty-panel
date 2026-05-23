"""
20_parse_lua_populations.py — parse the per-federal-subject Wikipedia Lua
modules into a clean (place, federal_subject, latest_year, latest_population)
table covering every municipality and settlement Russian Wikipedia has data
for.

Lua module structure (per Module:Statistical/RUS-<CODE>):

    [HASH_NUMBER]={--PLACE_NAME
    {YEAR1, POP1, "SRC1"},
    {YEAR2, POP2, "SRC2"},
    ...
    },

We extract the comment after each [HASH]={-- as the place name and parse the
year/population tuples that follow. We keep the most recent year's population
for each place.

Outputs: data/processed/wiki_lua_populations.csv
  place_ru, federal_subject_ru, fs_code, latest_year, latest_pop, source_code
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "wiki_stat_modules"

# Map RUS-<CODE> -> federal subject Russian name (canonical form).
# Built from Module:Statistical/Regions but using the GADM/Mediazona-style
# Russian names so we can join to the panel cleanly.
CODE_TO_FS = {
    "RUS-ADY": "Республика Адыгея",
    "RUS-ALT": "Алтайский край",
    "RUS-AMU": "Амурская область",
    "RUS-ARK": "Архангельская область",
    "RUS-AST": "Астраханская область",
    "RUS-BAS": "Республика Башкортостан",
    "RUS-BEL": "Белгородская область",
    "RUS-BRY": "Брянская область",
    "RUS-BUR": "Республика Бурятия",
    "RUS-VLA": "Владимирская область",
    "RUS-VGG": "Волгоградская область",
    "RUS-VLG": "Вологодская область",
    "RUS-VOR": "Воронежская область",
    "RUS-DAG": "Республика Дагестан",
    "RUS-JEW": "Еврейская автономная область",
    "RUS-ZAB": "Забайкальский край",
    "RUS-IVA": "Ивановская область",
    "RUS-ING": "Республика Ингушетия",
    "RUS-IRK": "Иркутская область",
    "RUS-KAB": "Кабардино-Балкарская Республика",
    "RUS-KAG": "Калининградская область",
    "RUS-KAI": "Республика Калмыкия",
    "RUS-KAL": "Калужская область",
    "RUS-KAM": "Камчатский край",
    "RUS-KAO": "Карачаево-Черкесская Республика",
    "RUS-KAR": "Республика Карелия",
    "RUS-KEM": "Кемеровская область",
    "RUS-KIR": "Кировская область",
    "RUS-KOM": "Республика Коми",
    "RUS-KOS": "Костромская область",
    "RUS-KDA": "Краснодарский край",
    "RUS-KYA": "Красноярский край",
    "RUS-KGN": "Курганская область",
    "RUS-KRS": "Курская область",
    "RUS-LEN": "Ленинградская область",
    "RUS-LIP": "Липецкая область",
    "RUS-MAG": "Магаданская область",
    "RUS-MAR": "Республика Марий Эл",
    "RUS-MOR": "Республика Мордовия",
    "RUS-MOS": "Московская область",
    "RUS-MUR": "Мурманская область",
    "RUS-NEN": "Ненецкий автономный округ",
    "RUS-NIZ": "Нижегородская область",
    "RUS-NGR": "Новгородская область",
    "RUS-NVS": "Новосибирская область",
    "RUS-OMS": "Омская область",
    "RUS-ORE": "Оренбургская область",
    "RUS-ORL": "Орловская область",
    "RUS-PNZ": "Пензенская область",
    "RUS-PER": "Пермский край",
    "RUS-PRI": "Приморский край",
    "RUS-PSK": "Псковская область",
    "RUS-ROS": "Ростовская область",
    "RUS-RYA": "Рязанская область",
    "RUS-SAM": "Самарская область",
    "RUS-SPB": "Санкт-Петербург",
    "RUS-SAR": "Саратовская область",
    "RUS-SAK": "Сахалинская область",
    "RUS-SVE": "Свердловская область",
    "RUS-SMO": "Смоленская область",
    "RUS-STA": "Ставропольский край",
    "RUS-TAM": "Тамбовская область",
    "RUS-TVE": "Тверская область",
    "RUS-TOM": "Томская область",
    "RUS-TUL": "Тульская область",
    "RUS-TYU": "Тюменская область",
    "RUS-UDM": "Удмуртская Республика",
    "RUS-ULY": "Ульяновская область",
    "RUS-KHA": "Хабаровский край",
    "RUS-CHE": "Челябинская область",
    "RUS-CHA": "Чеченская Республика",
    "RUS-CHV": "Чувашская Республика",
    "RUS-CHU": "Чукотский автономный округ",
    "RUS-SAH": "Республика Саха (Якутия)",
    "RUS-YAR": "Ярославская область",
    "RUS-MOW": "Москва",
    "RUS-TUV": "Республика Тыва",
    "RUS-KHK": "Республика Хакасия",
    "RUS-NEN": "Ненецкий автономный округ",
    "RUS-ALR": "Республика Алтай",
    "RUS-YAN": "Ямало-Ненецкий автономный округ",
    "RUS-MGS": "Магаданская область",
    "RUS-CHV": "Чувашская Республика",
    "RUS-SEV": "Севастополь",
    "RUS-LIP": "Липецкая область",
}

# Parse [HASH]={--PLACE\n ...year,pop tuples... },
PLACE_RE = re.compile(
    r"\[\d+\]\s*=\s*\{\s*--\s*([^\n\r]+?)\s*\n"        # [hash]={--PLACE
    r"((?:\s*\{\d{4}\s*,\s*-?\d[\d\s]*\s*,[^}]*\}\s*,?\s*)+)"  # {YEAR,POP,SRC},
)
TUPLE_RE = re.compile(r"\{(\d{4})\s*,\s*(-?\d[\d\s]*)\s*,\s*\"([^\"]*)\"")


def parse_module(text: str, code: str) -> list[dict]:
    rows = []
    for m in PLACE_RE.finditer(text):
        place = m.group(1).strip()
        # Strip trailing comments or annotations from the place name
        place = re.sub(r"\s*\[.*$", "", place).strip()
        tuples = TUPLE_RE.findall(m.group(2))
        if not tuples:
            continue
        # Pick the most recent year
        parsed = [(int(y), int(p.replace(" ", "")), src) for y, p, src in tuples]
        latest = max(parsed, key=lambda x: x[0])
        rows.append({
            "place_ru": place,
            "federal_subject_ru": CODE_TO_FS.get(code, code),
            "fs_code": code,
            "latest_year": latest[0],
            "latest_pop": latest[1],
            "source_code": latest[2],
        })
    return rows


def main() -> None:
    all_rows: list[dict] = []
    unknown_codes: set[str] = set()
    for path in sorted(RAW_DIR.glob("*.lua")):
        code = path.stem
        if code not in CODE_TO_FS:
            unknown_codes.add(code)
        text = path.read_text(encoding="utf-8")
        rows = parse_module(text, code)
        all_rows.extend(rows)
        print(f"  {code:<10} {len(rows):>6} places")

    if unknown_codes:
        print(f"\nCodes without FS mapping (skipped from FS-name resolution): {sorted(unknown_codes)}")

    df = pd.DataFrame(all_rows)
    out = ROOT / "data" / "processed" / "wiki_lua_populations.csv"
    df.to_csv(out, index=False)
    print(f"\nWrote {out}: {len(df):,} rows")
    print(f"Distinct federal subjects: {df['federal_subject_ru'].nunique()}")
    print(f"Most recent year distribution:")
    print(df["latest_year"].value_counts().sort_index(ascending=False).head(10).to_string())


if __name__ == "__main__":
    main()
