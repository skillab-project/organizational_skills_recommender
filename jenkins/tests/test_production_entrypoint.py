import os
import subprocess
import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def test_docker_entrypoint_imports_and_registers_production_routes():
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(PROJECT_ROOT)
    command = [
        sys.executable,
        "-c",
        (
            "import main; "
            "routes = {(route.path, tuple(sorted(route.methods or []))) "
            "for route in main.app.routes if hasattr(route, 'methods')}; "
            "assert ('/gap-analysis', ('POST',)) in routes; "
            "assert ('/workforce-gap-recommendation', ('POST',)) in routes"
        ),
    ]

    result = subprocess.run(
        command,
        cwd=PROJECT_ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert result.returncode == 0, result.stderr