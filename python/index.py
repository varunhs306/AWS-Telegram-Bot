import json
import os
import logging
import boto3
import requests
from datetime import datetime, timezone
from decimal import Decimal

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Telegram setup
TELEGRAM_TOKEN = os.environ.get("BOT_TOKEN")
TELEGRAM_API = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"

# DynamoDB setup
dynamodb = boto3.resource("dynamodb")
TABLE_NAME = os.environ.get("DDB_TABLE_NAME", "telegram-bot-user-data")
table = dynamodb.Table(TABLE_NAME)

# S3 setup
S3_BUCKET_NAME = os.environ.get("S3_BUCKET_NAME", "telegram-bot-files-storage-2025")
TELEGRAM_FILE_API = f"https://api.telegram.org/file/bot{TELEGRAM_TOKEN}"

# Initialize S3 client - uses IAM role credentials automatically
s3_client = boto3.client("s3", region_name="us-east-1")


def send_message(chat_id, text):
    """Send a message to a Telegram chat with retry logic."""
    logger.info(f"Sending message to chat_id={chat_id}: {text[:50]}...")
    
    url = f"{TELEGRAM_API}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "Markdown"
    }
    
    max_retries = 2
    for attempt in range(max_retries):
        try:
            response = requests.post(url, json=payload, timeout=5)
            response.raise_for_status()
            
            result = response.json()
            logger.info(f"Message sent successfully to chat_id={chat_id}")
            return result
            
        except requests.exceptions.Timeout as e:
            logger.warning(f"Timeout sending message on attempt {attempt + 1}/{max_retries}: {str(e)}")
            if attempt == max_retries - 1:
                logger.error("All retry attempts exhausted due to timeout")
                return {"ok": False, "error": f"Telegram API timeout after {max_retries} attempts"}
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Error sending message to chat_id={chat_id}: {str(e)}", exc_info=True)
            return {"ok": False, "error": str(e)}
    
    return {"ok": False, "error": "Failed to send message"}


# =======================================
# File Handling Functions
# =======================================

def detect_file_in_message(message):
    """
    Detect if message contains a file attachment.
    Returns tuple: (file_type, file_info) or (None, None) if no file.
    """
    # Check for photo (array of sizes, take largest)
    if "photo" in message and message["photo"]:
        photos = message["photo"]
        largest_photo = photos[-1]  # Get the largest photo (last in array)
        return ("photo", {
            "telegram_file_id": largest_photo.get("file_id"),
            "file_size": largest_photo.get("file_size", 0),
            "file_name": f"photo_{int(datetime.now(timezone.utc).timestamp() * 1000)}.jpg"
        })

    # Check for video
    if "video" in message and message["video"]:
        video = message["video"]
        return ("video", {
            "telegram_file_id": video.get("file_id"),
            "file_size": video.get("file_size", 0),
            "mime_type": video.get("mime_type", "video/mp4"),
            "file_name": video.get("file_name", f"video_{int(datetime.now(timezone.utc).timestamp() * 1000)}.mp4")
        })

    # Check for document
    if "document" in message and message["document"]:
        doc = message["document"]
        return ("document", {
            "telegram_file_id": doc.get("file_id"),
            "file_size": doc.get("file_size", 0),
            "mime_type": doc.get("mime_type", "application/octet-stream"),
            "file_name": doc.get("file_name", f"document_{int(datetime.now(timezone.utc).timestamp() * 1000)}")
        })

    return (None, None)


def download_telegram_file(telegram_file_id):
    """
    Download file from Telegram servers with retry logic.
    1. Call getFile API to get file_path
    2. Download file content from Telegram file server
    Returns: (file_bytes, file_path) or (None, None) on error
    """
    logger.info(f"Downloading file from Telegram: {telegram_file_id}")

    try:
        # Step 1: Get file path from Telegram
        get_file_url = f"{TELEGRAM_API}/getFile"
        response = requests.get(get_file_url, params={"file_id": telegram_file_id}, timeout=5)
        response.raise_for_status()

        result = response.json()
        if not result.get("ok"):
            logger.error(f"getFile API failed: {result}")
            return (None, None)

        file_path = result.get("result", {}).get("file_path")
        if not file_path:
            logger.error("No file_path in getFile response")
            return (None, None)

        # Step 2: Download the file content
        # Use longer timeout for file download (up to 30 seconds for large files)
        download_url = f"{TELEGRAM_FILE_API}/{file_path}"
        file_response = requests.get(download_url, timeout=30)
        file_response.raise_for_status()

        logger.info(f"File downloaded successfully, size: {len(file_response.content)} bytes")
        return (file_response.content, file_path)

    except requests.exceptions.Timeout as e:
        logger.error(f"Timeout downloading file from Telegram: {str(e)}")
        return (None, None)
    except requests.exceptions.RequestException as e:
        logger.error(f"Error downloading file from Telegram: {str(e)}", exc_info=True)
        return (None, None)


