# KubeShop

KubeShop is a small online shop running on a local Kubernetes cluster, with an AIOps system that watches it. When something breaks, the system detects the incident, groups the related alerts, and asks an AI agent for the probable cause and a suggested fix. An engineer then accepts or corrects the diagnosis.

This is a final-year engineering project (PFE).

> **Project status: phase 1 of 8 is finished.** The shop works in Docker containers. Kubernetes, monitoring and the AI parts do not exist yet: they are marked *Planned*, and will be replaced with tested instructions as each phase is finished.

| Phase | Content | Status |
|---|---|---|
| 1 | Shop: four Python services | Done: [explanation](docs/phase-1.md) |
| 2 | Deployment on Kubernetes | Not started |
| 3 | Monitoring and threshold alerts | Not started |
| 4 | Failure injection | Not started |
| 5 | Anomaly detection | Not started |
| 6 | Alert grouping | Not started |
| 7 | AI agent | Not started |
| 8 | Validation page and evaluation | Not started |

## 1. The problem and goals

In an application made of several services, one failure often triggers many alerts. If the payment service slows down, the orders service that depends on it slows down too, and so does the frontend. The engineer receives several alerts for one problem and must search metrics, logs and Kubernetes events to find where it started. Fixed alert thresholds add to the noise, because they can fire when nothing is really wrong.

KubeShop has two goals:

1. **Fewer false alerts**, by comparing a machine learning detector with classic threshold alerts.
2. **Faster diagnosis**, by grouping related alerts and having an AI agent collect the evidence and propose a cause.

The engineer always makes the final decision. The agent suggests a fix but never applies it.

## 2. Architecture

The shop and the load generator exist today. The rest of the diagram is planned.

```mermaid
flowchart TB
    load[Load generator] --> frontend
    chaos[chaos.sh] -.->|injects failures| shop

    subgraph cluster[kind cluster]
        subgraph shop[Shop]
            frontend --> catalog
            frontend --> orders
            orders --> payment
        end
        prometheus[Prometheus] --> grafana[Grafana]
        shop -->|metrics| prometheus
    end

    prometheus --> threshold[Threshold alerts]
    prometheus --> forest[Isolation Forest]
    threshold --> grouping[Alert grouping]
    forest --> grouping
    grouping -->|one incident| agent[AI agent]
    tools[Read-only MCP tools] --> agent
    cluster -->|metrics, logs, events, deployments| tools
    history[(Incident history)] -->|similar past incidents| agent
    agent -->|cause, evidence, confidence, fix| page[Validation page]
    page --> engineer([Engineer])
    engineer -->|accepts or corrects| history
```

| Service | Role | Calls |
|---|---|---|
| `frontend` | Entry point for customers | `catalog`, `orders` |
| `catalog` | Lists the products | none |
| `orders` | Creates orders | `payment` |
| `payment` | Simulates payments; no real money or card data | none |

These calls form the **service dependency graph**, which is later used to group alerts.

## 3. Technologies and why each was chosen

| Technology | Used for | Why |
|---|---|---|
| Python 3.12, FastAPI | The four services | Short, readable code, and the same language as the machine learning part |
| Docker | Packaging the services | Standard way to build images for Kubernetes |
| Docker Compose | Running the shop before Kubernetes is added | Starts the four containers with one command |
| pytest | Automatic tests | Simple and widely used in Python |
| kind | Local Kubernetes cluster | Runs Kubernetes inside Docker, is free, and is easy to delete and recreate |
| Prometheus | Collecting metrics | Widely used with Kubernetes, with a query language suited to alerts |
| Grafana | Dashboard | Works directly with Prometheus |
| scikit-learn (Isolation Forest) | Anomaly detection | Learns from normal data only and needs no GPU |
| LangGraph | AI agent | Expresses the agent as clear steps that can be explained and limited |
| MCP (Model Context Protocol) | Agent tools | Gives the agent a fixed list of tools, all read-only |
| RAG | Searching past incidents | Lets the agent use validated incidents without retraining a model |
| LLM | Reasoning in the agent | **Not chosen yet**: a hosted API or a local Ollama model |

