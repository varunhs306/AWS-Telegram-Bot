import logging
import json
from pythonjsonlogger import jsonlogger
from datetime import datetime, timezone


class CustomJsonFormatter(jsonlogger.JsonFormatter):
    """Custom JSON formatter with consistent field structure for AWS Lambda"""

    def add_fields(self, log_record, record, message_dict):
        super().add_fields(log_record, record, message_dict)

        # Add consistent timestamp in ISO format
        log_record['timestamp'] = datetime.now(timezone.utc).isoformat()

        # Add level as uppercase string
        log_record['level'] = record.levelname

        # Add AWS Lambda context if available
        if hasattr(record, 'aws_request_id'):
            log_record['aws_request_id'] = record.aws_request_id
        if hasattr(record, 'function_name'):
            log_record['function_name'] = record.function_name
        if hasattr(record, 'function_version'):
            log_record['function_version'] = record.function_version

        # Ensure message field exists
        if 'message' not in log_record:
            log_record['message'] = record.getMessage()


def setup_logger():
    """Initialize structured JSON logger for Lambda function"""
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)

    # Remove existing handlers
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)

    # Add JSON handler
    handler = logging.StreamHandler()
    formatter = CustomJsonFormatter('%(timestamp)s %(level)s %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    return logger
