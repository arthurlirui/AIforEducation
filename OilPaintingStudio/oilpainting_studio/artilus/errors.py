"""Internal Artilus failures mapped to explicit HTTP responses by the router."""


class ArtilusConfigurationError(RuntimeError):
    """A required local service or asset was not configured."""


class ArtilusProviderError(RuntimeError):
    """A live provider failed or returned content that failed validation."""


class ImageValidationError(ValueError):
    """User-supplied image bytes failed a safety or format check."""
