#!/usr/bin/env python3
"""
Cleanup script to delete orphaned CloudWatch log groups
This runs during terraform destroy to clean up auto-created resources
"""
import sys
import boto3
from botocore.exceptions import ClientError

def delete_log_group(log_group_name, region='us-east-1'):
    """Delete a CloudWatch log group if it exists"""
    try:
        logs_client = boto3.client('logs', region_name=region)
        logs_client.delete_log_group(logGroupName=log_group_name)
        print(f"Successfully deleted log group: {log_group_name}")
        return True
    except ClientError as e:
        if e.response['Error']['Code'] == 'ResourceNotFoundException':
            print(f"Log group not found (already deleted): {log_group_name}")
            return True
        else:
            print(f"Error deleting log group {log_group_name}: {e.response['Error']['Message']}")
            return False
    except Exception as e:
        print(f"Unexpected error: {str(e)}")
        return False

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: cleanup.py <log_group_name>")
        sys.exit(1)

    log_group_name = sys.argv[1]
    success = delete_log_group(log_group_name)
    sys.exit(0 if success else 1)
