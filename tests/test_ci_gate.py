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
