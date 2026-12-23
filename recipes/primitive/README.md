# Track a stock forecast across Streamlit reruns

## Overview

A button submits a calculation. Checking progress or changing a widget should never submit it again. This recipe stores the input, request key and eventual run ID in [Session State](https://docs.streamlit.io/develop/concepts/architecture/session-state). A form collects a single stock level. Each subsequent action either retries the same unconfirmed request or reads the saved run.

The default mode runs a seeded Python simulation on your machine. It samples 30 days of uniform demand from 0 to 20 units for each of 100,000 synthetic months. Use the results to test the app. Real demand needs a model fitted to your own data.

## Run locally

Use Python 3.11 or later. No API key or deployment is needed. From the Cookbook root on macOS or Linux run

```sh
cd recipes/primitive
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
streamlit run streamlit_app.py --server.address 127.0.0.1
```

Choose **Calculate locally** at 300 units. Expect stockouts in 49.415% of months. Choose **New forecast** to try another value.

The second [AppTest](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest) simulates a remote submission whose reply gets lost. It checks that a rerun sends nothing, an explicit retry reuses the same input and key, and all status checks use the original run ID, even after an unexpected status. No test contacts Primitive.

## Optional remote job

Keep this demo on a private local machine. Remote submissions can spend project credit. Review the cost and job settings before enabling them.

1. Use an existing development project with the reviewed [inventory job](https://github.com/primitivesystemsdev/examples/blob/fa68a26c596e38ab9a9980e2cb2f872dc4eb26fa/jobs/inventory.ts) deployed as `inventory`. This mode runs TypeScript on Primitive. The app remains Python.
2. Copy `.streamlit/secrets_template.toml` to `.streamlit/secrets.toml`. Fill in a development key scoped to `read` and `run`, the project ID and the active inventory version ID. Keep this file private.
3. Start with `FORECAST_MODE=hosted streamlit run streamlit_app.py --server.address 127.0.0.1`. Choose **Submit to Primitive** once. Save the returned run ID, then choose **Check status**. The app checks the active version before submission and verifies the returned receipt. If the deployment changes between those calls, a run may already have started.
4. If a reply is missing, check the project's runs first. **Retry the same request** reuses the original key within this session. Never start a fresh forecast to recover a missing reply.

**Scope.** A tab reload, disconnection or process restart can lose Session State. For shared or durable use, persist requests and receipts with their authenticated owners outside Streamlit, check ownership before every read, and enforce spending limits. Local simulation runs synchronously. Only the optional remote job runs independently.