Kubernetes files are plain YAML, without Helm, so that every line can be read and explained.

## 4. Folder structure

```text
KubeShop/
├── README.md
├── docker-compose.yml    # Runs the shop without Kubernetes
├── requirements-dev.txt  # Python libraries for tests and load
├── pytest.ini            # Test settings
├── services/             # frontend, catalog, orders, payment
│   └── common.py         # Code shared by the four services
├── load/                 # Load generator
├── tests/                # Automatic tests
└── docs/                 # One explanation file per phase
```

*Planned folders:* `k8s/` (Kubernetes files), `scripts/` (setup, cleanup, failures), `detection/`, `grouping/`, `agent/`, `validation/`, `data/` and `results/`.

## 5. Requirements and installation

### Requirements

| Need | Details |
|---|---|
| RAM | Developed on a 16 GB computer. The minimum has not been measured. |
| Disk | Several GB for Docker images and Python libraries. The exact size has not been measured. |
| Software | Docker, Python 3.12, git. From phase 2: kind and kubectl |
| LLM access | An API key or a local model, needed only for the AI agent |

### Windows with WSL 2

Docker Desktop runs its Linux containers through WSL 2, a Linux system built into Windows.

1. Open PowerShell **as administrator**, install WSL 2, then restart the computer:

   ```powershell
   wsl --install
   ```

2. Open PowerShell again and install the tools. Skip any that you already have:

   ```powershell
   winget install -e --id Docker.DockerDesktop
   winget install -e --id Kubernetes.kind
   winget install -e --id Kubernetes.kubectl
   winget install -e --id Python.Python.3.12
   winget install -e --id Git.Git
   ```

3. Start Docker Desktop. In **Settings > General**, check that the WSL 2 based engine is enabled.

4. Open a **new** terminal and check the installation:

   ```powershell
   docker info
   kind version
   kubectl version --client
   py -3.12 --version
   git --version
   ```

   Each command should print its information without an error.

5. Choose a disk with enough free space (here `D:`), then download the project and install its Python libraries:

   ```powershell
   cd D:\
   git clone https://github.com/KhawlaHawari/KubeShop.git
   cd KubeShop
   py -3.12 -m venv .venv
   .\.venv\Scripts\python -m pip install -r requirements-dev.txt
   ```

6. Check that the tests pass:

   ```powershell
   .\.venv\Scripts\python -m pytest
   ```

Docker Desktop stores its images on `C:` by default, wherever the project is. To change this, use **Settings > Resources > Advanced > Disk image location**.

The tools were already installed on the development computer (except kind), so steps 1 to 3 have not been tested on a clean one. Only the package names were checked.

### Linux and macOS

