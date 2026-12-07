import subprocess
import sys
import tempfile
import time
from pathlib import Path

from django.conf import settings

from questions.constants import TestResultStatus
from questions.execution.base import ExecutionReport, ExecutionTest
from questions.execution.registry import register
from questions.utils import compare_outputs


@register("python_stdio_local", backend="local")
@register("auto", backend="local")
@register("python_stdio", backend="local")
class LocalPythonExecutor:
    """Development-only executor using the active Django Python interpreter."""

    def execute(self, submission, tests):
        results = []
        output_limit = int(settings.QUESTIONS_MAX_OUTPUT_SIZE)

        for test in tests:
            started = time.monotonic()

            with tempfile.TemporaryDirectory(prefix="questions-local-") as temp_dir:
                code_path = Path(temp_dir) / "submission.py"
                code_path.write_text(submission.code, encoding="utf-8")

                try:
                    process = subprocess.run(
                        [sys.executable, str(code_path)],
                        input="\n".join(str(value) for value in test.inputs),
                        text=True,
                        capture_output=True,
                        timeout=float(test.timeout),
                        check=False,
                    )
                except subprocess.TimeoutExpired:
                    results.append(
                        ExecutionTest(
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
                    )
                    continue

            actual_output = process.stdout or ""
            error_output = process.stderr or ""
            output_exceeded = (
                len(actual_output.encode("utf-8")) > output_limit
                or len(error_output.encode("utf-8")) > output_limit
            )

            if output_exceeded:
                results.append(
                    ExecutionTest(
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
                )
                continue

            if process.returncode != 0:
                results.append(
                    ExecutionTest(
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
                )
                continue

            passed = compare_outputs(
                test.expected_outputs,
                actual_output.splitlines(),
                test.comparison_mode,
            )
            results.append(
                ExecutionTest(
                    test.pk,
                    test.order,
                    TestResultStatus.PASSED if passed else TestResultStatus.FAILED,
                    passed,
                    test.inputs,
                    test.expected_outputs,
                    actual_output,
                    time.monotonic() - started,
                )
            )

        passed_count = sum(result.passed for result in results)
        return ExecutionReport(
            True,
            len(results),
            passed_count,
            len(results) - passed_count,
            results,
        )
