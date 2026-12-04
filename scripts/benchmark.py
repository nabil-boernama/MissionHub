#!/usr/bin/env python3

import argparse
import json
import math
import statistics
import time

from pathlib import Path
from urllib.request import Request, urlopen


BASE_URL = "http://127.0.0.1:8002"


def request(method, path, payload=None):
    body = (
        json.dumps(payload).encode()
        if payload is not None
        else None
    )

    req = Request(
        f"{BASE_URL}{path}",
        data=body,
        headers={"Content-Type": "application/json"},
        method=method,
    )

    started = time.perf_counter()

    with urlopen(req, timeout=15) as response:
        raw = response.read()
        data = json.loads(raw) if raw else None

    latency = (time.perf_counter() - started) * 1000

    return data, latency


def summarize(values):
    if not values:
        return None

    ordered = sorted(values)

    return {
        "samples": len(values),
        "min": round(min(values), 2),
        "mean": round(statistics.mean(values), 2),
        "median": round(statistics.median(values), 2),
        "p95": round(
            ordered[math.ceil(len(values) * 0.95) - 1],
            2,
        ),
        "max": round(max(values), 2),
    }


def benchmark_api(samples):
    results = {}

    for endpoint in ["/health", "/missions", "/robots"]:
        latencies = []

        # Warm-up request.
        request("GET", endpoint)

        for _ in range(samples):
            _, latency = request("GET", endpoint)
            latencies.append(latency)
            time.sleep(0.1)

        results[endpoint] = summarize(latencies)

        print(
            f"{endpoint:12s} "
            f"mean={results[endpoint]['mean']:.2f} ms "
            f"p95={results[endpoint]['p95']:.2f} ms"
        )

    return results


def benchmark_mission(robot_id, duration, index):
    mission, _ = request(
        "POST",
        "/missions",
        {
            "name": f"Benchmark Mission {index}",
            "description": "MissionHub performance benchmark",
            "mission_type": "inspection",
            "priority": 3,
            "parameters": {
                "duration_seconds": duration,
            },
        },
    )

    mission_id = mission["mission_id"]

    assigned_at = time.perf_counter()

    request(
        "POST",
        f"/missions/{mission_id}/assign",
        {"robot_id": robot_id},
    )

    running_at = None
    completed_at = None

    previous_progress = None
    previous_update = None

    progress_intervals = []
    progress_observations = []

    deadline = time.monotonic() + duration + 120

    while time.monotonic() < deadline:
        mission, _ = request(
            "GET",
            f"/missions/{mission_id}",
        )

        now = time.perf_counter()

        status = mission["status"]
        progress = mission["progress"]

        if status == "running" and running_at is None:
            running_at = now

        if progress != previous_progress:
            print(
                f"  Mission {index}: "
                f"{status:10s} {progress:3d}%"
            )

            progress_observations.append({
                "elapsed_seconds": round(
                    now - assigned_at, 3
                ),
                "progress": progress,
                "status": status,
            })

            if (
                previous_update is not None
                and status == "running"
                and previous_progress != 0
            ):
                progress_intervals.append(
                    now - previous_update
                )

            previous_progress = progress
            previous_update = now

        if status in ("completed", "failed", "cancelled"):
            completed_at = now
            break

        time.sleep(0.25)

    if completed_at is None:
        raise RuntimeError(
            f"Mission timed out: {mission_id}"
        )

    if mission["status"] != "completed":
        raise RuntimeError(
            f"Mission ended with status {mission['status']}"
        )

    if running_at is None:
        raise RuntimeError("Running state was not observed")

    execution_seconds = completed_at - running_at

    return {
        "mission_id": mission_id,
        "status": mission["status"],
        "configured_duration_seconds": duration,
        "dispatch_latency_seconds": round(
            running_at - assigned_at, 3
        ),
        "execution_seconds": round(
            execution_seconds, 3
        ),
        "execution_overhead_seconds": round(
            execution_seconds - duration, 3
        ),
        "total_seconds": round(
            completed_at - assigned_at, 3
        ),
        "progress_update_interval_seconds": summarize(
            progress_intervals
        ),
        "progress_observations": progress_observations,
    }


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--samples", type=int, default=20
    )

    parser.add_argument(
        "--missions", type=int, default=3
    )

    parser.add_argument(
        "--duration", type=int, default=20
    )

    parser.add_argument(
        "--robot", default="robot-001"
    )

    parser.add_argument(
        "--label", default="baseline"
    )

    args = parser.parse_args()

    if args.samples < 1 or args.missions < 1:
        parser.error("Sample and mission counts must be positive")

    if not 5 <= args.duration <= 120:
        parser.error("Duration must be between 5 and 120 seconds")

    connection, _ = request("GET", "/connection")
    robots, _ = request("GET", "/robots")

    robot = next(
        (r for r in robots if r["robot_id"] == args.robot),
        None,
    )

    if robot is None or robot["status"] != "online":
        raise RuntimeError("Benchmark robot is not online")

    missions, _ = request("GET", "/missions")

    if any(
        m["assigned_robot_id"] == args.robot
        and m["status"] in ("assigned", "running")
        for m in missions
    ):
        raise RuntimeError(
            "Robot already has an active or assigned mission"
        )

    mode = connection["mode"]

    print(f"\nMissionHub Benchmark — {args.label}")
    print(f"Mode: {mode}")
    print(f"Robot: {args.robot}\n")

    print("=== API Latency (milliseconds) ===")

    api_results = benchmark_api(args.samples)

    print("\n=== Mission Lifecycle ===")

    mission_results = []

    for index in range(1, args.missions + 1):
        result = benchmark_mission(
            args.robot,
            args.duration,
            index,
        )

        mission_results.append(result)

        print(
            f"  Dispatch: "
            f"{result['dispatch_latency_seconds']} s"
        )

        print(
            f"  Execution overhead: "
            f"{result['execution_overhead_seconds']} s\n"
        )

    report = {
        "label": args.label,
        "mode": mode,
        "api_latency_ms": api_results,
        "mission_results": mission_results,
        "summary": {
            "dispatch_latency_seconds": summarize([
                m["dispatch_latency_seconds"]
                for m in mission_results
            ]),
            "execution_overhead_seconds": summarize([
                m["execution_overhead_seconds"]
                for m in mission_results
            ]),
            "total_seconds": summarize([
                m["total_seconds"]
                for m in mission_results
            ]),
        },
    }

    output_dir = Path("benchmarks")
    output_dir.mkdir(exist_ok=True)

    output = output_dir / f"{args.label}-{mode}.json"

    output.write_text(
        json.dumps(report, indent=2) + "\n"
    )

    print("=== Summary ===")
    print(json.dumps(report["summary"], indent=2))
    print(f"\nReport saved: {output}")


if __name__ == "__main__":
    main()
