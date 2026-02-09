#!/usr/bin/env python3
"""
Delete orphaned CloudWatch log groups that were created outside of Terraform
"""

import boto3
from botocore.exceptions import ClientError

# Initialize CloudWatch Logs client
logs_client = boto3.client('logs', region_name='us-east-1')

# Orphaned log groups to delete
log_groups_to_delete = [
    '/aws/lambda/telegram-webhook-setter',
    '/aws/lambda/telegrambotfunction'
]

print("Deleting orphaned CloudWatch log groups...")
print("=" * 60)

for log_group_name in log_groups_to_delete:
    try:
        print(f"Deleting: {log_group_name}... ", end='')
        logs_client.delete_log_group(logGroupName=log_group_name)
        print("✓ Deleted")
    except ClientError as e:
        if e.response['Error']['Code'] == 'ResourceNotFoundException':
            print("⊘ Not found (already deleted)")
        else:
            print(f"✗ Error: {e.response['Error']['Message']}")
    except Exception as e:
        print(f"✗ Error: {str(e)}")

print("=" * 60)
print("Done! Now you can run 'terraform apply' to create them properly.")
