# IAM Permissions Required

Since this project uses AWS Academy's pre-existing **LabRole**, ensure it has the following permissions for the new features to work properly.

## Required Permissions

### 1. AWS Secrets Manager Permissions

The Lambda function needs to retrieve secrets at runtime:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "secretsmanager:GetSecretValue",
        "secretsmanager:DescribeSecret"
      ],
      "Resource": [
        "arn:aws:secretsmanager:*:*:secret:*-telegram-bot-token-*",
        "arn:aws:secretsmanager:*:*:secret:*-virustotal-api-key-*"
      ]
    }
  ]
}
```

### 2. KMS Decrypt Permissions

Secrets Manager uses AWS KMS for encryption. The Lambda needs decrypt permissions:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "kms:Decrypt",
      "Resource": "*",
      "Condition": {
        "StringEquals": {
          "kms:ViaService": "secretsmanager.*.amazonaws.com"
        }
      }
    }
  ]
}
```

### 3. Existing Permissions (Already Required)

The LabRole should already have:
- **S3**: `s3:GetObject`, `s3:PutObject`, `s3:ListBucket` for file storage
- **DynamoDB**: `dynamodb:PutItem`, `dynamodb:Query`, `dynamodb:DeleteItem` for user data
- **CloudWatch Logs**: `logs:CreateLogGroup`, `logs:CreateLogStream`, `logs:PutLogEvents` for logging

## Verification

To verify LabRole has the required permissions:

```bash
# Check LabRole permissions
aws iam get-role --role-name LabRole
aws iam list-attached-role-policies --role-name LabRole
aws iam list-role-policies --role-name LabRole
```

## AWS Academy Limitations

⚠️ **Note**: AWS Academy accounts may have restrictions on IAM policy modifications. If you encounter permission errors:

1. Check CloudWatch Logs for the Lambda function to see specific denied actions
2. Contact your AWS Academy instructor if Secrets Manager permissions are missing
3. As a temporary workaround (NOT RECOMMENDED FOR PRODUCTION), you can keep using environment variables, but this is less secure

## Security Benefits of Secrets Manager

✅ **Encryption at rest** - Secrets encrypted with AWS KMS  
✅ **Audit logging** - CloudTrail tracks all secret access  
✅ **Rotation support** - Automated secret rotation (can be enabled later)  
✅ **No plaintext in Lambda console** - Secrets not visible in environment variables  
✅ **Fine-grained access control** - IAM policies control who can access secrets
