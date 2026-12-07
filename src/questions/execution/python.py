import base64
import subprocess
import time
import uuid

from django.conf import settings

from questions.constants import TestResultStatus
from questions.execution.base import ExecutionReport, ExecutionTest
from questions.execution.registry import register
from questions.utils import compare_outputs


@register("auto", backend="docker")
@register("python_stdio_local", backend="docker")
@register("python_stdio", backend="docker")
class PythonDockerExecutor:
    """Docker-backed Python STDIO evaluator for non-development environments."""

    def __init__(self):
        self.image = settings.QUESTIONS_PYTHON_IMAGE

    def execute(self, submission, tests):
        # One container per submission avoids paying container startup cost
        # once for every individual test case.
        container_name = f"submission-{submission.pk}-{uuid.uuid4().hex[:12]}"

        if not self._start_container(submission.code, container_name):
            return ExecutionReport(
                False,
                len(tests),
                0,
                len(tests),
                [],
                error_type="setup_error",
                error_message="Failed to start the sandbox container. Check that the local image exists.",
            )

        try:
            results = [
                self._run_test(container_name, test)
                for test in tests
            ]
        finally:
            self._stop_container(container_name)

        passed_count = sum(result.passed for result in results)
        return ExecutionReport(
            True,
            len(results),
            passed_count,
            len(results) - passed_count,
            results,
        )

    def _start_container(self, code, container_name):
        code_b64 = base64.b64encode(code.encode("utf-8")).decode("ascii")
        command = [
            "docker",
            "run",
            "--pull=never",
            "--rm",
            "--init",
            "-d",
            "--name",
            container_name,
            "--network",
            "none",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,nodev,size=16m",
            "--cpus",
            str(settings.QUESTIONS_MAX_EXECUTION_CPU),
            "--memory",
            str(settings.QUESTIONS_MAX_EXECUTION_MEMORY),
            "--pids-limit",
            str(settings.QUESTIONS_MAX_PROCESSES),
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--user",
            "65534:65534",
            "-e",
            f"SUBMISSION_CODE_B64={code_b64}",
            self.image,
        ]

        startup_timeout = float(
            getattr(settings, "QUESTIONS_CONTAINER_STARTUP_TIMEOUT_SECONDS", 15.0)
        )
        try:
            process = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=startup_timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            self._stop_container(container_name)
            return False

        return process.returncode == 0

    def _stop_container(self, container_name):
        try:
            subprocess.run(
                ["docker", "rm", "-f", container_name],
                capture_output=True,
                text=True,
                check=False,
                timeout=5,
            )
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass

    def _run_test(self, container_name, test):
        started = time.monotonic()
        timeout = float(test.timeout)
        exec_overhead = float(
            getattr(settings, "QUESTIONS_DOCKER_EXEC_OVERHEAD_SECONDS", 2.0)
        )
        output_limit = int(settings.QUESTIONS_MAX_OUTPUT_SIZE)

        command = [
            "docker",
            "exec",
            "-i",
            container_name,
            "timeout",
            "--kill-after=1s",
            f"{timeout}s",
            "python",
            "/tmp/submission.py",
        ]

        try:
            process = subprocess.run(
                command,
                input="\n".join(str(value) for value in test.inputs),
                text=True,
                capture_output=True,
                timeout=timeout + exec_overhead,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return self._timeout_result(test, started)

        actual_output = process.stdout or ""
        error_output = process.stderr or ""
        if process.returncode in {124, 137}:
            return self._timeout_result(test, started)

        output_exceeded = (
            len(actual_output.encode("utf-8")) > output_limit
            or len(error_output.encode("utf-8")) > output_limit
        )
        if output_exceeded:
            return ExecutionTest(
                test.pk,
                test.order,
                TestResultStatus.OUTPUT_LIMIT_EXCEEDED,
                False,
                test.inputs,
                test.expected_outputs,
                actual_output[:output_limit],
                time.monotonic() - started,
                "output_limit_exceeded",
                "Output limit exceeded.",
            )

        if process.returncode != 0:
            return ExecutionTest(
                test.pk,
                test.order,
                TestResultStatus.ERROR,
                False,
                test.inputs,
                test.expected_outputs,
                actual_output,
                time.monotonic() - started,
                "runtime_error",
                error_output.strip()[:output_limit]
                or "Program exited with an error.",
            )

        passed = compare_outputs(
            test.expected_outputs,
            actual_output.splitlines(),
            test.comparison_mode,
        )
        return ExecutionTest(
            test.pk,
            test.order,
            TestResultStatus.PASSED if passed else TestResultStatus.FAILED,
            passed,
            test.inputs,
            test.expected_outputs,
            actual_output,
            time.monotonic() - started,
        )

    @staticmethod
    def _timeout_result(test, started):
        return ExecutionTest(
            test.pk,
            test.order,
            TestResultStatus.TIMEOUT,
            False,
            test.inputs,
            test.expected_outputs,
            execution_time=time.monotonic() - started,
            error_type="timeout",
            error_message="Execution timed out.",
        )
