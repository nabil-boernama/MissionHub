<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="frontend/public/brand/logo-dark.svg">
    <img src="frontend/public/brand/logo-light.svg" alt="MissionHub" width="280">
  </picture>
</p>

<h3 align="center">Cloud-Based Autonomous Robot Mission Orchestration Platform</h3>
<p align="center">ROS 2 · FastAPI · React · AWS Serverless</p>
<p align="center">AWS Cloud Computing — Individual Project</p>

## Overview

MissionHub is a cloud-based platform for creating, assigning, executing, and monitoring missions across robotic systems. It separates high-level mission coordination from robot-specific execution and low-level control, allowing operators to manage missions through a centralized dashboard while robot agents communicate with a shared backend.

Potential use cases include warehouse inspection, environmental monitoring, surveying, delivery, and autonomous exploration.

The current MVP implements an end-to-end workflow using a simulated ROS 2 robot. It runs against either a local backend or an AWS serverless backend using the same operator interface and mission execution logic. Physical robot integration and hard real-time flight or motion control are outside the current scope.

## Features

- **Mission management:** Create, inspect, edit, delete, and assign missions; configure mission parameters and priority.
- **Robot fleet monitoring:** Robot registration, capability matching, battery status, heartbeat, and online/offline detection.
- **Mission orchestration:** Controlled lifecycle transitions, execution progress, and terminal results backed by DynamoDB conditional writes.
- **ROS 2 integration:** A robot agent receives assignments and delegates execution to a ROS 2 Action Server.
- **Operator dashboard:** Operations overview, mission search and filtering, robot monitoring, execution details, and light, dark, and system themes.
- **Mission reports:** JSON execution reports stored in Amazon S3 in cloud mode and downloadable from the dashboard.
- **Dual-mode operation:** Local development with DynamoDB Local or cloud execution with AWS Lambda and Amazon DynamoDB.
- **Startup automation:** Unified startup, shutdown, readiness checks, service status, and centralized local logs.

## Project Status

The end-to-end MVP has been demonstrated in local and AWS Academy Sandbox environments. The current development phase focuses on reliability and near-real-time monitoring performance.

| Component | Status |
|---|---|
| FastAPI backend and mission CRUD | Implemented |
| Robot registration and mission orchestration | Implemented |
| ROS 2 agent and simulated mission executor | Implemented |
| React operator dashboard and adaptive themes | Implemented |
| AWS Lambda, DynamoDB, and CloudWatch | Verified |
| Amazon S3 mission reports | Verified |
| Hybrid infrastructure and deployment automation | Implemented |
| Local and cloud startup automation | Verified |
| Local baseline performance benchmark | Completed |
| Cloud baseline and communication optimization | In progress |
| Mission recovery and stronger execution safety | Planned |
| MQTT / AWS IoT Core feasibility | Planned |
| Amazon SNS notifications | Planned |

## Architecture

The following diagram describes the current logical architecture, including the operator dashboard, robot agent, and cloud services.

```mermaid
flowchart LR
    subgraph Edge[Operator and robot environment]
        UI[React Dashboard] -->|HTTP via Vite proxy| Proxy[Dashboard API Proxy]
        Agent[ROS 2 Agent] -->|Action goal| Executor[Mission Executor]
        Executor -->|Feedback and result| Agent
        Executor --> Telemetry[ROS 2 Telemetry Topic]
    end
    subgraph Cloud[AWS Serverless Backend]
        URL[Lambda Function URL] --> Lambda[AWS Lambda / Mangum / FastAPI]
        Lambda --> DB[(Amazon DynamoDB)]
        Lambda --> S3[(Amazon S3 Reports)]
        Lambda --> CW[Amazon CloudWatch]
    end
    Proxy -->|HTTPS / SigV4| URL
    Agent -->|HTTPS / SigV4| URL
```

In local mode, the proxy and robot agent communicate with FastAPI running on Uvicorn, which uses DynamoDB Local. The ROS 2 execution interface and frontend remain unchanged.

