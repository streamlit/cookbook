"""Try a local forecast or track a remote one across Streamlit reruns."""

import os
from http.client import HTTPException
from uuid import uuid4

import streamlit as st

from forecast import TRIALS, observe, simulate

st.title("How often will stock run out?")
st.caption("100,000 simulated months with synthetic demand. One forecast per browser session.")
hosted = os.getenv("FORECAST_MODE") == "hosted"
if hosted:
    st.warning("Hosted mode. Submitting a job can spend project credit.")
    try:
        config = st.secrets["primitive"]
        target = (config["project_id"], config["version_id"])
        if not all((*target, config["api_key"])):
            raise ValueError
    except (FileNotFoundError, KeyError, ValueError):
        st.error("Configure the development project in Streamlit secrets first.")
        st.stop()
else:
    st.info("Local mode. The calculation runs here and makes no API calls.")
    target = None

submitted = False
if "forecast" not in st.session_state:
    with st.form("stock"):
        stock = st.number_input("Units on hand", 0, 600, 300)
        submitted = st.form_submit_button("Submit to Primitive" if hosted else "Calculate locally")
    if not submitted:
        st.stop()
    # Freeze the input and key before any API request.
    st.session_state.forecast = {"stock": stock, "key": uuid4().hex, "target": target}

forecast = st.session_state.forecast
if forecast["target"] != target:
    st.error("The project or mode changed. Check the original run before continuing.")
    st.stop()

if not hosted and "output" not in forecast:
    forecast["output"] = simulate(forecast["stock"])
    forecast["status"] = "succeeded"
    st.rerun()

st.write(f"Starting stock: {forecast['stock']} units")
if "handle" in forecast:
    st.code(forecast["handle"])
if "output" in forecast:
    result = forecast["output"]
    st.metric("Months with a stockout", f"{result['stockouts'] / TRIALS:.3%}")
    st.metric("Average unmet units per month", f"{result['totalShortfall'] / TRIALS:.2f}")
elif forecast.get("status") in {"failed", "cancelled", "timed_out"}:
    st.error(f"Forecast ended: {forecast['status']}")
else:
    st.caption("Keep this tab open. Reloading the page can discard the saved request.")
    if "handle" in forecast:
        st.write(forecast.get("status", "Accepted"))
    if forecast.get("uncertain"):
        st.error("Could not confirm the run. Check the project before retrying.")
    if submitted or st.button("Check status" if "handle" in forecast else "Retry the same request"):
        try:
            observe(config, forecast)
            forecast["uncertain"] = False
        except (HTTPException, OSError, ValueError, KeyError, TypeError):
            forecast["uncertain"] = True
        st.rerun()
    st.stop()

if st.button("New forecast"):
    del st.session_state.forecast
    st.rerun()
