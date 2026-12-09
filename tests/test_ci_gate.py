import json
from pathlib import Path

import yaml


WORKFLOW_PATH = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "ci-cd.yml"


def read_workflow():
    assert WORKFLOW_PATH.is_file(), "The GitHub Actions CI/CD workflow is missing."
    return yaml.load(WORKFLOW_PATH.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)


def job_needs(workflow, job):
    needs = workflow["jobs"][job].get("needs", [])
    return [needs] if isinstance(needs, str) else needs


def test_ci_build_and_deploy_require_successful_upstream_jobs():
    workflow = read_workflow()

    assert "test" in job_needs(workflow, "build")
    assert "build" in job_needs(workflow, "deploy")
    for job in ("build", "deploy"):
        condition = workflow["jobs"][job].get("if", "")
        assert not any(bypass in condition for bypass in ("always()", "failure()", "cancelled()"))


def test_ci_runs_on_pr_and_restricts_deployment_to_main():
    workflow = read_workflow()

    assert "pull_request" in workflow["on"]
    assert "main" in workflow["on"]["push"]["branches"]
    steps = workflow["jobs"]["test"]["steps"]
    assert any("pytest" in step.get("run", "") for step in steps)
    assert "pull_request" not in workflow["jobs"]["test"].get("if", "")
    for job in ("build", "deploy"):
        condition = workflow["jobs"][job]["if"]
        assert "github.ref == 'refs/heads/main'" in condition
        assert (
            "github.event_name != 'pull_request'" in condition
            or "github.event_name == 'push'" in condition
        )
    assert workflow["jobs"]["deploy"]["environment"] == "production"


def test_ci_only_exposes_llm_api_key_to_deploy_job():
    workflow = read_workflow()
    jobs = workflow["jobs"]
    llm_secret = "secrets.FACTCHAT_API_KEY"

    assert llm_secret not in json.dumps(workflow.get("env", {}))
    assert llm_secret not in json.dumps(jobs["test"])
    assert llm_secret not in json.dumps(jobs["build"])
    assert llm_secret in json.dumps(jobs["deploy"])


def test_gate_drill_push_enters_the_job_chain_but_cannot_publish_an_image():
    workflow = read_workflow()
    jobs = workflow["jobs"]
    drill_ref = "github.ref == 'refs/heads/ci/test-gate'"

    assert "ci/test-gate" in workflow["on"]["push"]["branches"]
    for job in ("build", "deploy"):
        assert drill_ref in jobs[job]["if"]
    assert "test" in job_needs(workflow, "build")
    assert "build" in job_needs(workflow, "deploy")
    guard = jobs["build"]["steps"][0]
    assert drill_ref in guard["if"]
    assert "exit 1" in guard["run"]
    assert "simulate_test_failure" not in workflow["on"].get("workflow_dispatch", {})


def test_ci_uses_windows_runner_only_for_deploy():
    jobs = read_workflow()["jobs"]

    assert jobs["test"]["runs-on"] == "ubuntu-24.04"
    assert jobs["build"]["runs-on"] == "ubuntu-24.04"
    assert jobs["deploy"]["runs-on"] == ["self-hosted", "windows", "x64", "taxi-deploy"]


def test_deploy_checks_installed_python_and_linux_engine_before_docker_login():
    jobs = read_workflow()["jobs"]
    deploy = jobs["deploy"]
    steps = deploy["steps"]
    python_setups = [
        step for step in jobs["test"]["steps"]
        if step.get("uses", "").startswith("actions/setup-python@")
    ]
    assert [step["with"]["python-version"] for step in python_setups] == ["3.12"]
    assert not any(step.get("uses", "").startswith("actions/setup-python@") for step in steps)
    python_checks = [
        (index, step) for index, step in enumerate(steps)
        if "sys.version_info" in step.get("run", "")
    ]
    preflights = [
        (index, step) for index, step in enumerate(steps)
        if "docker info" in step.get("run", "")
    ]
    assert len(python_checks) == 1, "Deploy must verify the installed Python version"
    assert len(preflights) == 1, "Deploy must verify the Docker engine before login"
    python_index, python_check = python_checks[0]
    preflight_index, preflight = preflights[0]
    login_index = next(
        index for index, step in enumerate(steps)
        if step.get("uses", "").startswith("docker/login-action@")
    )

    assert deploy["defaults"]["run"]["shell"] == "powershell"
    assert python_index < preflight_index < login_index
    assert "Get-Command python.exe" in python_check["run"]
    assert "Select-Object -First 1" in python_check["run"]
    assert "(3, 11)" in python_check["run"]
    assert "Python executable was not found" in python_check["run"]
    assert "Python 3.11 or later is required" in python_check["run"]
    assert "TAXI_DEPLOY_PYTHON=" in python_check["run"]
    assert "$env:GITHUB_ENV" in python_check["run"]
    assert "{{.OSType}}" in preflight["run"]
    assert "-ne 'linux'" in preflight["run"]
    assert "docker compose version" in preflight["run"]
    assert steps[-1]["run"] == "& $env:TAXI_DEPLOY_PYTHON -m scripts.deploy"
