from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from questions.constants import TestResultStatus
from questions.execution.local import LocalPythonExecutor
from questions.execution.python import PythonDockerExecutor
from questions.execution.registry import get_executor


class ExecutionBackendTests(SimpleTestCase):
    @override_settings(QUESTIONS_EXECUTION_BACKEND="local")
    def test_registry_selects_local_backend(self):
        self.assertIsInstance(
            get_executor("python_stdio"),
            LocalPythonExecutor,
        )

    @override_settings(QUESTIONS_EXECUTION_BACKEND="docker")
    def test_registry_selects_docker_backend(self):
        self.assertIsInstance(
            get_executor("python_stdio"),
            PythonDockerExecutor,
        )

    def test_local_executor_uses_current_python_and_checks_output(self):
        submission = SimpleNamespace(code="print(input())")
        test = SimpleNamespace(
            pk=1,
            order=1,
            inputs=["axiom"],
            expected_outputs=["axiom"],
            comparison_mode="exact",
            timeout=2,
        )

        report = LocalPythonExecutor().execute(submission, [test])

        self.assertTrue(report.success)
        self.assertEqual(report.passed_tests, 1)
        self.assertEqual(report.tests[0].status, TestResultStatus.PASSED)

    @override_settings(
        QUESTIONS_PYTHON_IMAGE="questions-python:3.15.2",
        QUESTIONS_MAX_EXECUTION_CPU=1,
        QUESTIONS_MAX_EXECUTION_MEMORY="128m",
        QUESTIONS_MAX_PROCESSES=32,
        QUESTIONS_CONTAINER_STARTUP_TIMEOUT_SECONDS=5,
    )
    @patch("questions.execution.python.subprocess.run")
    def test_docker_backend_never_pulls_and_disables_network(self, run):
        run.return_value = SimpleNamespace(returncode=0, stdout="", stderr="")
        executor = PythonDockerExecutor()

        self.assertTrue(executor._start_container("print(1)", "questions-test"))

        command = run.call_args.args[0]
        self.assertIn("--pull=never", command)
        self.assertEqual(command[command.index("--network") + 1], "none")
        self.assertEqual(command[-1], "questions-python:3.15.2")