def upload_to_s3(file_bytes, s3_key, content_type="application/octet-stream"):
    """Upload file bytes to S3 bucket."""
    logger.info(f"Uploading to S3: {s3_key}, size: {len(file_bytes)} bytes")

    try:
        s3_client.put_object(
            Bucket=S3_BUCKET_NAME,
            Key=s3_key,
            Body=file_bytes,
            ContentType=content_type
        )
        logger.info(f"File uploaded successfully to S3: {s3_key}")
        return True
    except Exception as e:
        logger.error(f"Error uploading to S3: {str(e)}", exc_info=True)
        return False


def list_user_files_from_s3(user_id):
    """List all files for a user from S3 bucket."""
    logger.info(f"Listing files from S3 for user_id={user_id}")

    try:
        prefix = f"{user_id}/"
        response = s3_client.list_objects_v2(
            Bucket=S3_BUCKET_NAME,
            Prefix=prefix
        )

        files = []
        for obj in response.get("Contents", []):
            key = obj.get("Key", "")
            # Extract filename from key (user_id/file_type_timestamp_filename)
            filename = key.replace(prefix, "")
            files.append({
                "s3_key": key,
                "file_name": filename,
                "size": obj.get("Size", 0),
                "last_modified": obj.get("LastModified")
            })

        logger.info(f"Found {len(files)} files for user_id={user_id}")
        return files

    except Exception as e:
        logger.error(f"Error listing files from S3: {str(e)}", exc_info=True)
        return []


def generate_presigned_url(s3_key, expiration=3600):
    """Generate a presigned URL for downloading a file."""
    try:
        url = s3_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": S3_BUCKET_NAME, "Key": s3_key},
            ExpiresIn=expiration
        )
        return url
    except Exception as e:
        logger.error(f"Error generating presigned URL: {str(e)}", exc_info=True)
        return None


def handle_file_upload(chat_id, user_id, username, file_type, file_info):
    """Handle file upload from user."""
    logger.info(f"Handling file upload for user_id={user_id}, file_type={file_type}")

    # Send acknowledgment
    send_message(chat_id, f"Received your {file_type}. Uploading to storage...")

    # Download file from Telegram
    file_bytes, _ = download_telegram_file(file_info["telegram_file_id"])
    if not file_bytes:
        send_message(chat_id, "Failed to download file from Telegram. Please try again.")
        return

    # Generate S3 key
    timestamp = int(datetime.now(timezone.utc).timestamp() * 1000)
    safe_filename = file_info.get("file_name", "file").replace(" ", "_")
    s3_key = f"{user_id}/{file_type}_{timestamp}_{safe_filename}"

    # Determine content type
    content_type = file_info.get("mime_type", "application/octet-stream")
    if file_type == "photo":
        content_type = "image/jpeg"

    # Upload to S3
    if not upload_to_s3(file_bytes, s3_key, content_type):
        send_message(chat_id, "Failed to upload file to storage. Please try again.")
        return

    # Success message
    file_size_kb = file_info.get("file_size", 0) / 1024
    send_message(
        chat_id,
        f"File uploaded successfully!\n\n"
        f"Name: `{file_info.get('file_name')}`\n"
        f"Type: {file_type}\n"
        f"Size: {file_size_kb:.1f} KB\n\n"
        f"Use `/files` to see all your files."
    )


