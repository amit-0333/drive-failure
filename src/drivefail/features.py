"""Features: current value and change over past days."""


def feature_names(raw: list[str], windows: list[int]) -> list[str]:
    return raw + [f"{c}_chg{w}" for w in windows for c in raw]


def feature_query(source: str, raw: list[str], windows: list[int]) -> str:
    select = ["c.serial_number", "c.date"]
    select += [f"CAST(c.{c} AS FLOAT) AS {c}" for c in raw]
    joins = []
    for w in windows:
        select += [f"CAST(c.{c} - p{w}.{c} AS FLOAT) AS {c}_chg{w}" for c in raw]
        joins.append(
            f"LEFT JOIN {source} p{w} ON p{w}.serial_number = c.serial_number "
            f"AND p{w}.date = c.date - {w}"
        )
    return f"SELECT {', '.join(select)} FROM {source} c {' '.join(joins)}"