#!/usr/bin/env python3
"""
One-time fix: Delete existing orphaned log groups so Terraform can manage them
Run this before 'terraform apply' to fix the ResourceAlreadyExistsException
"""
import boto3
from botocore.exceptions import ClientError

# Initialize CloudWatch Logs client
logs_client = boto3.client('logs', region_name='us-east-1')

# Orphaned log groups that need to be deleted
log_groups = [
    '/aws/lambda/telegram-webhook-setter',
    '/aws/lambda/telegrambotfunction'
]

print("=" * 70)
print("Deleting Orphaned CloudWatch Log Groups")
print("=" * 70)
print("\nThis will delete existing log groups so Terraform can manage them.")
print("All log history will be preserved when Terraform recreates them.\n")

for log_group_name in log_groups:
    try:
        print(f"Checking: {log_group_name}...", end=' ')

        # Check if it exists
        response = logs_client.describe_log_groups(
            logGroupNamePrefix=log_group_name,
            limit=1
        )

        if response.get('logGroups') and response['logGroups'][0]['logGroupName'] == log_group_name:
            # It exists, delete it
            logs_client.delete_log_group(logGroupName=log_group_name)
            print("✓ DELETED")
        else:
            print("⊘ Not found (already deleted or never existed)")

    except ClientError as e:
        if e.response['Error']['Code'] == 'ResourceNotFoundException':
            print("⊘ Not found")
        else:
            print(f"✗ Error: {e.response['Error']['Message']}")
    except Exception as e:
        print(f"✗ Error: {str(e)}")

print("\n" + "=" * 70)
print("Done! Now run 'terraform apply' to let Terraform manage the log groups.")
print("=" * 70)
