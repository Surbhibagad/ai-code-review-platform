"""Hardened Docker container runner for executing untrusted Pytest code."""

import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4

from app.core.config import Settings
from app.core.logging import get_logger
from app.schemas.testing import SandboxExecutionReport

logger = get_logger(__name__)

_MAX_OUTPUT_CHARS = 8000
_PASSED_RE = re.compile(r"(\d+)\s+passed")
_FAILED_RE = re.compile(r"(\d+)\s+failed")
_ERROR_RE = re.compile(r"(\d+)\s+error")

_SECURITY_CONTROLS: list[str] = [
    "--network=none (network disabled)",
    "--read-only root filesystem with bounded /tmp tmpfs",
    "--cap-drop=ALL and --security-opt=no-new-privileges:true",
    "--user 65534:65534 (non-root execution)",
    "--pids-limit=64 (fork-bomb protection)",
    "Read-only workspace mount and strict CPU/memory/timeout limits",
]


class DockerSandboxRunner:
    """Executes user code and tests strictly inside an ephemeral locked-down Docker container."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def run_pytest(self, *, source_code: str, test_code: str) -> SandboxExecutionReport:
        """Run Pytest inside an isolated container; never fall back to host execution."""
        if not self._settings.sandbox_enabled:
            return SandboxExecutionReport(
                sandbox_enabled=False,
                docker_available=bool(shutil.which("docker")),
                executed=False,
                security_controls=list(_SECURITY_CONTROLS),
                notice=(
                    "Docker sandbox execution is disabled (SANDBOX_ENABLED=false). "
                    "Performed syntax and AST test-structure validation only; "
                    "untrusted code was not executed on the host."
                ),
            )

        docker_bin = shutil.which("docker")
        if not docker_bin:
            return SandboxExecutionReport(
                sandbox_enabled=True,
                docker_available=False,
                executed=False,
                security_controls=list(_SECURITY_CONTROLS),
                notice=(
                    "Docker CLI was not found on this host. "
                    "Skipped test execution safely without running untrusted code on the host."
                ),
            )

        if not self._is_image_available(docker_bin):
            return SandboxExecutionReport(
                sandbox_enabled=True,
                docker_available=False,
                executed=False,
                security_controls=list(_SECURITY_CONTROLS),
                notice=(
                    f"Docker daemon or sandbox image '{self._settings.sandbox_image}' is unavailable. "
                    "Skipped test execution safely without running untrusted code on the host."
                ),
            )

        container_name = f"code-review-sandbox-{uuid4().hex[:12]}"
        with tempfile.TemporaryDirectory(prefix="pytest_sandbox_") as tmp_dir:
            workspace = Path(tmp_dir)
            (workspace / "target_module.py").write_text(source_code, encoding="utf-8")
            (workspace / "test_target_module.py").write_text(test_code, encoding="utf-8")

            cmd = [
                docker_bin,
                "run",
                "--rm",
                "--name",
                container_name,
                "--network=none",
                f"--cpus={self._settings.sandbox_cpu_limit}",
                f"--memory={self._settings.sandbox_memory_limit}",
                f"--memory-swap={self._settings.sandbox_memory_limit}",
                "--pids-limit=64",
                "--read-only",
                "--tmpfs",
                "/tmp:rw,noexec,nosuid,size=64m",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges:true",
                "--user",
                "65534:65534",
                "-e",
                "PYTHONDONTWRITEBYTECODE=1",
                "-e",
                "HOME=/tmp",
                "-v",
                f"{workspace.resolve()}:/workspace:ro",
                "-w",
                "/workspace",
                self._settings.sandbox_image,
                "python",
                "-m",
                "pytest",
                "-q",
                "--basetemp=/tmp/pytest",
                "/workspace/test_target_module.py",
            ]

            try:
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=self._settings.sandbox_timeout_seconds,
                    check=False,
                )
            except subprocess.TimeoutExpired:
                self._kill_container(docker_bin, container_name)
                return SandboxExecutionReport(
                    sandbox_enabled=True,
                    docker_available=True,
                    executed=True,
                    timed_out=True,
                    security_controls=list(_SECURITY_CONTROLS),
                    notice=(
                        f"Sandbox test execution exceeded {self._settings.sandbox_timeout_seconds}s "
                        "and the container was terminated."
                    ),
                )
            except OSError as exc:
                logger.warning("Docker sandbox launch failed: %s", exc)
                return SandboxExecutionReport(
                    sandbox_enabled=True,
                    docker_available=False,
                    executed=False,
                    security_controls=list(_SECURITY_CONTROLS),
                    notice="Failed to invoke Docker sandbox process.",
                )

        stdout = (proc.stdout or "")[:_MAX_OUTPUT_CHARS]
        stderr = (proc.stderr or "")[:_MAX_OUTPUT_CHARS]
        passed, failed, errors = _parse_pytest_counts(stdout + "\n" + stderr)

        return SandboxExecutionReport(
            sandbox_enabled=True,
            docker_available=True,
            executed=True,
            timed_out=False,
            exit_code=proc.returncode,
            passed_count=passed,
            failed_count=failed,
            error_count=errors,
            stdout=stdout,
            stderr=stderr or None,
            security_controls=list(_SECURITY_CONTROLS),
            notice=None,
        )

    def _is_image_available(self, docker_bin: str) -> bool:
        try:
            proc = subprocess.run(
                [docker_bin, "image", "inspect", self._settings.sandbox_image],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            return proc.returncode == 0
        except (subprocess.TimeoutExpired, OSError):
            return False

    @staticmethod
    def _kill_container(docker_bin: str, container_name: str) -> None:
        try:
            subprocess.run(
                [docker_bin, "rm", "-f", container_name],
                capture_output=True,
                timeout=5,
                check=False,
            )
        except (subprocess.TimeoutExpired, OSError):
            logger.warning("Failed to force-remove timed-out container %s", container_name)


def _parse_pytest_counts(output: str) -> tuple[int, int, int]:
    passed_m = _PASSED_RE.search(output)
    failed_m = _FAILED_RE.search(output)
    error_m = _ERROR_RE.search(output)
    return (
        int(passed_m.group(1)) if passed_m else 0,
        int(failed_m.group(1)) if failed_m else 0,
        int(error_m.group(1)) if error_m else 0,
    )
