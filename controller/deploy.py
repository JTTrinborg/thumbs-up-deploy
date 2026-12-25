import json
import subprocess

# The only cluster this code may touch. Stops a gesture from hitting another one.
CONTEXT = "k3d-thumbs"


# Our own error type. The camera shows its text on screen when something goes wrong.
class DeployError(Exception):
    pass


# Runs one terminal command and returns what it printed.
# Raises DeployError if the command failed.
def run(*cmd):
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise DeployError(result.stderr.strip())
    return result.stdout.strip()


# Shortcut for kubectl commands, always against our own cluster.
def kubectl(*args):
    return run("kubectl", "--context", CONTEXT, *args)


# Asks GitHub for the newest pipeline run on main.
# Returns its commit SHA, but only if the run is finished and green.
def green_commit(repo):
    runs = json.loads(run(
        "gh", "run", "list", "--repo", repo, "--workflow", "ship.yml",
        "--branch", "main", "--event", "push", "--limit", "1",
        "--json", "headSha,status,conclusion"))
    if not runs:
        raise DeployError("No pipeline run found")
    latest = runs[0]
    if latest["status"] != "completed":
        raise DeployError("Pipeline is still running")
    if latest["conclusion"] != "success":
        raise DeployError("Pipeline is red, not shipping")
    return latest["headSha"]


# Waits until all pods run the new version. Fails after 60 seconds.
def wait_for_rollout():
    kubectl("rollout", "status", "deployment/web", "--timeout=60s")


# Thumbs up. Puts the newest green version live.
# Goes back to the old version by itself if the new one never gets healthy.
def ship(repo):
    sha = green_commit(repo)
    image = f"ghcr.io/{repo.lower()}:{sha}"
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
    return f"Shipped {sha[:7]}"


# Thumbs down. Goes back to the previous version.
def roll_back():
    kubectl("rollout", "undo", "deployment/web")
    wait_for_rollout()
    return "Rolled back"