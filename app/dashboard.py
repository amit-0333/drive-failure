import time

import streamlit as st
from langchain_nvidia_ai_endpoints import ChatNVIDIA

from drivefail.config import load_config
from drivefail.dashboard_data import alert_days, alerts_on, history
from drivefail.tickets import MODEL, fetch, load_key, write_ticket

EXPORT = load_config().export_dir
ALERTS = EXPORT.parent / "output" / "alerts.parquet"

st.set_page_config(page_title="Drive failure alerts", layout="wide")
st.title("Drive failure early warning")
st.caption("Demo replay of historical Backblaze data, not live monitoring.")

if not ALERTS.exists():
    st.error("No alerts file. Run the replay first.")
    st.stop()

days = alert_days(ALERTS)
if "day" not in st.session_state:
    st.session_state.day = days[-1]
if st.session_state.pop("step", False):
    st.session_state.day = days[days.index(st.session_state.day) + 1]

playing = st.sidebar.toggle("Play")
day = st.sidebar.select_slider("Date", options=days, key="day")

alerts = alerts_on(ALERTS, day)
left, right = st.columns(2)
left.metric("Alerts", len(alerts))
right.metric("New alerts", int(alerts.is_new.sum()))
st.dataframe(alerts, hide_index=True)

if not alerts.empty:
    serial = st.selectbox("Drive", alerts.serial_number)
    readings = history(EXPORT / "replay.parquet", serial, day).set_index("date")
    labels = {
        "smart_5_raw": "Reallocated sectors",
        "smart_187_raw": "Reported uncorrectable errors",
        "smart_197_raw": "Pending sectors",
    }
    for column, (name, label) in zip(st.columns(3), labels.items()):
        column.write(label)
        column.line_chart(readings[name])

    key = f"ticket_{serial}_{day}"
    if st.button("Make ticket", disabled=playing):
        try:
            load_key()
            llm = ChatNVIDIA(
                model=MODEL, temperature=0.2,
                max_completion_tokens=4096, timeout=180)
            with st.spinner("Writing ticket..."):
                st.session_state[key] = write_ticket(*fetch(serial, day), llm)
        except Exception as error:  # noqa: BLE001
            st.error(f"Could not make a ticket: {type(error).__name__}")
    if key in st.session_state:
        st.markdown(st.session_state[key])

if playing and day != days[-1]:
    time.sleep(2)
    st.session_state.step = True
    st.rerun()
    