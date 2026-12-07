from unittest.mock import Mock, call

import pytest

from scripts.deploy import DeploymentError, Release, deploy


NEW = Release(image="example/taxi:" + "a" * 40, sha="a" * 40)
PREVIOUS = Release(image="example/taxi:" + "b" * 40, sha="b" * 40)


def health(release, *, status="ok", database="ok"):
    return {"status": status, "database": database, "version": release.sha}


def deployment_target(*, previous=PREVIOUS, probes=None):
    target = Mock(spec=["current_release", "pull", "activate", "health", "stop"])
    target.current_release.return_value = previous
    target.health.side_effect = probes if probes is not None else [health(NEW)]
    return target


def test_waits_for_app_database_and_new_sha_before_reporting_success():
    target = deployment_target(
        probes=[
            None,
            health(PREVIOUS),
            health(NEW, status="unavailable"),
            health(NEW, database="unavailable"),
            health(NEW),
        ],
    )
    sleep = Mock()

    deploy(target, NEW, attempts=5, delay_seconds=2, sleep=sleep)

    assert target.mock_calls == [
        call.current_release(),
        call.pull(NEW.image),
        call.activate(NEW.image),
        *[call.health()] * 5,
    ]
    assert sleep.call_args_list == [call(2)] * 4


def test_failed_health_restores_previous_image_but_reports_deployment_failure():
    target = deployment_target(probes=[None, health(NEW, database="unavailable"), health(PREVIOUS)])

    with pytest.raises(DeploymentError, match="restored"):
        deploy(target, NEW, attempts=2, delay_seconds=1, sleep=Mock())

    assert target.activate.call_args_list == [call(NEW.image), call(PREVIOUS.image)]
    target.pull.assert_called_once_with(NEW.image)
    assert target.health.call_count == 3
    target.stop.assert_not_called()


def test_failed_first_deploy_stops_failed_service_when_no_previous_image_exists():
    target = deployment_target(previous=None, probes=[None, None])

    with pytest.raises(DeploymentError, match="no previous"):
        deploy(target, NEW, attempts=2, delay_seconds=1, sleep=Mock())

    target.activate.assert_called_once_with(NEW.image)
    target.stop.assert_called_once_with()
    assert target.health.call_count == 2


def test_pull_failure_leaves_running_release_untouched():
    target = deployment_target()
    target.pull.side_effect = DeploymentError("pull failed")

    with pytest.raises(DeploymentError, match="pull failed"):
        deploy(target, NEW, attempts=2, delay_seconds=1, sleep=Mock())

    target.pull.assert_called_once_with(NEW.image)
    target.activate.assert_not_called()
    target.health.assert_not_called()
    target.stop.assert_not_called()


def test_failed_recreation_still_restores_and_checks_previous_release():
    target = deployment_target(probes=[health(PREVIOUS)])
    target.activate.side_effect = [DeploymentError("compose up failed"), None]

    with pytest.raises(DeploymentError, match="restored"):
        deploy(target, NEW, attempts=2, delay_seconds=1, sleep=Mock())

    assert target.activate.call_args_list == [call(NEW.image), call(PREVIOUS.image)]
    target.health.assert_called_once_with()


def test_rollback_health_check_is_also_bounded_and_reports_failure():
    target = deployment_target(probes=[None, None, health(NEW), None])
    sleep = Mock()

    with pytest.raises(DeploymentError, match="rollback failed"):
        deploy(target, NEW, attempts=2, delay_seconds=1, sleep=sleep)

    assert target.activate.call_args_list == [call(NEW.image), call(PREVIOUS.image)]
    assert target.health.call_count == 4
    assert sleep.call_args_list == [call(1), call(1)]
