from dataclasses import dataclass


class DeploymentError(RuntimeError):
    """A release could not be deployed or verified."""


@dataclass(frozen=True)
class Release:
    image: str
    sha: str


def deploy(target, release, *, attempts, delay_seconds, sleep):
    """Entry point for the deployment contract tests."""
