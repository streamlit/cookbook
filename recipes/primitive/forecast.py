"""Local simulation and a client for a deployed inventory job."""

import json
import re
from http.client import HTTPSConnection

TRIALS = 100_000


def simulate(stock):
    """Simulate 30 days of demand from 0 to 20 units per day."""
    state = 41
    stockouts = shortfall = 0
    for _ in range(TRIALS):
        demand = 0
        for _ in range(30):
            state = state * 48271 % 2147483647
            demand += state * 21 // 2147483647
        if demand > stock:
            stockouts += 1
            shortfall += demand - stock
    return {"trials": TRIALS, "stockouts": stockouts, "totalShortfall": shortfall}


def request(token, path, *, payload=None, key=None):
    headers = {"Authorization": f"Bearer {token}"}
    body = None
    if payload is not None:
        headers.update({"Content-Type": "application/json", "Idempotency-Key": key})
        body = json.dumps(payload)
    connection = HTTPSConnection("primitivesystems.dev", timeout=8)
    try:
        connection.request("POST" if body else "GET", "/v1" + path, body, headers)
        response = connection.getresponse()
        if not 200 <= response.status < 300:
            raise ValueError
        data = response.read(1_048_577)
        if len(data) > 1_048_576:
            raise ValueError
        return json.loads(data)
    finally:
        connection.close()


def observe(config, forecast):
    """Submit explicitly or read the existing run, never both."""
    token = config["api_key"]
    me = request(token, "/me")
    if (me["environment"], me["projectId"]) != ("development", config["project_id"]):
        raise ValueError

    if set(me["scopes"]) != {"read", "run"}:
        raise ValueError

    handle = forecast.get("handle")
    if handle:
        run = request(token, "/runs/" + handle)
    else:
        versions = [
            job["activeVersionId"]
            for job in request(token, "/jobs")["items"]
            if job["name"] == "inventory"
        ]
        if versions != [config["version_id"]]:
            raise ValueError
        run = request(
            token,
            "/jobs/inventory/runs",
            payload={"input": {"stock": forecast["stock"], "seed": 41, "trials": TRIALS}},
            key="inventory/" + forecast["key"],
        )

    if (run["job"], run["versionId"]) != ("inventory", config["version_id"]):
        raise ValueError
    if not re.fullmatch(r"run_[0-9a-f]{32}", run["id"]) or (handle and run["id"] != handle):
        raise ValueError
    if not handle:
        forecast["handle"] = run["id"]
        return
    # Only a known read state should be rendered or offered for polling.
    if run["status"] not in {
        "queued", "starting", "running", "retry_wait", "cancel_requested",
        "failed", "cancelled", "timed_out", "succeeded",
    }:
        raise ValueError
    if run["status"] == "succeeded":
        output = run["output"]
        count, units = output["stockouts"], output["totalShortfall"]
        if (
            output["trials"] != TRIALS
            or type(count) is not int
            or type(units) is not int
            or not 0 <= count <= TRIALS
            or not count <= units <= count * (600 - forecast["stock"])
        ):
            raise ValueError
        forecast["output"] = output
    forecast["status"] = run["status"]
