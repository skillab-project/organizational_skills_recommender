from app import recruitment_service, task_manager, tracker_client


def _clear_recruitment_state() -> None:
    with recruitment_service._lock:
        recruitment_service._employee_datasets.clear()
        recruitment_service._recruitment_sessions.clear()


def _clear_task_state() -> None:
    with task_manager._lock:
        task_manager._tasks.clear()


def pytest_runtest_setup():
    _clear_recruitment_state()
    _clear_task_state()
    tracker_client._cached_token = None


def pytest_runtest_teardown():
    _clear_recruitment_state()
    _clear_task_state()
    tracker_client._cached_token = None