def handle_files_command(chat_id, user_id):
    """Handle /files command - list user's uploaded files from S3."""
    logger.info(f"Handling /files command for user_id={user_id}")

    files = list_user_files_from_s3(user_id)

    if not files:
        send_message(
            chat_id,
            "You haven't uploaded any files yet.\n\n"
            "Simply send me a photo, video, or document to upload it!"
        )
        return

    # Sort by last_modified (newest first) if available
    files.sort(key=lambda x: x.get("last_modified") or "", reverse=True)

    message = f"*Your Uploaded Files ({len(files)} items):*\n\n"

    for idx, file_item in enumerate(files, 1):
        file_name = file_item.get("file_name", "unknown")
        file_size_kb = file_item.get("size", 0) / 1024

        # Determine file type emoji from filename
        if file_name.startswith("photo_"):
            emoji = "photo"
        elif file_name.startswith("video_"):
            emoji = "video"
        elif file_name.startswith("document_"):
            emoji = "document"
        else:
            emoji = "file"

        emoji_icon = {"photo": "photo", "video": "video", "document": "document", "file": "file"}.get(emoji, "file")

        # Format date if available
        last_mod = file_item.get("last_modified")
        if last_mod:
            date_str = last_mod.strftime("%Y-%m-%d %H:%M")
        else:
            date_str = "Unknown"

        message += f"`{idx}.` [{emoji_icon}] *{file_name[:35]}*\n"
        message += f"    {file_size_kb:.1f}KB | {date_str}\n\n"

    message += "\nUse `/getfile <number>` to download a file."

    send_message(chat_id, message)


def handle_getfile_command(chat_id, user_id, index_str):
    """Handle /getfile command - retrieve a specific file."""
    logger.info(f"Handling /getfile command for user_id={user_id}, index={index_str}")

    if not index_str or not index_str.strip().isdigit():
        send_message(
            chat_id,
            "Please provide a valid file number!\n\n"
            "Usage: `/getfile <number>`\n\n"
            "Use `/files` to see your files with numbers."
        )
        return

    index = int(index_str.strip())

    files = list_user_files_from_s3(user_id)

    if not files:
        send_message(chat_id, "You don't have any uploaded files.")
        return

    # Sort by last_modified (newest first) to match /files order
    files.sort(key=lambda x: x.get("last_modified") or "", reverse=True)

    if index < 1 or index > len(files):
        send_message(
            chat_id,
            f"Invalid number! Please choose between 1 and {len(files)}.\n\n"
            "Use `/files` to see your files."
        )
        return

    file_item = files[index - 1]
    s3_key = file_item.get("s3_key")
    file_name = file_item.get("file_name", "file")

    # Generate presigned URL
    presigned_url = generate_presigned_url(s3_key)

    if not presigned_url:
        send_message(chat_id, "Failed to generate download link. Please try again.")
        return

    send_message(
        chat_id,
        f"*Download Link for:* `{file_name}`\n\n"
        f"[Click here to download]({presigned_url})\n\n"
        f"_Link expires in 1 hour._"
    )


