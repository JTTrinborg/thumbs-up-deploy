"""Everything that touches GitHub and Kubernetes. Fixed commands only."""
import json
import subprocess

CONTEXT = "k3d-thumbs"  # hard coded, so a gesture can never hit another cluster


class DeployError(Exception):
    pass


def run(*cmd):
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode:
        raise DeployError((done.stderr or done.stdout).strip()[:300])
    return done.stdout.strip()


def kubectl(*args):
    return run("kubectl", "--context", CONTEXT, *args)


def green_commit(repo):
    """The newest commit on main, only if its pipeline passed."""
    runs = json.loads(run(
        "gh", "run", "list", "--repo", repo, "--workflow", "ship.yml", "--branch", "main",
        "--event", "push", "--limit", "1", "--json", "headSha,status,conclusion"))
    if not runs:
        raise DeployError("No pipeline run found")
    if runs[0]["status"] != "completed":
        raise DeployError("Pipeline is still running")
    if runs[0]["conclusion"] != "success":
        raise DeployError("Pipeline is red, not shipping")
    return runs[0]["headSha"]


def wait_for_rollout():
    kubectl("rollout", "status", "deployment/web", "--timeout=60s")


def ship(repo):
    image = f"ghcr.io/{repo.lower()}:{green_commit(repo)}"
    live = kubectl("get", "deployment/web", "-o",
                   "jsonpath={.spec.template.spec.containers[0].image}")
    if live == image:
        return "Already live"
    kubectl("set", "image", "deployment/web", f"web={image}")
    try:
        wait_for_rollout()
    except DeployError:
        kubectl("rollout", "undo", "deployment/web")
        raise DeployError("Rollout failed, went back to the old version")
    return f"Shipped {image[-40:][:7]}"


def roll_back():
    kubectl("rollout", "undo", "deployment/web")
    wait_for_rollout()
    return "Rolled back"
