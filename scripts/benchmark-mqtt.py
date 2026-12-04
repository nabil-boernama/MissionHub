#!/usr/bin/env python3
"""Measure MQTT delivery between two clients on the same host."""
import argparse
import getpass
import json
import math
import os
import queue
import statistics
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import paho.mqtt.client as mqtt


def summarize(values):
    if not values:
        return None
    ordered = sorted(values)
    return {"samples": len(values), "min": round(min(values), 2),
            "mean": round(statistics.mean(values), 2),
            "median": round(statistics.median(values), 2),
            "p95": round(ordered[math.ceil(.95 * len(values)) - 1], 2),
            "p99": round(ordered[math.ceil(.99 * len(values)) - 1], 2),
            "max": round(max(values), 2)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default=os.getenv('MQTT_HOST', 'ke68911d.ala.asia-southeast1.emqxsl.com'))
    parser.add_argument('--port', type=int, default=8883)
    parser.add_argument('--ca', type=Path, default=Path.home() / '.config/missionhub/certs/emqxsl-ca.crt')
    parser.add_argument('--samples', type=int, default=100)
    parser.add_argument('--interval', type=float, default=.1)
    parser.add_argument('--timeout', type=float, default=10)
    parser.add_argument('--qos', type=int, choices=[0, 1], default=1)
    parser.add_argument('--robot-user', default='missionhub-robot-001')
    parser.add_argument('--gateway-user', default='missionhub-gateway')
    parser.add_argument('--output', type=Path, default=Path('benchmarks/mqtt-cloud.json'))
    args = parser.parse_args()
    if args.samples < 1 or args.interval < 0 or args.timeout <= 0:
        parser.error('Invalid sample count, interval or timeout')
    if not args.ca.is_file():
        parser.error(f'CA certificate not found: {args.ca}')

    run_id = uuid.uuid4().hex[:12]
    topic = f'missionhub/benchmark/{run_id}'
    messages = queue.Queue()
    clients = []
    connection_ms = {}

    def connect(role, username):
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,
                             client_id=f'mh-{role}-{run_id}',
                             protocol=mqtt.MQTTv311)
        clients.append(client)
        client.username_pw_set(username, getpass.getpass(f'{username} password: '))
        client.tls_set(ca_certs=str(args.ca))
        connected = threading.Event()
        outcome = []

        def on_connect(_client, _userdata, _flags, reason, _properties):
            outcome.append(reason)
            connected.set()

        client.on_connect = on_connect
        started = time.perf_counter()
        client.connect(args.host, args.port, keepalive=30)
        client.loop_start()
        if not connected.wait(args.timeout):
            raise RuntimeError(f'{role}: MQTT CONNACK timeout')
        if outcome[0].is_failure:
            raise RuntimeError(f'{role}: MQTT connection rejected: {outcome[0]}')
        connection_ms[role] = round((time.perf_counter() - started) * 1000, 2)
        print(f'{role}: connected in {connection_ms[role]:.2f} ms')
        return client

    try:
        subscriber = connect('gateway', args.gateway_user)
        subscribed = threading.Event()
        sub_outcome = []

        def on_subscribe(_client, _userdata, _mid, reasons, _properties):
            sub_outcome.extend(reasons)
            subscribed.set()

        def on_message(_client, _userdata, message):
            received = time.perf_counter_ns()
            try:
                payload = json.loads(message.payload)
                if payload['run_id'] == run_id:
                    messages.put((payload['seq'], received))
            except (ValueError, KeyError, TypeError):
                pass

        subscriber.on_subscribe = on_subscribe
        subscriber.on_message = on_message
        rc, _ = subscriber.subscribe(topic, qos=args.qos)
        if rc != mqtt.MQTT_ERR_SUCCESS or not subscribed.wait(args.timeout):
            raise RuntimeError('Subscription failed or SUBACK timed out')
        if not sub_outcome or any(reason.is_failure for reason in sub_outcome):
            raise RuntimeError(f'Subscription rejected: {sub_outcome}')
        publisher = connect('robot', args.robot_user)
        print(f'Topic: {topic}; QoS: {args.qos}')
        samples = []
        missed = []
        for seq in range(args.samples):
            payload = json.dumps({'run_id': run_id, 'seq': seq,
                                  'robot_id': 'robot-001', 'progress': seq % 101})
            started = time.perf_counter_ns()
            info = publisher.publish(topic, payload, qos=args.qos, retain=False)
            if info.rc != mqtt.MQTT_ERR_SUCCESS:
                missed.append(seq)
                print(f'{seq + 1}: publish error {info.rc}')
                continue
            deadline = time.monotonic() + args.timeout
            while True:
                try:
                    received_seq, received_at = messages.get(timeout=max(0, deadline - time.monotonic()))
                except queue.Empty:
                    missed.append(seq)
                    print(f'{seq + 1}: delivery timeout')
                    break
                if received_seq == seq:
                    latency = (received_at - started) / 1_000_000
                    samples.append({'seq': seq, 'latency_ms': round(latency, 3)})
                    print(f'{seq + 1}/{args.samples}: {latency:.2f} ms')
                    break
                if time.monotonic() >= deadline:
                    missed.append(seq)
                    break
            time.sleep(args.interval)
        report = {'timestamp_utc': datetime.now(timezone.utc).isoformat(),
                  'mode': 'cloud', 'transport': 'MQTT over TLS', 'qos': args.qos,
                  'host': args.host, 'topic': topic, 'requested_samples': args.samples,
                  'interval_seconds': args.interval, 'timeout_seconds': args.timeout,
                  'connection_latency_ms': connection_ms,
                  'delivery_latency_ms': summarize([s['latency_ms'] for s in samples]),
                  'delivery_success_percent': round(100 * len(samples) / args.samples, 2),
                  'timed_out_or_failed_sequences': missed, 'observations': samples}
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + '\n')
        print(json.dumps({k: v for k, v in report.items() if k != 'observations'}, indent=2))
        print(f'Report saved: {args.output}')
        return 0 if not missed else 1
    finally:
        for client in reversed(clients):
            client.disconnect()
            client.loop_stop()


if __name__ == '__main__':
    raise SystemExit(main())
