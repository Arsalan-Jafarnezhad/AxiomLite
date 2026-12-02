import logging

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from questions.constants import EvaluationType, SubmissionStatus
from questions.execution.registry import get_executor
from questions.models import Submission, TestResult
from questions.services.scoring import automatic_score

logger = logging.getLogger(__name__)


def evaluate_submission(submission_id):
    submission = Submission.objects.select_related(
        "question",
        "language",
    ).get(pk=submission_id)

    if submission.status != SubmissionStatus.PENDING:
        return submission

    if submission.question.evaluation_type == EvaluationType.MANUAL:
        return submission

    tests = list(
        submission.question.test_cases.filter(is_active=True).order_by("order", "id")
    )
    if not tests:
        return _fail(
            submission,
            "configuration_error",
            "No active tests are configured.",
        )

    # Claim the pending submission atomically. Duplicate Celery deliveries
    # must not execute the same untrusted program concurrently.
    claimed = Submission.objects.filter(
        pk=submission.pk,
        status=SubmissionStatus.PENDING,
    ).update(
        status=SubmissionStatus.RUNNING,
        started_at=timezone.now(),
    )
    if not claimed:
        submission.refresh_from_db()
        return submission

    submission.refresh_from_db()

    try:
        executor = get_executor(
            submission.question.evaluator,
            backend=settings.QUESTIONS_EXECUTION_BACKEND,
        )
        report = executor.execute(submission, tests)

        if not report.success:
            return _fail(
                submission,
                report.error_type or "execution_setup_error",
                report.error_message or "The execution backend could not start.",
            )

        with transaction.atomic():
            submission.test_results.all().delete()
            TestResult.objects.bulk_create(
                [
                    TestResult(
                        submission=submission,
                        test_case_id=result.test_case_id,
                        test_order=result.test_order,
                        status=result.status,
                        passed=result.passed,
                        input_snapshot=result.input_snapshot,
                        expected_output_snapshot=result.expected_output_snapshot,
                        actual_output=result.actual_output,
                        error_type=result.error_type,
                        error_message=result.error_message,
                        execution_time=result.execution_time,
                    )
                    for result in report.tests
                ]
            )

            submission.total_tests_count = report.total_tests
            submission.passed_tests_count = report.passed_tests
            submission.failed_tests_count = report.failed_tests
            submission.automatic_score = automatic_score(
                report.passed_tests,
                report.total_tests,
            )
            submission.final_score = (
                submission.automatic_score
                if submission.question.evaluation_type == EvaluationType.AUTOMATIC
                else None
            )
            submission.status = SubmissionStatus.COMPLETED
            submission.finished_at = timezone.now()
            submission.execution_time = sum(
                (result.execution_time or 0)
                for result in report.tests
            )
            submission.save(
                update_fields=[
                    "total_tests_count",
                    "passed_tests_count",
                    "failed_tests_count",
                    "automatic_score",
                    "final_score",
                    "status",
                    "finished_at",
                    "execution_time",
                    "updated_at",
                ]
            )

        return submission
    except Exception:
        logger.exception(
            "Submission evaluation failed (submission_id=%s).",
            submission.pk,
        )
        # Do not expose Docker daemon errors, host paths, or internal details
        # to the user through the submission API.
        return _fail(
            submission,
            "worker_failure",
            "The evaluation worker could not complete this submission.",
        )


def _fail(submission, error_type, message):
    Submission.objects.filter(pk=submission.pk).update(
        status=SubmissionStatus.FAILED,
        error_type=error_type,
        error_message=message,
        finished_at=timezone.now(),
    )
    return Submission.objects.get(pk=submission.pk)
