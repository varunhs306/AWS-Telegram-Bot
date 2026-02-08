"""
Lambda function to set Telegram bot webhook automatically.
Invoked by Terraform after API Gateway deployment.
"""
import json
import boto3
import requests
import os


def lambda_handler(event, context):
    """
    Set Telegram bot webhook URL.

    Expected event format:
    {
        "webhook_url": "https://api-gateway-url/prod/webhook",
        "bot_token_secret_name": "aws-academy-telegram-bot-token"
    }
    """
    print(f"Webhook setter invoked with event: {json.dumps(event)}")

    try:
        # Extract parameters from event
        webhook_url = event.get('webhook_url')
        bot_token_secret_name = event.get('bot_token_secret_name')

        if not webhook_url or not bot_token_secret_name:
            raise ValueError("Missing required parameters: webhook_url or bot_token_secret_name")

        print(f"Setting webhook URL: {webhook_url}")
        print(f"Retrieving bot token from: {bot_token_secret_name}")

        # Retrieve bot token from Secrets Manager
        secrets_client = boto3.client('secretsmanager')
        response = secrets_client.get_secret_value(SecretId=bot_token_secret_name)
        bot_token = response['SecretString']

        print("Bot token retrieved successfully")

        # Call Telegram setWebhook API
        telegram_api_url = f"https://api.telegram.org/bot{bot_token}/setWebhook"
        payload = {
            "url": webhook_url,
            "drop_pending_updates": False  # Keep pending messages
        }

        print(f"Calling Telegram API: {telegram_api_url}")
        telegram_response = requests.post(telegram_api_url, json=payload, timeout=10)
        telegram_response.raise_for_status()

        result = telegram_response.json()
        print(f"Telegram API response: {json.dumps(result)}")

        if result.get('ok'):
            print("✓ Webhook set successfully!")
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'success': True,
                    'message': 'Webhook set successfully',
                    'webhook_url': webhook_url,
                    'telegram_response': result
                })
            }
        else:
            error_msg = result.get('description', 'Unknown error')
            print(f"✗ Telegram API returned error: {error_msg}")
            return {
                'statusCode': 500,
                'body': json.dumps({
                    'success': False,
                    'error': error_msg,
                    'telegram_response': result
                })
            }

    except Exception as e:
        print(f"✗ Error setting webhook: {str(e)}")
        import traceback
        traceback.print_exc()

        return {
            'statusCode': 500,
            'body': json.dumps({
                'success': False,
                'error': str(e),
                'error_type': type(e).__name__
            })
        }