Install the same tools from their official pages: [Docker](https://docs.docker.com/get-docker/), [kind](https://kind.sigs.k8s.io/docs/user/quick-start/), [kubectl](https://kubernetes.io/docs/tasks/tools/), [Python](https://www.python.org/downloads/) and [git](https://git-scm.com/downloads). The project has not been tested on these systems.

### API keys

*Planned.* Keys will go in a file named `.env`, which git will ignore. Never commit a real key.

## 6. Start, use and stop the project

Start Docker Desktop, open PowerShell in the project folder, then:

| Action | Command |
|---|---|
| Start the shop | `docker compose up -d --build` |
| Send traffic for one minute | `.\.venv\Scripts\python load\generate.py --rps 5 --duration 60` |
| Read the logs | `docker compose logs` |
| Stop and remove the shop | `docker compose down` |

| Page | URL |
|---|---|
| Shop | <http://127.0.0.1:8080> |
| Shop API documentation | <http://127.0.0.1:8080/docs> |

*Planned:* `scripts/setup.sh` and `scripts/cleanup.sh` will create and delete the Kubernetes cluster. The URLs of Grafana, Prometheus and the validation page will be added once they exist.

## 7. Demo scenario

*Planned.* The demo will follow one incident from start to finish:

1. **Normal state:** start the load generator and open the Grafana dashboard.
2. **Trigger a failure:** use `scripts/chaos.sh` to make payments slow.
3. **See the alerts:** latency rises in `payment`, then in the services that depend on it.
4. **See the incident:** the related alerts appear as one incident.
5. **Read the diagnosis:** the agent gives a probable cause, its evidence, its confidence and a suggested fix.
6. **Validate it:** the engineer accepts or corrects the diagnosis on the web page.
7. **Reset:** use `scripts/chaos.sh` to return to normal.

Three failures are planned: slow payments, failing payments and a memory leak.

## 8. How it works

*Planned design.*

### Anomaly detection

An Isolation Forest isolates data points using random splits. Unusual points are separated from the others in fewer splits, which gives them a higher anomaly score.

The model will be trained on metrics from **normal operation only**: traffic, errors, latency, CPU and memory. It will then be tested on separate runs containing failures, and compared with the threshold alerts on the same runs.

### Alert grouping

Two alerts will join the same incident when both conditions are true:

- they start close together in time;
- their services are linked in the dependency graph.

For example, latency alerts on `payment`, `orders` and `frontend` within a short period should become one incident instead of three.

### AI agent

For each incident, the agent will:

1. read metrics, pod logs, Kubernetes events and deployments through its tools;
2. search for similar past incidents that an engineer has validated;
3. return a probable cause, evidence, a confidence level and a suggested fix.

Three rules protect the cluster and keep the evaluation fair:

- **Read-only access:** Kubernetes permissions will block changes, so safety does not depend on the prompt alone.
- **No access to the answer:** the agent cannot read the file that records the true cause of each injected failure.
- **Separate test data:** test incidents are never added to the history that the agent searches.

## 9. Measured results

**There are no AIOps results yet.** Only values measured on this project will appear here. The checks made on the shop itself are in [docs/phase-1.md](docs/phase-1.md). The final evaluation will answer these questions:

| Question | Measures |
|---|---|
| Is anomaly detection better than thresholds? | Precision, recall, false alerts, detection delay |
| Does grouping reduce noise? | Number of alerts compared with number of incidents |
| Is the agent useful? | Diagnosis accuracy, diagnosis time |

- **Precision:** the share of raised alerts that match a real failure.
- **Recall:** the share of real failures that were detected.

## 10. Troubleshooting, limits and future work

### Troubleshooting

| Problem | What to try |
|---|---|
| `docker info` shows a connection error | Start Docker Desktop and wait until it is ready |
| `kind` is not recognized after installation | Open a new terminal so that the updated PATH is loaded |
| Port 8080 is already used | In `docker-compose.yml`, change `127.0.0.1:8080:8000` to another port, such as `127.0.0.1:8090:8000`, and add `--url http://127.0.0.1:8090` to the load generator command |
| The computer becomes slow | Close heavy applications and stop containers you do not need; `docker ps` lists them |
| The disk is full | Run `docker system df` to see what Docker uses, and check what an image is for before deleting it |

Problems found while building the project will be added here.

### Known limits of the design

- The shop is small and its traffic is simulated, so results may not apply to a real production system.
- The cluster runs on one computer, so failures of a whole machine are not studied.
- Only three types of failure are planned.
- Orders are kept in memory and are lost when the `orders` service restarts.
- An LLM can give a wrong answer with high confidence, which is why an engineer validates every diagnosis.
- With a hosted LLM, the metrics and logs read by the agent are sent to the provider.

### Future work

- Add more failure types, such as network problems or a bad deployment.
- Compare several anomaly detection models and several LLMs.
- Test on a larger application with real traffic.
