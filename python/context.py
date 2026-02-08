import logging
import traceback


class RequestContext:
    """Thread-safe storage for request-level context information"""
    _context = {}

    @classmethod
    def set(cls, key, value):
        """Set a context value"""
        cls._context[key] = value

    @classmethod
    def get(cls, key, default=None):
        """Get a context value"""
        return cls._context.get(key, default)

    @classmethod
    def clear(cls):
        """Clear all context"""
        cls._context.clear()

    @classmethod
    def get_all(cls):
        """Get all context as a dictionary"""
        return cls._context.copy()


def log_with_context(level, message, **extra):
    """
    Log message with automatic context injection from RequestContext

    Args:
        level: Logging level (logging.INFO, logging.ERROR, etc.)
        message: Human-readable log message
        **extra: Additional fields to include in the log
    """
    logger = logging.getLogger()
    context = RequestContext.get_all()
    context.update(extra)

    # Add stack trace for errors automatically
    if level >= logging.ERROR and 'stack_trace' not in context:
        context['stack_trace'] = traceback.format_exc()

    # Log with extra fields
    logger.log(level, message, extra=context)
