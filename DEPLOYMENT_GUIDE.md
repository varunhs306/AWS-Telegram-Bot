# Next Steps - VirusTotal Scanner Deployment

## ✅ Implementation Complete!

All code changes have been successfully implemented:
- ✅ Secrets Manager module created
- ✅ Terraform configuration updated
- ✅ Python Lambda code updated with Secrets Manager integration
- ✅ VirusTotal scanning functions added
- ✅ `/scan` command implemented

---

## 📋 Manual Steps Required

### Step 1: Add VirusTotal API Key

1. Get your free VirusTotal API key from: https://www.virustotal.com/gui/join-us
2. Add to `terraform.tfvars`:

```hcl
virustotal_api_key = "YOUR_VIRUSTOTAL_API_KEY_HERE"
```

### Step 2: Initialize New Terraform Module

```powershell
terraform init
```

This will download providers for the new `secrets` module.

### Step 3: Review Changes

```powershell
terraform plan
```

Expected new resources:
- 2 AWS Secrets Manager secrets
- 2 secret versions
- Updated Lambda configuration

### Step 4: Deploy

```powershell
terraform apply
```

Or with auto-approve:
```powershell
terraform apply --auto-approve
```

### Step 5: Test the Bot

In Telegram:

1. **Test Secrets Manager Integration**:
   ```
   /start
   ```
   If bot responds, secrets are working!

2. **Upload a test file**:
   - Send any photo, document, or video

3. **List files**:
   ```
   /files
   ```

4. **Scan a file**:
   ```
   /scan 1
   ```
   Wait up to 30 seconds for results

5. **Test with EICAR** (optional):
   - Download EICAR test file: https://www.eicar.org/download-anti-malware-testfile/
   - Upload to bot
   - Run `/scan` - should detect as malicious

---

## 🔍 Verification

### Check Secrets in AWS Console

```powershell
aws secretsmanager list-secrets
```

Expected output:
- `aws-academy-telegram-bot-token`
- `aws-academy-virustotal-api-key`

### Check Lambda Environment Variables

Lambda should now have:
- `SECRET_TELEGRAM_BOT_TOKEN` = secret name (not plaintext token)
- `SECRET_VIRUSTOTAL_API_KEY` = secret name (not plaintext key)
- `DDB_TABLE_NAME`
- `S3_BUCKET_NAME`

### Check CloudWatch Logs

If errors occur:
```powershell
aws logs tail /aws/lambda/telegrambotfunction --follow
```

---

## ⚠️ Important Notes

### IAM Permissions

Check [IAM_REQUIREMENTS.md](IAM_REQUIREMENTS.md) for required permissions.

If you get `AccessDeniedException` errors, LabRole may be missing:
- `secretsmanager:GetSecretValue`
- `kms:Decrypt`

### Cost Considerations

- **Secrets Manager**: $0.40/secret/month = **$0.80/month** for 2 secrets
- **API Calls**: $0.05 per 10,000 calls (negligible)
- **VirusTotal**: Free tier = 4 requests/minute, 500/day

### Rate Limits

VirusTotal free tier:
- 4 requests per minute
- 500 requests per day

For production use, consider adding rate limiting in DynamoDB.

---

## 🎯 New Bot Commands

Updated commands list:

```
/start or /help - Show help message
/save <text>    - Save text data
/list           - View saved text
/delete <num>   - Delete text entry
/files          - List uploaded files
/getfile <num>  - Download a file
/scan <num>     - 🆕 Scan file for viruses
```

---

## 🐛 Troubleshooting

### Error: "Error retrieving secret"
- Check LabRole has `secretsmanager:GetSecretValue` permission
- Verify secrets exist: `aws secretsmanager list-secrets`

### Error: "Access Denied (KMS)"
- LabRole needs `kms:Decrypt` permission
- See [IAM_REQUIREMENTS.md](IAM_REQUIREMENTS.md)

### Error: "VirusTotal API error: 401"
- Invalid API key in `terraform.tfvars`
- Get new key from https://www.virustotal.com/

### Error: "File too large"
- VirusTotal free tier limit: 32MB
- Premium account needed for larger files

### Scan takes too long
- Normal - VirusTotal can take 20-30 seconds
- Lambda timeout increased to 60 seconds to accommodate this

---

## 📊 Monitor Usage

Track VirusTotal API usage:
- Free tier: 500 requests/day
- Check usage at: https://www.virustotal.com/gui/user/YOUR_USERNAME/apikey

---

Good luck! 🚀
