[![Dynamic DevOps Roadmap](https://img.shields.io/badge/Dynamic_DevOps_Roadmap-559e11?style=for-the-badge&logo=Vercel&logoColor=white)](https://devopsroadmap.io/getting-started/)
[![Community](https://img.shields.io/badge/Join_Community-%23FF6719?style=for-the-badge&logo=substack&logoColor=white)](https://newsletter.devopsroadmap.io/subscribe)
[![Telegram Group](https://img.shields.io/badge/Telegram_Group-%232ca5e0?style=for-the-badge&logo=telegram&logoColor=white)](https://t.me/DevOpsHive/985)
[![Fork on GitHub](https://img.shields.io/badge/Fork_On_GitHub-%2336465D?style=for-the-badge&logo=github&logoColor=white)](https://github.com/DevOpsHiveHQ/devops-hands-on-project-hivebox/fork)

# HiveBox - DevOps End-to-End Hands-On Project

<p align="center">
  <a href="https://devopsroadmap.io/projects/hivebox" style="display: block; padding: .5em 0; text-align: center;">
    <img alt="HiveBox - DevOps End-to-End Hands-On Project" border="0" width="90%" src="https://devopsroadmap.io/img/projects/hivebox-devops-end-to-end-project.png" />
  </a>
</p>

> [!CAUTION]
> **[Fork](https://github.com/DevOpsHiveHQ/devops-hands-on-project-hivebox/fork)** this repo, and create PRs in your fork, **NOT** in this repo!

> [!TIP]
> If you are looking for the full roadmap, including this project, go back to the [getting started](https://devopsroadmap.io/getting-started) page.

This repository is the starting point for [HiveBox](https://devopsroadmap.io/projects/hivebox/), the end-to-end hands-on project.

You can fork this repository and start implementing the [HiveBox](https://devopsroadmap.io/projects/hivebox/) project. HiveBox project follows the same Dynamic MVP-style mindset used in the [roadmap](https://devopsroadmap.io/).

The project aims to cover the whole Software Development Life Cycle (SDLC). That means each phase will cover all aspects of DevOps, such as planning, coding, containers, testing, continuous integration, continuous delivery, infrastructure, etc.

Happy DevOpsing ♾️

## Before you start

Here is a pre-start checklist:

- ⭐ <a target="_blank" href="https://github.com/DevOpsHiveHQ/dynamic-devops-roadmap">Star the **roadmap** repo</a> on GitHub for better visibility.
- ✉️ <a target="_blank" href="https://newsletter.devopsroadmap.io/subscribe">Join the community</a> for the project community activities, which include mentorship, job posting, online meetings, workshops, career tips and tricks, and more.
- 🌐 <a target="_blank" href="https://t.me/DevOpsHive/985">Join the Telegram group</a> for interactive communication.

## Preparation

- [Create GitHub account](https://docs.github.com/en/get-started/start-your-journey/creating-an-account-on-github) (if you don't have one), then [fork this repository](https://github.com/DevOpsHiveHQ/devops-hands-on-project-hivebox/fork) and start from there.
- [Create GitHub project board](https://docs.github.com/en/issues/planning-and-tracking-with-projects/creating-projects/creating-a-project) for this repository (use `Kanban` template).
- Each phase should be presented as a pull request against the `main` branch. Don’t push directly to the main branch!
- Document as you go. Always assume that someone else will read your project at any phase.
- You can get senseBox IDs by checking the [openSenseMap](https://opensensemap.org/) website. Use 3 senseBox IDs close to each other (you can use the following [5eba5fbad46fb8001b799786](https://opensensemap.org/explore/5eba5fbad46fb8001b799786), [5c21ff8f919bf8001adf2488](https://opensensemap.org/explore/5c21ff8f919bf8001adf2488), and [5ade1acf223bd80019a1011c](https://opensensemap.org/explore/5ade1acf223bd80019a1011c)). Just copy the IDs, you will need them in the next steps.

<br/>
<p align="center">
  <a href="https://devopsroadmap.io/projects/hivebox/" imageanchor="1">
    <img src="https://img.shields.io/badge/Get_Started_Now-559e11?style=for-the-badge&logo=Vercel&logoColor=white" />
  </a><br/>
</p>

---

## Implementation

### Version API

Install the runtime dependencies (see [Dependencies](#dependencies)), then
start the API locally and query it from a second terminal:

```sh
python3 -m pip install --require-hashes -r requirements.txt
python3 hivebox.py --serve
curl -i http://127.0.0.1:8080/version
```

`GET /version` takes no parameters and returns HTTP 200 with
`Content-Type: application/json` and a body such as `{"version": "v0.0.1"}`.
`python3 hivebox.py` prints the same version to the terminal.

The version comes from `VERSION` in `hivebox.py`. To set a new release version,
update that value before building the image. The build copies the Python file
into the image, so each container started from that image reports the same
version.

### Run HiveBox in Docker

From the repository root, build the image and start the container:

```sh
docker build -f dockerfile -t hivebox:local .
docker run --rm -p 127.0.0.1:8080:8080 hivebox:local
```

In a second terminal, check the running container:

```sh
curl -fsSi http://127.0.0.1:8080/version
```

Expect HTTP 200 and a JSON response such as `{"version": "v0.0.1"}`.
Press Ctrl+C in the terminal running Docker to stop the container.

### Local Kubernetes cluster

HiveBox uses [kind](https://kind.sigs.k8s.io/) to run a local Kubernetes
cluster. Each cluster node is a Docker container, so Docker must be running.
Tested with:

| Tool | Version | Installation |
|------|---------|--------------|
| Docker Engine | 29.10.1 | [Install Docker Engine](https://docs.docker.com/engine/install/) |
| kubectl | 1.37.4 | [Install kubectl](https://kubernetes.io/docs/tasks/tools/) |
| kind | 0.33.0 (Kubernetes 1.37.0) | [Install kind](https://kind.sigs.k8s.io/docs/user/quick-start/#installation) |
| Helm | 4.2.2 | [Install Helm](https://helm.sh/docs/intro/install/) |

The cluster is defined in [`k8s/kind-config.yaml`](k8s/kind-config.yaml):
one node with a pinned Kubernetes image, and host ports 80 and 443 forwarded
to the ingress controller. The ports are bound to `127.0.0.1`, so the cluster
is only reachable from your own machine. Ports 80 and 443 must be free.

Create the cluster from the repository root and wait until it is ready:

```sh
kind create cluster --config k8s/kind-config.yaml --wait 120s
kubectl --context kind-hivebox get nodes
```

Expect one node, `hivebox-control-plane`, with status `Ready`. kind adds the
context `kind-hivebox` to your kubeconfig and makes it the current one. Check
which cluster `kubectl` talks to with `kubectl config current-context`.

Delete the cluster and everything in it:

```sh
kind delete cluster --name hivebox
```

### Ingress controller

[Traefik](https://doc.traefik.io/traefik/) routes HTTP requests from
`localhost` to services in the cluster:

```
localhost:80 ──▶ kind node :30080 ──▶ Traefik (NodePort service) ──▶ Ingress rules ──▶ app service
```

The roadmap suggests Ingress-Nginx, which was retired in March 2026 and no
longer receives security updates. Traefik is maintained and handles the same
standard Kubernetes `Ingress` resources.

Install it with Helm into its own namespace, using the pinned chart version
and the settings in [`k8s/traefik-values.yaml`](k8s/traefik-values.yaml):

```sh
helm repo add traefik https://traefik.github.io/charts
helm repo update
helm install traefik traefik/traefik \
  --version 43.2.0 \
  --namespace traefik --create-namespace \
  --values k8s/traefik-values.yaml \
  --wait
```

kind has no cloud load balancer, so the values expose Traefik as a
`NodePort` service on ports 30080 (HTTP) and 30443 (HTTPS), which the kind
configuration maps to `localhost`. They also make `traefik` the default
`IngressClass`.

Check the installation:

```sh
kubectl -n traefik get pods,svc
kubectl get ingressclass
curl -i http://localhost/
```

Expect a running Traefik pod, the IngressClass `traefik (default)`, and
`HTTP/1.1 404 Not Found` from `curl`: the request reached Traefik, which has
no routing rule for `/` yet.

### Temperature data source

HiveBox uses the three senseBox IDs listed in Preparation by default. To
choose a different set, start the API with `SENSEBOX_IDS` set to three
distinct, comma-separated senseBox IDs:

```sh
SENSEBOX_IDS=5eba5fbad46fb8001b799786,5c21ff8f919bf8001adf2488,5ade1acf223bd80019a1011c \
  python3 hivebox.py --serve
```

Replace the example IDs with your selection. In Docker, add
`-e SENSEBOX_IDS="$SENSEBOX_IDS"` before the image name in the run command
after setting the variable in your shell.
Invalid selections are rejected at server startup. For each selected station,
HiveBox fetches the latest sensor readings from openSenseMap. For example:

```sh
curl -fsS https://api.opensensemap.org/boxes/5c21ff8f919bf8001adf2488/sensors
```

HiveBox uses `https://api.opensensemap.org` by default. Set
`OPENSENSEMAP_URL` to use another server with the same API, for example a
fake server in tests. Only `http://` and `https://` URLs are accepted; any
other value is rejected at server startup.

In the recorded response, the sensor titled `Temperatur` has unit `°C` and
`lastMeasurement.value` is the string `"7.73"`. Its measurement timestamp,
`lastMeasurement.createdAt`, is `2026-12-02T16:58:55.572Z` in UTC. The same
station also reports `Bodentemperatur` in `°C`, so the unit alone cannot
identify the air temperature sensor.

For the `GET /temperature` endpoint, consider all three configured
stations. Take one reading per station from the sensor titled `Temperatur`
with unit `°C`. The reading must have a finite numeric value and a valid UTC
timestamp between the calculation time minus one hour and the calculation
time, inclusive. Use the timestamp on the temperature reading itself. Average
the readings from the stations that meet these conditions.

`GET /temperature` takes no parameters. If at least one station request
succeeds, it returns HTTP 200. For example, two eligible readings and one
failed request produce:

```json
{"average_temperature": 6.4, "status": "Too Cold", "unit": "°C", "station_count": 2, "failed_station_count": 1, "partial": true}
```

`status` classifies `average_temperature`. The boundaries 10 °C and 37 °C
count as `Good`, so every value has exactly one status:

| `average_temperature` | `status`     |
|-----------------------|--------------|
| below 10              | `"Too Cold"` |
| 10 to 37, inclusive   | `"Good"`     |
| above 37              | `"Too Hot"`  |
| `null`                | `null`       |

The roadmap specifies "less than 10", "between 11-36" and "more than 37",
which leaves 10–11 °C and 36–37 °C unassigned. HiveBox closes these gaps by
extending the `Good` range to the stated limits.

`station_count` counts readings used in the average. A station that responds
without an eligible reading does not count as a failed request. If none of
the successful responses contain an eligible reading, the average and
`status` are `null` and `station_count` is zero. `partial` is true whenever at least one
station request fails.

If all requests time out, the endpoint returns HTTP 504 with
`{"error": "opensensemap_timeout"}`. Other cases where all requests fail
return HTTP 502 with `{"error": "opensensemap_unavailable"}`.

The [recorded API response](tests/fixtures/opensensemap_sensors.json) can be used
in offline tests. Use a fixed calculation time when testing against it so that
the expected result stays the same as the fixture ages.

Regression case for unit tests (issue #6): one station reports a fresh
`8 °C`, one reports a two-hour-old reading, and one times out. Expect HTTP 200,
`average_temperature: 8`, `station_count: 1`, `failed_station_count: 1`, and
`partial: true`.

### Metrics endpoint

`GET /metrics` takes no parameters and returns HTTP 200 with the default
[Prometheus](https://prometheus.io/) metrics of the running process in the
Prometheus text format, for example memory usage, CPU time, open file
descriptors, garbage collection and the Python version:

```sh
curl -s http://127.0.0.1:8080/metrics | grep -E '^(process_resident_memory_bytes|python_info)'
```

The metrics come from the official
[`prometheus_client`](https://github.com/prometheus/client_python) library.

### Dependencies

Dependencies are pinned with hashes, so every install and image build uses
exactly the same packages:

| Input file          | Locked file           | Used by                         |
|---------------------|-----------------------|---------------------------------|
| `requirements.in`   | `requirements.txt`    | Docker image (runtime)          |
| `requirements-ci.in`| `requirements-ci.txt` | CI: tests and pylint (includes runtime) |

Edit only the `.in` files, then regenerate the locked files with the same
Python version as the image (3.12):

```sh
pip-compile --generate-hashes --output-file=requirements.txt requirements.in
pip-compile --generate-hashes --output-file=requirements-ci.txt requirements-ci.in
```

### Tests

Install the CI dependencies once:

```sh
python3 -m pip install --require-hashes -r requirements-ci.txt
```

| Suite | Location | What it tests | Command |
|-------|----------|---------------|---------|
| Unit | `tests/` | Single functions and the request handler in memory, with openSenseMap patched out | `python3 -B -m unittest discover -s tests -v` |
| Integration | `tests/integration/` | HiveBox as a real process over HTTP, including startup configuration | `python3 -B -m unittest discover -s tests/integration -v` |

CI runs both suites on every pull request and every push to `main`. The
Docker image is only built if both pass.

The integration tests start `hivebox.py --serve` on a free local port and
point `OPENSENSEMAP_URL` to a fake openSenseMap server that runs inside the
test. The fake server returns fresh readings or HTTP errors as configured
per test, so the results are reproducible and need no internet access.
The unit test discovery does not pick up `tests/integration/`, because the
directory is not a Python package.
