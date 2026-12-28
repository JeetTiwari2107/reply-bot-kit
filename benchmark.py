"""Drive a paced, mixed HTTP workload against a disposable local instance."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
import json
import math
from os import cpu_count
from pathlib import Path
import platform
from tempfile import TemporaryDirectory
from threading import Thread
from time import perf_counter, process_time, sleep

from faq import Catalog
from server import ROOT, Server
from support_store import Store


def request(server, path, payload=None, cookie=""):
    conn = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
    try:
        headers = {"Origin": server.origin, "Cookie": cookie}
        if payload is not None:
            headers["Content-Type"] = "application/json"
        conn.request("POST" if payload is not None else "GET", path,
                     None if payload is None else json.dumps(payload), headers)
        result = conn.getresponse()
        body = result.read()
        return result.status, result.getheader("Set-Cookie"), body
    finally:
        conn.close()


def percentile(values, percentile_value):
    return sorted(values)[math.ceil(len(values) * percentile_value / 100) - 1]


def run(server, seconds, rate, workers, staff, customers, handoffs):
    def call(index, scheduled):
        slot = index % 20
        customer = customers[index % len(customers)]
        if slot == 0:
            name, path, body, cookie, expected = "page", "/", None, customer, 200
        elif slot < 3:
            name, path, body, cookie, expected = "inbox", "/api/staff/inbox", None, staff, 200
        elif slot == 3:
            name, path, body, cookie, expected = "offer", "/api/chat", {"message": "My order never arrived"}, customer, 200
        elif slot < 5:
            cookie, chat = handoffs[index // 20]
            name, path, expected = "handoff", "/api/chat", 201
            body = {"message": "My order never arrived", "chat": chat, "handoff": True}
        elif slot < 10:
            name, path, body, cookie, expected = "retrieved_faq", "/api/chat", {"message": "Do those bags need a fridge once opened?"}, customer, 200
        else:
            name, path, body, cookie, expected = "faq", "/api/chat", {"message": "What snacks do you sell?"}, customer, 200
        try:
            code, _, response = request(server, path, body, cookie)
            valid = code == expected
            if valid and name == "faq":
                valid = "Apple Cinnamon Oat Bites" in json.loads(response).get("answer", "")
            if valid and name == "retrieved_faq":
                data = json.loads(response)
                valid = data.get("source") == "retrieved" and "cool, dry cupboard" in data.get("answer", "")
            if valid and name == "offer":
                data = json.loads(response)
                valid = data.get("handoff_available") is True and "ticket" not in data
            if valid and name == "handoff":
                data = json.loads(response)
                valid = bool(data.get("ticket")) and "sorry" in data.get("answer", "")
            if valid and name == "inbox":
                valid = "tickets" in json.loads(response)
        except (OSError, ValueError) as error:
            code, valid = type(error).__name__, False
        return name, valid, code, (perf_counter() - scheduled) * 1000

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = []
        cpu_start = process_time()
        started = perf_counter()
        for index in range(rate * seconds):
            scheduled = started + index / rate
            pause = scheduled - perf_counter()
            if pause > 0:
                sleep(pause)
            futures.append(pool.submit(call, index, scheduled))
        rows = [future.result() for future in futures]
        remaining = started + seconds - perf_counter()
        if remaining > 0:
            sleep(remaining)
        elapsed = perf_counter() - started
        cpu_seconds = process_time() - cpu_start
    timings = [row[3] for row in rows]
    failures = [f"{name}:{code}" for name, ok, code, _ in rows if not ok]
    result = {
        "python": platform.python_version(), "os": platform.system(),
        "logical_cpus_reported": cpu_count(),
        "target_seconds": seconds, "target_requests_per_second": rate, "client_workers": workers,
        "elapsed_seconds": round(elapsed, 3), "requests": len(rows),
        "successful": len(rows) - len(failures), "failed": len(failures),
        "failure_examples": failures[:5],
        "successful_per_minute": round(60 * (len(rows) - len(failures)) / elapsed, 1),
        "client_and_server_cpu_seconds": round(cpu_seconds, 3),
        "latency_ms": {f"p{p}": round(percentile(timings, p), 2) for p in (50, 95, 99)},
        "workload": {name: sum(row[0] == name for row in rows)
                     for name in ("faq", "retrieved_faq", "offer", "handoff", "inbox", "page")},
        "llm_calls": 0,
    }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--rps", type=int, default=20)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if min(args.seconds, args.rps, args.workers) < 1:
        parser.error("All inputs must be positive")
    (ROOT / "runtime").mkdir(exist_ok=True)
    with TemporaryDirectory(dir=ROOT / "runtime") as directory:
        store = Store(Path(directory) / "benchmark.sqlite3")
        password = "synthetic-" + "benchmark-" + "fixture"
        store.add_staff("benchmark-staff", password)
        with Server(0, store, Catalog(ROOT / "catalog.example.json")) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                customers = []
                for _ in range(max(48, math.ceil(args.rps * 60 / 24))):
                    status, customer_cookie, _ = request(server, "/")
                    assert status == 200 and customer_cookie
                    customers.append(customer_cookie.split(";", 1)[0])
                status, staff_cookie, _ = request(server, "/api/staff/login",
                                                   {"name": "benchmark-staff", "password": password})
                assert status == 200 and staff_cookie
                handoffs = []
                for index in range(args.seconds * args.rps):
                    if index % 20 != 4:
                        continue
                    status, cookie, _ = request(server, "/")
                    assert status == 200 and cookie
                    cookie = cookie.split(";", 1)[0]
                    status, _, raw = request(server, "/api/chat", {"message": "My order never arrived"}, cookie)
                    assert status == 200
                    handoffs.append((cookie, json.loads(raw)["chat"]))
                result = run(server, args.seconds, args.rps, args.workers,
                             staff_cookie.split(";", 1)[0], customers, handoffs)
            finally:
                server.shutdown()
                thread.join()
    print(json.dumps(result, indent=2))
    target_missed = args.seconds >= 60 and args.rps >= 17 and result["successful_per_minute"] < 1000
    return bool(result["failed"] or target_missed)


if __name__ == "__main__":
    raise SystemExit(main())
