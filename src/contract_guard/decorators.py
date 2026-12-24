"""Runtime requires/ensures contract decorators (fail-closed, stdlib-only)."""
from __future__ import annotations

import functools
import inspect
from typing import Any, Callable, TypeVar

F = TypeVar("F", bound=Callable[..., Any])

_REGISTRY: list[dict[str, Any]] = []


class ContractViolation(AssertionError):
    """Raised fail-closed when a requires or ensures invariant fails."""


def _invoke_predicate(pred: Callable[..., Any], fn: Callable[..., Any], args: tuple[Any, ...], kwargs: dict[str, Any]) -> bool:
    """Call a requires predicate with either (*args, **kwargs) or bound arguments."""
    try:
        return bool(pred(*args, **kwargs))
    except TypeError as exc:
        # Allow predicates that only accept a subset or single arg signature mismatch to fail loudly
        raise ContractViolation(f"requires predicate invocation error for {fn.__qualname__}: {exc}") from exc


def contract(
    requires: Callable[..., bool] | None = None,
    ensures: Callable[[Any], bool] | None = None,
    *,
    label: str = "",
) -> Callable[[F], F]:
    """Rattle-inspired runtime requires/ensures decorator.

    Never weakens silently: raises ContractViolation if either precondition
    (`requires`) or postcondition (`ensures`) evaluates to False.
    """
    if requires is None and ensures is None:
        raise ValueError("@contract requires at least one of `requires=` or `ensures=`")

    def decorator(fn: F) -> F:
        name = label or fn.__qualname__
        meta = {
            "name": name,
            "module": fn.__module__,
            "has_requires": requires is not None,
            "has_ensures": ensures is not None,
            "signature": str(inspect.signature(fn)),
        }
        _REGISTRY.append(meta)

        @functools.wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            if requires is not None and not _invoke_predicate(requires, fn, args, kwargs):
                raise ContractViolation(
                    f"[{name}] requires-contract failed for args={args!r} kwargs={kwargs!r}"
                )
            result = fn(*args, **kwargs)
            if ensures is not None and not bool(ensures(result)):
                raise ContractViolation(
                    f"[{name}] ensures-contract failed for result={result!r}"
                )
            return result

        setattr(wrapper, "__contract_meta__", meta)
        return wrapper  # type: ignore[return-value]

    return decorator


def registered_contracts() -> list[dict[str, Any]]:
    """Return a shallow copy of runtime-registered contracts in this process."""
    return list(_REGISTRY)
