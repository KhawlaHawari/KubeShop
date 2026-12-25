# KubeShop

KubeShop is a small online shop running on a local Kubernetes cluster, with an AIOps system that watches it. When something breaks, the system detects the incident, groups the related alerts, and asks an AI agent for the probable cause and a suggested fix. An engineer then accepts or corrects the diagnosis.

This is a final-year engineering project (PFE).

> **Project status: design stage.** No code has been written yet. This README describes the intended design. Sections marked *Planned* cannot be followed yet, and will be replaced with tested instructions as each phase is finished.

| Phase | Content | Status |
|---|---|---|
| 1 | Shop: four Python services | Not started |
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

*Planned.*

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

Today the repository contains only this file. The planned structure is:

```text
KubeShop/
├── README.md
├── .env.example      # Names of the settings, without real keys
├── services/         # frontend, catalog, orders, payment
├── load/             # Load generator
├── k8s/              # Kubernetes and monitoring YAML files
├── scripts/          # setup.sh, cleanup.sh, chaos.sh
├── detection/        # Dataset export, Isolation Forest, comparison
├── grouping/         # Alert grouping
├── agent/            # LangGraph agent, MCP tools, RAG
├── validation/       # Web page for the engineer
├── data/             # Datasets, chaos runs, incident history
├── results/          # Measured results and charts
└── docs/             # One explanation file per phase
```

## 5. Requirements and installation

### Requirements

| Need | Details |
|---|---|
| RAM | Developed on a 16 GB computer. The minimum has not been measured. |
| Disk | Several GB for Docker images and Python libraries. The exact size has not been measured. |
| Software | Docker, kind, kubectl, Python 3.12, git |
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

The project's `.sh` scripts are intended to run in **Git Bash**, which is installed with git.

These package names were checked in winget, but the full installation has not yet been tested on a clean computer.

### Linux and macOS

Install the same tools from their official pages: [Docker](https://docs.docker.com/get-docker/), [kind](https://kind.sigs.k8s.io/docs/user/quick-start/), [kubectl](https://kubernetes.io/docs/tasks/tools/), [Python](https://www.python.org/downloads/) and [git](https://git-scm.com/downloads). The project has not been tested on these systems.

### API keys

*Planned.* Keys will go in a file named `.env`, which git will ignore. Never commit a real key.

## 6. Start, use and stop the project

*Planned: these scripts do not exist yet.*

| Action | Command |
|---|---|
| Create the cluster and deploy everything | `./scripts/setup.sh` |
| Delete the cluster | `./scripts/cleanup.sh` |

The URLs of the shop, Grafana, Prometheus and the validation page will be listed here once they are deployed.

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

**There are no results yet.** Only values measured on this project will appear here.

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
| The computer becomes slow | Close heavy applications and stop containers you do not need; `docker ps` lists them |
| The disk is full | Run `docker system df` to see what Docker uses, and check what an image is for before deleting it |

Problems found while building the project will be added here.

### Known limits of the design

- The shop is small and its traffic is simulated, so results may not apply to a real production system.
- The cluster runs on one computer, so failures of a whole machine are not studied.
- Only three types of failure are planned.
- An LLM can give a wrong answer with high confidence, which is why an engineer validates every diagnosis.
- With a hosted LLM, the metrics and logs read by the agent are sent to the provider.

### Future work

- Add more failure types, such as network problems or a bad deployment.
- Compare several anomaly detection models and several LLMs.
- Test on a larger application with real traffic.
