# Thumbs Up Deploy

Deploy to Kubernetes with your thumb. Hold a thumbs up at the webcam for 2 seconds and the newest tested version ships. Hold a thumbs down and the previous version comes back.

| 👍 JT ships v2 | 👎 Omid brings back v1 |
| --- | --- |
| ![JT holds a thumbs up at the webcam, and the web page behind shows v2 on pink](Documentation/Screenshot%202026-12-25%20at%209.14.27%E2%80%AFpm.png) | ![Omid holds a thumbs down at the webcam, and the web page behind shows v1 on blue](Documentation/Screenshot%202026-12-25%20at%209.15.23%E2%80%AFpm.png) |

## How it works

```mermaid
flowchart LR
    merge[Merge to main] --> pipeline[GitHub Actions<br>tests, then builds] --> image[Image on GHCR<br>one per commit]
    webcam[Webcam<br>MediaPipe] --> hold[2 second hold] --> controller[deploy.py]
    controller -- is it green? --> pipeline
    controller --> cluster[Kubernetes<br>3 pods]
    image --> cluster
```

| Gesture | Hold | What happens |
| --- | --- | --- |
| 👍 Thumbs up | 2 seconds | Ships the newest commit on `main`, but only if its pipeline is green |
| 👎 Thumbs down | 2 seconds | Rolls back to the previous version |
| Anything else | Any time | Nothing |

Kubernetes replaces the pods one at a time and keeps the old ones until the new ones are ready, so the page stays online. If a new version isn't healthy within 60 seconds, the controller goes back to the old one.

## Try the gestures

This deploys nothing. You only need a webcam, Git and [uv](https://docs.astral.sh/uv/).

```
git clone https://github.com/JTTrinborg/thumbs-up-deploy.git
cd thumbs-up-deploy
uv run --python 3.12 --with mediapipe==1.5.0 controller/gesture.py --dry-run
```

Press `q` in the video window to stop. If the wrong camera opens, add `--camera 1`. MediaPipe 1.5.0 does not run on Intel Macs.

## Run the whole thing

You also need Docker, [k3d](https://k3d.io), kubectl and the GitHub CLI, logged in with `gh auth login`.

Create the cluster and put a first version on it:

```
k3d cluster create thumbs -p "8080:80@loadbalancer"
docker build -t web:dev .
k3d image import web:dev -c thumbs
kubectl apply -f k8s/app.yaml
kubectl rollout status deployment/web
```

Open http://localhost:8080, then start the controller:

```
uv run --python 3.12 --with mediapipe==1.5.0 controller/gesture.py --repo JTTrinborg/thumbs-up-deploy
```

To ship something of your own, fork the repo, put your image name in `.github/workflows/ship.yml` and make the package public. Then change `app/version.json`, merge it to `main`, wait for green and give it a thumbs up.

Clean up with `k3d cluster delete thumbs`.

## What is in here

| Path | What it does |
| --- | --- |
| `app/` | The web page that shows the live version |
| `Dockerfile` | Packs the page into an image |
| `.github/workflows/ship.yml` | Tests every change, then builds and stores the image |
| `k8s/app.yaml` | 3 pods, a service and an ingress |
| `controller/gesture.py` | Webcam, gesture model and screen text |
| `controller/hold.py` | Decides when a thumb was held long enough |
| `controller/deploy.py` | Ships and rolls back |
| `tests/` | 10 tests for the hold, the shipping rules and the version file |

Run the tests with `python3 -m unittest discover -s tests`. They need no webcam and no cluster.

## Breaking it on purpose

We merged a [failing test](https://github.com/JTTrinborg/thumbs-up-deploy/pull/6) and an [app that crashes at startup](https://github.com/JTTrinborg/thumbs-up-deploy/pull/7) to try out the two safety nets: a red pipeline can't ship, and a version that never gets healthy is taken back.

## Limits

This is a fun demo, not a way to run production.

- There is no identity check. Anyone in front of the camera can deploy.
- Thumbs down goes back one step, so a second one brings the newer version back.
- Right after a failed ship, that one step back is the broken version. Ship a working version before using thumbs down again.

The controller only ever talks to one cluster, `k3d-thumbs`, so a gesture can't reach anything else.

## Who made it

Built in one evening on the Gold Coast, 25 December 2026.

- **Jan Thomas (JT) Trinborg:** the platform, from image and pipeline to cluster and deploys
- **Omid Deldar:** the vision, from webcam and gesture model to the 2 second hold