The selected Track C architecture uses Lambda Function URL instead of API Gateway because API Gateway access is restricted in AWS Academy Sandbox. This alternative was approved by the course lecturer.

### Original infrastructure design

[Architecture diagram (SVG)](docs/architecture/missionhub-architecture.svg) · [Editable diagram (Draw.io)](docs/architecture/missionhub-architecture.drawio)

These files document the original infrastructure milestone; the logical diagram above reflects the expanded application. A consolidated final architecture diagram is planned.

### Mission execution flow

1. An operator creates a mission and assigns it to an online, compatible robot.
2. The ROS 2 agent polls the backend for its assignment.
3. The agent transitions the mission to `running` and submits an `ExecuteMission` action goal.
4. The executor simulates the mission and publishes feedback and telemetry.
5. The agent reports progress and the final result to the backend.
6. The backend stores the terminal state in DynamoDB and attempts to save a JSON report to S3 when configured.
7. The dashboard retrieves updated mission and robot state through the API proxy.

### Mission lifecycle

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> assigned: Assign robot
    assigned --> running: Start execution
    running --> completed: Success
    running --> failed: Failure
```

Only pending missions can be edited or deleted. Execution updates require the assigned robot ID and the appropriate mission state. Progress cannot decrease. The schema includes a `cancelled` state, but cancellation is not yet implemented.

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React, TypeScript, Vite, CSS, Lucide React |
| Backend | Python 3.12, FastAPI, Pydantic Settings |
| Robotics middleware | ROS 2 Jazzy, rclpy, ROS 2 Actions |
| Cloud compute | AWS Lambda (x86_64), Mangum |
| HTTP endpoint | Lambda Function URL (`AWS_IAM`) |
| Database | Amazon DynamoDB, DynamoDB Local |
| Object storage | Amazon S3 |
| AWS SDK | Boto3 / Botocore |
| Observability | Amazon CloudWatch, local service logs |
| Infrastructure | AWS CloudFormation and AWS Management Console |
| Development | Ubuntu 24.04, uv, Docker Compose, npm, colcon |
| Quality checks | Pytest, Moto, Ruff, ESLint, TypeScript, ShellCheck |

## Getting Started

### Prerequisites

- Ubuntu 24.04 or a compatible Linux environment with ROS 2 Jazzy
- Python 3.12, uv, Git, and AWS CLI v2
- Node.js and npm (development environment uses Node.js 22)
- Docker Engine and Docker Compose for local mode
- ROS 2 Jazzy with colcon and required ROS message/action dependencies
- An active AWS Academy Sandbox and configured AWS CLI profile for cloud mode

### Initial setup

```bash
git clone https://github.com/nabil-boernama/MissionHub.git
cd MissionHub
cp -n .env.example .env

# Backend dependencies
uv sync --locked --project backend

# Frontend dependencies
npm --prefix frontend ci

# ROS 2 workspace
source /opt/ros/jazzy/setup.bash
cd ros2_ws
colcon build --symlink-install
cd ..
```

Run the ROS setup commands in Bash. If ROS dependencies are missing, install the workspace dependencies using rosdep before building. For cloud mode, install Boto3 into the isolated dependency directory used by the ROS agent:

```bash
uv pip install --python /usr/bin/python3 --target ros2_ws/.deps boto3
```

### Local mode

From the repository root:

```bash
./scripts/start-local.sh
```

The startup script starts DynamoDB Local, initializes both tables if needed, launches FastAPI, starts the dashboard API proxy and ROS 2 simulation, and launches the frontend.

Open <http://127.0.0.1:5173>.

| Service | Address |
|---|---|
| Operator dashboard | `http://127.0.0.1:5173` |
| FastAPI backend | `http://127.0.0.1:8000` |
| Swagger UI | `http://127.0.0.1:8000/docs` |
| DynamoDB Local | `http://127.0.0.1:8001` |
| Dashboard API proxy | `http://127.0.0.1:8002` |

### Cloud mode

Complete the initial AWS provisioning described in the [AWS Sandbox Deployment Guide](docs/deployment/aws-sandbox.md), configure the `academy-sandbox` AWS CLI profile with valid session credentials, and verify access:

