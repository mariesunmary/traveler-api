"""Справжні паралельні тести для проблем 1-3 (hurl виконує запити послідовно).

Запуск:  python tests/concurrency/concurrency_test.py [http://127.0.0.1:4567]
Потрібен лише стандартний Python 3.9+.
"""
import json
import statistics
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HOST = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:4567"
THREADS = 50
failures = 0
latencies = []


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(HOST + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            status, raw = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read()
    latencies.append((time.perf_counter() - t0) * 1000)
    return status, (json.loads(raw) if raw else None)


def check(name, condition, detail=""):
    global failures
    print(f"  [{'PASS' if condition else 'FAIL'}] {name} {detail}")
    if not condition:
        failures += 1


def parallel(fn, n):
    with ThreadPoolExecutor(max_workers=n) as ex:
        return list(ex.map(fn, range(n)))


def new_plan(title):
    status, plan = call("POST", "/api/travel-plans", {"title": title, "budget": 2000})
    assert status == 201, plan
    return plan


def problem1():
    print("Problem 1: concurrent plan updates (optimistic locking)")
    plan = new_plan("Europe")
    results = parallel(lambda i: call("PUT", f"/api/travel-plans/{plan['id']}",
                                      {"title": f"Europe #{i}", "budget": 2000 + i,
                                       "version": plan["version"]}), THREADS)
    codes = [s for s, _ in results]
    check("exactly one update wins", codes.count(200) == 1, f"(200 x{codes.count(200)})")
    check("all others get 409 Conflict", codes.count(409) == THREADS - 1, f"(409 x{codes.count(409)})")
    _, final = call("GET", f"/api/travel-plans/{plan['id']}")
    winner = next(b for s, b in results if s == 200)
    check("stored state = winner's state, version 2",
          final["version"] == 2 and final["title"] == winner["title"])
    call("DELETE", f"/api/travel-plans/{plan['id']}")


def problem2():
    print("Problem 2: concurrent location addition (auto visit_order)")
    plan = new_plan("Ordering")
    results = parallel(lambda i: call("POST", f"/api/travel-plans/{plan['id']}/locations",
                                      {"name": f"City {i}"}), THREADS)
    codes = [s for s, _ in results]
    check(f"all {THREADS} inserts succeed", codes.count(201) == THREADS, f"({codes.count(201)})")
    orders = sorted(b["visit_order"] for s, b in results if s == 201)
    check("visit_order values are unique and 1..N", orders == list(range(1, THREADS + 1)))
    call("DELETE", f"/api/travel-plans/{plan['id']}")


def problem3():
    print("Problem 3: concurrent updates of one location")
    plan = new_plan("Location updates")
    _, loc = call("POST", f"/api/travel-plans/{plan['id']}/locations",
                  {"name": "Louvre", "budget": 50, "notes": "Book tickets"})

    def user(i):
        _, current = call("GET", f"/api/travel-plans/{plan['id']}")
        version = current["locations"][0].get("version")
        body = {"budget": 75} if i == 0 else {"notes": "Tickets booked!"}
        if version is not None:
            body["version"] = version
        status, res = call("PUT", f"/api/locations/{loc['id']}", body)
        if status == 409:  # конфлікт версій: перечитуємо і повторюємо
            body["version"] = res["current_version"]
            status, res = call("PUT", f"/api/locations/{loc['id']}", body)
        return status

    codes = parallel(user, 2)
    _, final = call("GET", f"/api/travel-plans/{plan['id']}")
    l = final["locations"][0]
    check("both requests succeed (with retry on 409)", codes == [200, 200], str(codes))
    check("budget update from A kept", l["budget"] == 75.0, f"(budget={l['budget']})")
    check("notes update from B kept", l["notes"] == "Tickets booked!", f"(notes={l['notes']!r})")
    call("DELETE", f"/api/travel-plans/{plan['id']}")


if __name__ == "__main__":
    problem1()
    problem2()
    problem3()
    p95 = statistics.quantiles(latencies, n=20)[18]
    print(f"Requests: {len(latencies)}, p95 latency: {p95:.1f} ms")
    check("p95 < 200 ms", p95 < 200)
    print("RESULT:", "OK" if failures == 0 else f"{failures} FAILED")
    sys.exit(1 if failures else 0)
