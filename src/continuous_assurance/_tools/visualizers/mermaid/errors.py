"""Feature-local errors for Mermaid rendering and SVG adaptation."""


class MermaidRenderError(ValueError):
    """Raised when Mermaid cannot produce a trustworthy review SVG."""