```bash
aws sts get-caller-identity --profile academy-sandbox --region us-east-1
./scripts/start-cloud.sh
```

Cloud startup discovers the existing Lambda Function URL automatically. It launches the local dashboard, proxy, and ROS 2 simulation while using AWS for backend execution and storage. Docker and a local FastAPI server are not required in this mode.

The startup script does not provision or redeploy cloud infrastructure. AWS Academy resources and credentials may expire when a sandbox session ends; restore access and provision missing resources before restarting cloud mode.

### Configuration

| Environment variable | Default |
|---|---|
| `MISSIONHUB_AWS_PROFILE` | `academy-sandbox` |
| `AWS_REGION` | `us-east-1` |
| `MISSIONHUB_ROBOT_ID` | `robot-001` |
| `MISSIONHUB_ROBOT_NAME` | `Vayuastra-01` |

The startup scripts set `MISSIONHUB_MODE` and `MISSIONHUB_API_URL` automatically. The default cloud Lambda function name is `missionhub-api`.

### Run a mission

1. Open the dashboard and verify that the simulated robot appears online.
2. Create an inspection mission with a simulation duration of 20 seconds.
3. Assign the mission to the available robot.
4. Observe the mission transition from pending to assigned, running, and completed.
5. Inspect its execution result and download the JSON report when available. S3-backed report storage requires cloud report configuration.

### Service management

```bash
./scripts/status.sh
./scripts/stop.sh
```

The startup supervisor also supports shutdown through `Ctrl+C`. DynamoDB Local remains running after application shutdown to preserve the local development environment. Stop it separately with `docker compose stop` when needed.

Service logs are available under `.runtime/logs/`:

```bash
tail -f .runtime/logs/ros2.log
tail -f .runtime/logs/backend.log  # Local mode only
```

## Data Model

MissionHub uses two DynamoDB tables with string partition keys and no sort keys in the current design.

| Table | Partition key | Purpose |
|---|---|---|
| `missionhub-missions` | `mission_id` | Mission definitions, assignments, execution state, results |
| `missionhub-robots` | `robot_id` | Robot identity, capabilities, battery, heartbeat |

### Mission

| Attribute | Description |
|---|---|
| `mission_id` | UUID mission identifier |
| `name`, `description` | Operator-defined mission information |
| `mission_type` | `inspection`, `survey`, `delivery`, `patrol`, or `custom` |
| `status` | Mission lifecycle state |
| `priority` | Priority value from 1 to 5 |
| `parameters` | Mission-specific configuration map |
| `assigned_robot_id` | Robot assigned to the mission, if any |
| `progress` | Execution progress from 0 to 100 |
| `current_stage` | Latest execution stage |
| `created_at`, `updated_at` | UTC creation and update timestamps |
| `started_at`, `completed_at` | Execution timestamps, when available |
| `result` | Final execution result, when available |

Example mission creation payload:

```json
{
  "name": "Warehouse Inspection",
  "description": "Inspect warehouse area A",
  "mission_type": "inspection",
  "priority": 3,
  "parameters": {
    "target_area": "A",
    "duration_seconds": 20
  }
}
```

### Robot

Robot records contain `robot_id`, `name`, `robot_type`, `capabilities`, `battery_level`, `registered_at`, and `last_seen`. Online/offline status is derived from the latest heartbeat; the current timeout is 30 seconds.

### Mission reports

When `S3_RESULTS_BUCKET` is configured, terminal mission results are saved as JSON objects using the key:

```text
missions/<mission_id>/result.json
```

Report storage is best effort: a report upload failure does not roll back a successful mission state transition. Reports can be regenerated through the report API.

## API Reference

The backend exposes an OpenAPI specification at `/openapi.json` and Swagger UI at `/docs`.

### Infrastructure

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Application information |
| GET | `/health` | Liveness |
| GET | `/ready` | Readiness of both DynamoDB tables |

