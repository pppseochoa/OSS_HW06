import json
import os
import re
from dataclasses import dataclass
from subprocess import DEVNULL, PIPE, SubprocessError, run
from time import sleep


class DeploymentError(RuntimeError):
    """A release could not be deployed or verified."""


@dataclass(frozen=True)
class Release:
    image: str
    sha: str


def deploy(target, release, *, attempts, delay_seconds, sleep):
    """Deploy and verify the revision, restoring the previous image on failure."""
    previous = target.current_release()
    target.pull(release.image)
    try:
        target.activate(release.image)
        if wait_for_health(target, release.sha, attempts, delay_seconds, sleep):
            return
        raise DeploymentError("new release failed health verification")
    except DeploymentError as error:
        if previous is None:
            try:
                target.stop()
            except DeploymentError as stop_error:
                raise DeploymentError("no previous release and failed service could not be stopped") from stop_error
            raise DeploymentError("no previous release; failed service stopped") from error

        try:
            target.activate(previous.image)
            if not wait_for_health(target, previous.sha, attempts, delay_seconds, sleep):
                raise DeploymentError("previous release failed health verification")
        except DeploymentError as rollback_error:
            raise DeploymentError("rollback failed; inspect the deployment host") from rollback_error
        raise DeploymentError("deployment failed; previous release restored") from error


def wait_for_health(target, sha, attempts, delay_seconds, sleep):
    for attempt in range(attempts):
        report = target.health()
        if (
            isinstance(report, dict)
            and report.get("status") == "ok"
            and report.get("database") == "ok"
            and report.get("version") == sha
        ):
            return True
        if attempt + 1 < attempts:
            sleep(delay_seconds)
    return False


class DockerCompose:
    def _docker(self, arguments, *, operation, image=None, timeout=60):
        env = os.environ.copy()
        if image is not None:
            env["TAXI_IMAGE"] = image
        try:
            result = run(
                ["docker", *arguments], env=env, stdout=PIPE, stderr=DEVNULL,
                text=True, check=True, timeout=timeout,
            )
        except (OSError, SubprocessError) as error:
            raise DeploymentError(f"{operation} failed") from error
        return result.stdout.strip()

    def current_release(self):
        containers = self._docker(
            ["compose", "ps", "--all", "--quiet", "web"], operation="locating current release"
        ).splitlines()
        if not containers:
            return None
        if len(containers) != 1:
            raise DeploymentError("expected one existing web container")

        image_id = self._docker(
            ["inspect", "--format", "{{.Image}}", containers[0]], operation="reading current image"
        )
        version = self._docker(
            ["image", "inspect", "--format", '{{ index .Config.Labels "org.opencontainers.image.revision" }}', image_id],
            operation="reading current image revision",
        )
        if not re.fullmatch(r"sha256:[a-f0-9]{64}", image_id) or not version or version == "<no value>":
            raise DeploymentError("cannot identify the existing image for rollback")

        # Pin the exact local image before Compose replaces its container.
        rollback_image = f"taxi-demand-advisor-rollback:{image_id.removeprefix('sha256:')}"
        self._docker(["image", "tag", image_id, rollback_image], operation="retaining rollback image")
        return Release(rollback_image, version)

    def pull(self, image):
        self._docker(["pull", image], operation="image pull", timeout=300)

    def activate(self, image):
        self._docker(
            ["compose", "up", "--detach", "--no-build", "--pull", "never", "web"],
            operation="Compose activation", image=image, timeout=120,
        )

    def health(self):
        # A Compose exec probes the container directly regardless of the published host port.
        probe = (
            "import urllib.request\n"
            "with urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3) as response:\n"
            "    if response.status != 200: raise SystemExit(1)\n"
            "    print(response.read().decode('utf-8'))\n"
        )
        try:
            content = self._docker(
                ["compose", "exec", "-T", "web", "python", "-c", probe],
                operation="health probe", timeout=8,
            )
            return json.loads(content)
        except (DeploymentError, ValueError):
            return None

    def stop(self):
        self._docker(
            ["compose", "rm", "--stop", "--force", "web"], operation="stopping failed service"
        )


def main():
    image = os.getenv("TAXI_IMAGE", "")
    sha = os.getenv("GITHUB_SHA", "")
    if not re.fullmatch(r"[a-f0-9]{40}", sha) or not image.endswith(f":{sha}"):
        print("Deployment requires TAXI_IMAGE tagged with the full GITHUB_SHA.")
        return 2
    try:
        deploy(DockerCompose(), Release(image, sha), attempts=12, delay_seconds=3, sleep=sleep)
    except DeploymentError as error:
        print(error)
        return 1
    print(f"Verified deployment revision {sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
