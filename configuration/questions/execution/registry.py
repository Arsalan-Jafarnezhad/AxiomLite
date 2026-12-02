from django.conf import settings

from questions.exceptions import UnsupportedEvaluator

_REGISTRY = {}


def register(name, *, backend):
    """Register an evaluator implementation for one execution backend."""

    def decorator(cls):
        _REGISTRY[(backend, name)] = cls
        return cls

    return decorator


def get_executor(name, backend=None):
    """Resolve an evaluator using the configured execution backend."""
    selected_backend = backend or settings.QUESTIONS_EXECUTION_BACKEND

    try:
        executor_class = _REGISTRY[(selected_backend, name)]
    except KeyError as exc:
        raise UnsupportedEvaluator(
            f"No evaluator '{name}' is registered for the "
            f"'{selected_backend}' execution backend."
        ) from exc

    return executor_class()


def registered_evaluators(backend=None):
    """Return evaluator names registered for a backend."""
    return tuple(
        name
        for registered_backend, name in _REGISTRY
        if backend is None or registered_backend == backend
    )