def save_user_data(user_id, username, data):
    """Save user data to DynamoDB."""
    logger.info(f"Saving data for user_id={user_id}, username={username}")
    try:
        timestamp = int(datetime.now(timezone.utc).timestamp() * 1000)  # milliseconds
        item = {
            "user_id": str(user_id),
            "timestamp": timestamp,
            "username": username or "unknown",
            "data": data,
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        
        table.put_item(Item=item)
        logger.info(f"Data saved successfully for user_id={user_id}, timestamp={timestamp}")
        return True
    except Exception as e:
        logger.error(f"Error saving data for user_id={user_id}: {str(e)}", exc_info=True)
        return False


def get_user_data(user_id):
    """Retrieve all data for a specific user from DynamoDB."""
    logger.info(f"Retrieving data for user_id={user_id}")
    try:
        response = table.query(
            KeyConditionExpression="user_id = :uid",
            ExpressionAttributeValues={":uid": str(user_id)},
        )
        
        items = response.get("Items", [])
        logger.info(f"Retrieved {len(items)} items for user_id={user_id}")
        return items
    except Exception as e:
        logger.error(f"Error retrieving data for user_id={user_id}: {str(e)}", exc_info=True)
        return []


def delete_user_data(user_id, timestamp):
    """Delete a specific data entry for a user."""
    logger.info(f"Deleting data for user_id={user_id}, timestamp={timestamp}")
    try:
        table.delete_item(
            Key={
                "user_id": str(user_id),
                "timestamp": int(timestamp)
            }
        )
        logger.info(f"Data deleted successfully for user_id={user_id}, timestamp={timestamp}")
        return True
    except Exception as e:
        logger.error(f"Error deleting data for user_id={user_id}: {str(e)}", exc_info=True)
        return False


def handle_start_command(chat_id, username):
    """Handle /start command."""
    logger.info(f"Handling /start command for chat_id={chat_id}, username={username}")
    welcome_message = f"""
*Welcome to the Data Storage Bot!*

Hello @{username}! I can help you store and retrieve your data and files.

*Text Commands:*
`/save <your data>` - Save text data
`/list` - View all saved text data
`/delete <number>` - Delete a text entry

*File Commands:*
Send me any photo, video, or document to upload it
`/files` - View all uploaded files
`/getfile <number>` - Download a file

`/help` - Show this help message

Your data is private and isolated from other users!
    """
    send_message(chat_id, welcome_message)


def handle_save_command(chat_id, user_id, username, data):
    """Handle /save command."""
    logger.info(f"Handling /save command for user_id={user_id}, data length={len(data)}")
    
    if not data or data.strip() == "":
        logger.warning(f"Empty data provided by user_id={user_id}")
        send_message(chat_id, "❌ Please provide some data to save!\n\nUsage: `/save your data here`")
        return
    
    success = save_user_data(user_id, username, data.strip())
    
    if success:
        logger.info(f"Data saved successfully for user_id={user_id}")
        send_message(chat_id, f"✅ Data saved successfully!\n\n📝 *Your data:*\n`{data.strip()}`")
    else:
        logger.error(f"Failed to save data for user_id={user_id}")
        send_message(chat_id, "❌ Failed to save data. Please try again later.")


def handle_list_command(chat_id, user_id):
    """Handle /list command."""
    logger.info(f"Handling /list command for user_id={user_id}")
    
    items = get_user_data(user_id)
    
    if not items:
        logger.info(f"No data found for user_id={user_id}")
        send_message(chat_id, "📭 You don't have any saved data yet.\n\nUse `/save <data>` to store something!")
        return
    
    # Sort by timestamp (newest first)
    items.sort(key=lambda x: x.get("timestamp", 0), reverse=True)
    
    message = f"📋 *Your Saved Data ({len(items)} items):*\n\n"
    
    for idx, item in enumerate(items, 1):
        timestamp = item.get("timestamp", 0)
        data = item.get("data", "")
        created_at = item.get("created_at", "")

        # Format timestamp for display
        try:
            # Convert Decimal to int (DynamoDB returns Decimal type)
            timestamp_value = int(timestamp) if timestamp else 0
            dt = datetime.fromtimestamp(timestamp_value / 1000)
            date_str = dt.strftime("%Y-%m-%d %H:%M")
        except Exception as e:
            logger.warning(f"Failed to parse timestamp {timestamp}: {str(e)}")
            # Fallback to created_at if available
            try:
                if created_at:
                    dt = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                    date_str = dt.strftime("%Y-%m-%d %H:%M")
                else:
                    date_str = "Unknown date"
            except:
                date_str = "Unknown date"
        
        message += f"`{idx}.` *{date_str}*\n"
        message += f"   {data[:100]}{'...' if len(data) > 100 else ''}\n\n"
    
    message += f"\n💡 Use `/delete <number>` to remove an entry"
    
    logger.info(f"Sending {len(items)} items to user_id={user_id}")
    send_message(chat_id, message)


def handle_delete_command(chat_id, user_id, index_str):
    """Handle /delete command."""
    logger.info(f"Handling /delete command for user_id={user_id}, index={index_str}")
    
    if not index_str or not index_str.strip().isdigit():
        logger.warning(f"Invalid index provided by user_id={user_id}: {index_str}")
        send_message(chat_id, "❌ Please provide a valid number!\n\nUsage: `/delete <number>`\n\nUse `/list` to see your data with numbers.")
        return
    
    index = int(index_str.strip())
    
    # Get user's data
    items = get_user_data(user_id)
    
    if not items:
        logger.info(f"No data to delete for user_id={user_id}")
        send_message(chat_id, "📭 You don't have any saved data to delete.")
        return
    
    # Sort by timestamp (newest first) to match /list order
    items.sort(key=lambda x: x.get("timestamp", 0), reverse=True)
    
    if index < 1 or index > len(items):
        logger.warning(f"Index out of range for user_id={user_id}: {index}")
        send_message(chat_id, f"❌ Invalid number! Please choose between 1 and {len(items)}.\n\nUse `/list` to see your data.")
        return
    
    # Get the item to delete (index-1 because list is 0-indexed)
    item_to_delete = items[index - 1]
    timestamp = item_to_delete.get("timestamp")
    data = item_to_delete.get("data", "")
    
    success = delete_user_data(user_id, timestamp)
    
    if success:
        logger.info(f"Data deleted successfully for user_id={user_id}, index={index}")
        send_message(chat_id, f"✅ Data deleted successfully!\n\n🗑️ *Deleted:*\n`{data[:100]}`")
    else:
        logger.error(f"Failed to delete data for user_id={user_id}, index={index}")
        send_message(chat_id, "❌ Failed to delete data. Please try again later.")


def handle_message(text, chat_id, user_id, username):
    """Route messages to appropriate handlers based on command."""
    logger.info(f"Handling message from user_id={user_id}, chat_id={chat_id}, username={username}, text={text[:50]}")
    
    # Extract command and arguments
    parts = text.strip().split(maxsplit=1)
    command = parts[0].lower()
    args = parts[1] if len(parts) > 1 else ""
    
    logger.info(f"Parsed command={command}, args_length={len(args)}")
    
    # Route to appropriate handler
    if command == "/start" or command == "/help":
        handle_start_command(chat_id, username)
    elif command == "/save":
        handle_save_command(chat_id, user_id, username, args)
    elif command == "/list":
        handle_list_command(chat_id, user_id)
    elif command == "/delete":
        handle_delete_command(chat_id, user_id, args)
    elif command == "/files":
        handle_files_command(chat_id, user_id)
    elif command == "/getfile":
        handle_getfile_command(chat_id, user_id, args)
    else:
        logger.info(f"Unknown command from user_id={user_id}: {command}")
        send_message(chat_id, f"Unknown command: `{command}`\n\nUse `/help` to see available commands.")


def lambda_handler(event, context):
    """Main Lambda handler for Telegram webhook."""
    logger.info("=" * 80)
    logger.info("Lambda function invoked via webhook")
    logger.info(f"Event: {json.dumps(event)}")
    logger.info(f"Context: {context}")
    logger.info("=" * 80)
    
    try:
        # Validate environment variables
        if not TELEGRAM_TOKEN:
            logger.error("BOT_TOKEN environment variable not set")
            return {"statusCode": 500, "body": json.dumps({"error": "BOT_TOKEN not configured"})}
        
        logger.info(f"Using DynamoDB table: {TABLE_NAME}")
        logger.info(f"Using S3 bucket: {S3_BUCKET_NAME}")
        
        # Parse webhook payload from API Gateway
        body = event.get('body', '{}')
        if isinstance(body, str):
            webhook_data = json.loads(body)
        else:
            webhook_data = body
        
        logger.info(f"Webhook data: {json.dumps(webhook_data)}")
        
        # Extract message from webhook payload
        message = webhook_data.get("message")
        if not message:
            logger.warning("Webhook does not contain a message")
            return {
                "statusCode": 200,
                "body": json.dumps({"message": "Not a message update"})
            }
        
        # Extract message details
        chat_id = message.get("chat", {}).get("id")
        user_id = message.get("from", {}).get("id")
        username = message.get("from", {}).get("username", "")
        text = message.get("text", "")
        
        logger.info(f"Message details - chat_id={chat_id}, user_id={user_id}, username={username}")
        logger.info(f"Message text: {text}")

        if not chat_id:
            logger.warning("Message missing chat_id")
            return {
                "statusCode": 200,
                "body": json.dumps({"message": "Invalid message format"})
            }

        # Check for file attachments first
        file_type, file_info = detect_file_in_message(message)

        if file_type and file_info:
            # Handle file upload
            logger.info(f"Detected file upload: {file_type}")
            handle_file_upload(chat_id, user_id, username, file_type, file_info)
            return {
                "statusCode": 200,
                "body": json.dumps({
                    "message": "File processed",
                    "file_type": file_type
                })
            }

        # Handle text messages/commands
        if text:
            handle_message(text, chat_id, user_id, username)
            logger.info("Message processed successfully")
            logger.info("=" * 80)
            return {
                "statusCode": 200,
                "body": json.dumps({
                    "message": "Message processed successfully",
                    "user_id": user_id,
                    "command": text.split()[0] if text else ""
                })
            }

        # Message has neither text nor file
        send_message(chat_id, "I can only process text commands or file uploads (photos, videos, documents).")
        return {
            "statusCode": 200,
            "body": json.dumps({"message": "Unsupported message type"})
        }
        
    except Exception as e:
        logger.error(f"Unexpected error in lambda_handler: {str(e)}", exc_info=True)
        
        
        return {
            "statusCode": 500,
            "body": json.dumps({
                "error": "Internal server error",
                "details": str(e)
            })
        }