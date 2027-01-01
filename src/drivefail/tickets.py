import logging
import os
import sys
from pathlib import Path

import duckdb
from langchain_core.language_models import BaseChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_nvidia_ai_endpoints import ChatNVIDIA

from drivefail.config import ROOT, load_config

log = logging.getLogger(__name__)
MODEL = "nvidia/nemotron-3.5-lightning-30b-a3b"
NAMES = {
    "smart_5_raw": "Reallocated sectors",
    "smart_187_raw": "Reported uncorrectable errors",
    # "smart_188_raw": "Command timeouts",
    "smart_197_raw": "Pending sectors",
    "smart_198_raw": "Offline uncorrectable sectors",
    "smart_9_raw": "Power-on hours",
}
SYSTEM = (
    "Write 2 or 3 plain sentences for a technician about these drive readings. "
    "Use only the numbers given. Do not guess a cause, change the action, "
    "or give a date of failure."
)
PROMPT = ChatPromptTemplate.from_messages(
    [("system", SYSTEM), ("human", "{readings}")]
)


def load_key(path: Path = ROOT / ".env") -> None:
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            name, found, value = line.partition("=")
            if found and name.strip() == "NVIDIA_API_KEY":
                os.environ.setdefault(name.strip(), value.strip().strip("\"'"))
    if not os.environ.get("NVIDIA_API_KEY"):
        raise ValueError("NVIDIA_API_KEY is missing from .env")


def write_ticket(alert: dict, readings: dict, llm: BaseChatModel) -> str:
    text = "\n".join(
        f"{NAMES[k]}: now {now:.0f}, 7 days earlier "
        f"{'unknown' if before is None else f'{before:.0f}'}"
        for k, (now, before) in readings.items()
    )
    chain = PROMPT | llm | StrOutputParser()
    summary = ""
    for attempt in range(1, 4):
        summary = chain.invoke({"readings": text}).strip()
        if summary:
            break
        log.warning("Empty reply, attempt %d of 3", attempt)
    summary = summary or "Not available. Use the readings above."
    return (
        f"# Maintenance ticket: {alert['serial_number']}\n\n"
        f"- Date: {alert['date']}\n"
        f"- Risk score (not a probability): {alert['score']:.3f}\n"
        "- Action: inspect and plan replacement\n\n"
        "## Readings\n\n- " + text.replace("\n", "\n- ") + "\n\n"
        f"## Summary (AI-written, please check)\n\n{summary}\n"
    )


def fetch(serial: str | None = None, day=None) -> tuple[dict, dict]:
    export = load_config().export_dir
    alerts = (export.parent / "output" / "alerts.parquet").as_posix()
    replay = (export / "replay.parquet").as_posix()
    columns = ", ".join(NAMES)
    with duckdb.connect() as con:
        row = con.execute(
            "SELECT serial_number, CAST(date AS DATE), score FROM read_parquet(?) "
            "WHERE serial_number = coalesce(?, serial_number) "
            "AND CAST(date AS DATE) = coalesce(?, CAST(date AS DATE)) "
            "ORDER BY date DESC, is_new DESC, score DESC LIMIT 1",
            [alerts, serial, day],
        ).fetchone()
        if row is None:
            raise ValueError("No alert found for that drive")
        alert = dict(zip(("serial_number", "date", "score"), row))

        def values(days_back: int):
            return con.execute(
                f"SELECT {columns} FROM read_parquet(?) WHERE serial_number = ? "
                f"AND date = CAST(? AS DATE) - {days_back}",
                [replay, alert["serial_number"], alert["date"]],
            ).fetchone()

        now, before = values(0), values(7) or [None] * len(NAMES)
    readings = {k: (a, b) for k, a, b in zip(NAMES, now, before) if a is not None}
    return alert, readings


def run() -> None:
    load_key()
    alert, readings = fetch(sys.argv[1] if len(sys.argv) > 1 else None)
    llm = ChatNVIDIA(
        model=MODEL, temperature=0.2, max_completion_tokens=2048, timeout=180
    )
    ticket = write_ticket(alert, readings, llm)
    folder = load_config().export_dir.parent / "output" / "tickets"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{alert['serial_number']}_{alert['date']}.md"
    path.write_text(ticket, encoding="utf-8")
    log.info("Saved %s\n%s", path, ticket)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
    run()