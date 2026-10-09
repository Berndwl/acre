"""Historical unreleased adaptive-runtime research package.

Imports are lazy so the canonical v1.1 Run service does not initialize the
historical persistence layer unless research code explicitly requests it.
"""

__all__ = ["V2_RUNTIME", "AdaptiveRuntime"]


def __getattr__(name):
    if name in __all__:
        from .runtime import AdaptiveRuntime, V2_RUNTIME
        return {"AdaptiveRuntime": AdaptiveRuntime, "V2_RUNTIME": V2_RUNTIME}[name]
    raise AttributeError(name)