### Missions

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/missions` | Create mission |
| GET | `/missions` | List missions |
| GET | `/missions/{id}` | Get mission details |
| PATCH | `/missions/{id}` | Update pending mission |
| DELETE | `/missions/{id}` | Delete pending mission |
| POST | `/missions/{id}/assign` | Assign compatible online robot |
| POST | `/missions/{id}/start` | Start execution |
| POST | `/missions/{id}/progress` | Report progress |
| POST | `/missions/{id}/complete` | Complete mission |
| POST | `/missions/{id}/fail` | Report failure |
| GET | `/missions/{id}/report` | Retrieve report |
| POST | `/missions/{id}/report` | Regenerate report |

### Robots

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/robots` | Register robot |
| GET | `/robots` | List robots |
| GET | `/robots/{id}` | Get robot details |
| POST | `/robots/{id}/heartbeat` | Update heartbeat and battery |
| GET | `/robots/{id}/mission` | Retrieve active or assigned mission |

The local dashboard proxy additionally exposes `/connection` to indicate local or cloud mode. The frontend accesses backend routes through the Vite `/api` proxy.

## ROS 2 Integration

The workspace contains two packages:

- `missionhub_interfaces`: Defines the `ExecuteMission.action` interface.
- `missionhub_agent`: Implements the HTTP client, robot agent, simulated executor, and simulation launch file.

The action goal contains the mission ID, mission type, and JSON parameters. Feedback contains progress and the current stage. The result contains success status, a message, and JSON execution data.

The executor simulates missions over 5–120 seconds using 20 feedback steps. It also publishes simulated telemetry on `/missionhub/telemetry` (`std_msgs/msg/String`). This telemetry is available within ROS 2; the dashboard currently monitors mission and robot state through REST polling rather than a live telemetry stream.

## Repository Structure

```text
missionhub/
├── backend/
│   ├── app/
│   │   ├── core/
│   │   ├── modules/
│   │   │   ├── missions/
│   │   │   └── robots/
│   │   ├── handler.py
│   │   └── main.py
│   ├── tests/
│   ├── pyproject.toml
│   └── uv.lock
├── frontend/
│   ├── public/brand/
│   └── src/
├── ros2_ws/
│   └── src/
│       ├── missionhub_agent/
│       └── missionhub_interfaces/
├── infrastructure/
│   ├── sandbox.yaml
│   └── template.yaml
├── docs/
│   ├── architecture/
│   └── deployment/
├── scripts/
│   ├── build-lambda.sh
│   ├── deploy-sandbox.sh
│   ├── smoke-test-cloud.py
│   ├── dashboard-proxy.py
│   ├── start.sh
│   ├── start-local.sh
│   ├── start-cloud.sh
│   ├── status.sh
│   └── stop.sh
├── compose.yaml
├── .env.example
└── README.md
```

Generated build files, dependency directories, credentials, and runtime logs are not part of the source layout shown above.

## Testing and Quality Checks

From the repository root:

```bash
# Backend
(cd backend && uv run ruff check . && uv run python -m pytest -v)

# Frontend
npm --prefix frontend run lint
npm --prefix frontend run build

# Startup scripts
shellcheck scripts/start*.sh scripts/stop.sh scripts/status.sh
```

Integration validation includes local and cloud mission execution, robot heartbeat and status updates, dashboard monitoring, report storage and download, API readiness, and startup/shutdown behavior.

### Preliminary performance benchmark

Local baseline measurements were collected before the communication optimization phase using one simulated robot, three sequential 20-second inspection missions, and 20 API requests per endpoint.

| Endpoint | Mean latency | P95 latency |
|---|---:|---:|
| `/health` | 4.32 ms | 5.37 ms |
| `/missions` | 101.37 ms | 355.45 ms |
| `/robots` | 92.44 ms | 234.92 ms |

| Mission metric | Local baseline |
|---|---:|
| Successful missions | 3 / 3 |
| Mean dispatch latency | 1.95 s |
| Mean execution overhead | 1.85 s |
| Mean observed progress update interval | 2.04 s |
| Mean total lifecycle duration | 23.80 s |

