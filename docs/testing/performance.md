# Performance evaluation

The REST baseline and independent MQTT feasibility benchmark are stored under `benchmarks/`. The REST measurement traversed the local dashboard proxy; cloud requests additionally traversed Lambda Function URL and, depending on endpoint, DynamoDB.

| Measurement | Local mean (ms) | Cloud mean (ms) | Cloud P95 (ms) |
|---|---:|---:|---:|
| REST /health | 4.32 | 1140.45 | 1286.15 |
| REST /missions | 101.37 | 2062.18 | 2397.10 |
| REST /robots | 92.44 | 1898.87 | 2117.51 |

REST baseline: 20 samples per endpoint and three 20-second simulated missions per mode; all three completed in each mode. Mean observed dispatch latency was 1.95 s local and 9.56 s cloud; mean total observed duration was 23.80 s local and 35.70 s cloud. Observations include polling delays and API response time; three missions are insufficient for robust tail estimates.

## Experimental MQTT transport

EMQX Cloud (Asia-Pacific), TLS, QoS 1, two persistent clients on the same laptop, 100 sequential messages. Mean 35.96 ms; median 27.61 ms; P95 50.16 ms; P99 184.77 ms; maximum 507.08 ms; 100/100 delivered. Initial connection: gateway 129.11 ms, robot 119.36 ms. Both local Mosquitto and EMQX cloud smoke tests passed.

This measures message delivery only, not database persistence or complete mission execution. Broker region, workload and connection behavior differ from REST; no causal protocol speedup or integrated MQTT performance improvement is claimed. MQTT is not part of the as-built mission execution path. AWS IoT Core was explored but policy creation was denied in Learner Lab; external EMQX was used for transport feasibility only.