API latency is measured through the local dashboard proxy. Dispatch and execution timings include observation delays from benchmark polling. These are preliminary measurements, not production performance guarantees or hard real-time latency measurements. Three mission samples are insufficient for strong tail-latency conclusions.

Cloud baseline measurement and before/after optimization comparisons are in progress on the reliability development branch. The current baseline uses a 2-second agent timer and 3-second dashboard polling. Planned improvements include persistent HTTP connections, non-blocking agent communication, and adaptive dashboard polling.

## AWS Deployment

MissionHub uses a hybrid deployment strategy compatible with AWS Academy Sandbox permissions:

- CloudFormation provisions supporting infrastructure, including the DynamoDB tables and CloudWatch log group.
- Initial Lambda provisioning uses the AWS Management Console and the existing `LabRole` execution role.
- S3 stores Lambda deployment packages and mission result reports in separate private buckets. Report storage requires initial bucket creation and Lambda configuration.

After the initial setup, deploy backend updates from the repository root:

```bash
./scripts/deploy-sandbox.sh
```

The deployment script performs quality checks, automated tests, Lambda packaging, S3 artifact upload, deployment integrity verification, and cloud smoke testing.

See the [AWS Sandbox Deployment Guide](docs/deployment/aws-sandbox.md) for initial provisioning and credential setup. The deployment guide originated during the infrastructure milestone; report bucket setup may require additional configuration.

## Security and Current Limitations

- Cloud requests use HTTPS and AWS Signature Version 4 with IAM authentication. Credentials remain on the Python client/proxy side rather than being embedded in browser JavaScript.
- The Lambda execution role uses runtime-provided AWS credentials. S3 buckets are private and configured with server-side encryption.
- Local development services are intended to bind to loopback addresses. The dashboard proxy is not a production authentication gateway.
- Never commit AWS credentials, session tokens, or private `.env` configuration.
- The MVP does not yet provide per-user authorization or distinct robot identities enforced through IAM. Robot ID validation in mission transitions is not equivalent to authentication.
- Mission recovery after agent restart, cancellation, and exactly-once execution are not guaranteed. A previously running mission requires recovery rather than automatic re-execution.
- The current monitoring implementation uses HTTP polling; ROS callbacks can be delayed by synchronous network communication. It is not a hard real-time control system.
- The executor and telemetry are simulated; physical robot integration has not been demonstrated.
- No customer-managed VPC, subnet, or NAT gateway is configured. Full one-command infrastructure provisioning is limited by Sandbox permissions.

## Troubleshooting

**A service fails during startup:** inspect the corresponding file in `.runtime/logs/`, check `./scripts/status.sh`, and ensure no manually started services occupy ports 8000, 8002, or 5173.

**Cloud credentials or resources are unavailable:** refresh the AWS Academy session credentials and check the Lambda Function URL configuration using the configured profile and region. Re-provision missing resources if the sandbox was reset.

**DynamoDB Local cannot open its database file:** inspect volume ownership. If the container uses UID/GID 1000 and the mounted data directory is incorrectly owned, the following development-specific repair may help (verify ownership first):

```bash
docker exec missionhub-dynamodb id
docker exec -u 0 missionhub-dynamodb chown -R 1000:1000 /home/dynamodblocal/data
docker compose restart dynamodb-local
```

## Roadmap

- [x] Serverless backend foundation and DynamoDB integration
- [x] Hybrid AWS infrastructure provisioning and deployment automation
- [x] Mission CRUD, robot management, and lifecycle orchestration
- [x] ROS 2 action-based simulation and telemetry
- [x] Operator dashboard and light/dark/system themes
- [x] S3 mission result reports
- [x] Local and cloud startup automation
- [x] Preliminary local performance benchmark
- [ ] Cloud baseline and reliability improvements
- [ ] Persistent HTTP connections and asynchronous agent communication
- [ ] Adaptive polling and network failure handling
- [ ] Mission recovery and duplicate execution protection
- [ ] AWS IoT Core / MQTT feasibility evaluation
- [ ] SNS notifications
- [ ] Security review and expanded performance benchmarking
- [ ] Final architecture documentation and demonstration
