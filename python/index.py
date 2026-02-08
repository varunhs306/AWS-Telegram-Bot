import json
import os
import logging
import boto3
import requests
import time
from datetime import datetime, timezone
from decimal import Decimal
from botocore.exceptions import ClientError
from logger_config import setup_logger
from context import RequestContext, log_with_context

# Configure structured JSON logging
logger = setup_logger()

# Initialize AWS clients
secrets_client = boto3.client('secretsmanager')
s3_client = boto3.client("s3", region_name="us-east-1")
dynamodb = boto3.resource("dynamodb")  # type: ignore[attr-defined]

# Cache for secrets (loaded once per Lambda container lifecycle)
_secrets_cache = {}

def get_secret(secret_name):
    """Retrieve secret from AWS Secrets Manager with caching"""
    if secret_name in _secrets_cache:
        return _secrets_cache[secret_name]

    try:
        response = secrets_client.get_secret_value(SecretId=secret_name)
        secret_value = response['SecretString']
        _secrets_cache[secret_name] = secret_value
        log_with_context(
            logging.INFO,
            "Secret retrieved from Secrets Manager",
            action="get_secret",
            secret_name=secret_name,
            outcome="success",
            cached=False
        )
        return secret_value
    except ClientError as e:
        log_with_context(
            logging.ERROR,
            "Failed to retrieve secret",
            action="get_secret",
            secret_name=secret_name,
            outcome="error",
            error_type=type(e).__name__,
            error_message=str(e)
        )
        raise

# Load secrets from environment variable names
SECRET_TELEGRAM_BOT_TOKEN_NAME = os.environ.get("SECRET_TELEGRAM_BOT_TOKEN")
SECRET_VIRUSTOTAL_API_KEY_NAME = os.environ.get("SECRET_VIRUSTOTAL_API_KEY")

# Retrieve actual secrets
TELEGRAM_TOKEN = get_secret(SECRET_TELEGRAM_BOT_TOKEN_NAME)
VIRUSTOTAL_API_KEY = get_secret(SECRET_VIRUSTOTAL_API_KEY_NAME)

# Telegram setup
TELEGRAM_API = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"
TELEGRAM_FILE_API = f"https://api.telegram.org/file/bot{TELEGRAM_TOKEN}"
VIRUSTOTAL_API = "https://www.virustotal.com/api/v3"

# DynamoDB setup
TABLE_NAME = os.environ.get("DDB_TABLE_NAME", "telegram-bot-user-data")
table = dynamodb.Table(TABLE_NAME)  # type: ignore[attr-defined]

# S3 setup
S3_BUCKET_NAME = os.environ.get("S3_BUCKET_NAME", "telegram-bot-files-storage-2025")


def send_message(chat_id, text, reply_markup=None):
    """Send a message to a Telegram chat with retry logic and optional inline keyboard."""
    log_with_context(
        logging.INFO,
        "Sending Telegram message",
        action="send_telegram_message",
        chat_id=str(chat_id),
        message_length=len(text),
        has_reply_markup=reply_markup is not None
    )

    url = f"{TELEGRAM_API}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "Markdown"
    }

    if reply_markup:
        payload["reply_markup"] = reply_markup

    max_retries = 2
    for attempt in range(max_retries):
        try:
            response = requests.post(url, json=payload, timeout=5)

            # Check for errors before raising
            if not response.ok:
                error_data = response.json()
                error_msg = error_data.get("description", "Unknown error")
                log_with_context(
                    logging.ERROR,
                    "Telegram API error",
                    action="send_telegram_message",
                    outcome="error",
                    chat_id=str(chat_id),
                    telegram_error=error_msg,
                    http_status=response.status_code
                )

                # Try without markdown if parse error
                if "can't parse" in error_msg.lower() or "parse_mode" in error_msg.lower():
                    log_with_context(
                        logging.WARNING,
                        "Retrying without Markdown parse mode",
                        action="send_telegram_message",
                        chat_id=str(chat_id),
                        retry_without_markdown=True
                    )
                    payload["parse_mode"] = None
                    response = requests.post(url, json=payload, timeout=5)
                    if response.ok:
                        return response.json()

                return {"ok": False, "error": error_msg}

            result = response.json()
            log_with_context(
                logging.INFO,
                "Message sent successfully",
                action="send_telegram_message",
                outcome="success",
                chat_id=str(chat_id)
            )
            return result

        except requests.exceptions.Timeout as e:
            log_with_context(
                logging.WARNING,
                "Timeout sending message",
                action="send_telegram_message",
                chat_id=str(chat_id),
                attempt=attempt + 1,
                max_retries=max_retries,
                error_message=str(e)
            )
            if attempt == max_retries - 1:
                log_with_context(
                    logging.ERROR,
                    "All retry attempts exhausted",
                    action="send_telegram_message",
                    outcome="error",
                    chat_id=str(chat_id),
                    error_type="Timeout"
                )
                return {"ok": False, "error": f"Telegram API timeout after {max_retries} attempts"}

        except requests.exceptions.RequestException as e:
            log_with_context(
                logging.ERROR,
                "Error sending message",
                action="send_telegram_message",
                outcome="error",
                chat_id=str(chat_id),
                error_type=type(e).__name__,
                error_message=str(e)
            )
            return {"ok": False, "error": str(e)}

    return {"ok": False, "error": "Failed to send message"}


def edit_message(chat_id, message_id, text, reply_markup=None):
    """Edit an existing message."""
    log_with_context(
        logging.INFO,
        "Editing Telegram message",
        action="edit_telegram_message",
        chat_id=str(chat_id),
        message_id=str(message_id),
        message_length=len(text)
    )

    url = f"{TELEGRAM_API}/editMessageText"
    payload = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
        "parse_mode": "Markdown"
    }

    if reply_markup:
        payload["reply_markup"] = reply_markup

    try:
        response = requests.post(url, json=payload, timeout=5)

        if not response.ok:
            error_data = response.json()
            error_msg = error_data.get("description", "Unknown error")

            # If message is not modified, just return success (not an actual error)
            if "message is not modified" in error_msg.lower():
                log_with_context(
                    logging.INFO,
                    "Message content unchanged, skipping edit",
                    action="edit_telegram_message",
                    outcome="skipped",
                    chat_id=str(chat_id),
                    message_id=str(message_id)
                )
                return {"ok": True}

            log_with_context(
                logging.ERROR,
                "Telegram API error editing message",
                action="edit_telegram_message",
                outcome="error",
                chat_id=str(chat_id),
                message_id=str(message_id),
                telegram_error=error_msg
            )

            # Try without markdown if parse error
            if "can't parse" in error_msg.lower() or "parse_mode" in error_msg.lower():
                log_with_context(
                    logging.WARNING,
                    "Retrying edit without Markdown parse mode",
                    action="edit_telegram_message",
                    chat_id=str(chat_id),
                    retry_without_markdown=True
                )
                payload["parse_mode"] = None
                response = requests.post(url, json=payload, timeout=5)
                if response.ok:
                    return response.json()

            return {"ok": False, "error": error_msg}

        log_with_context(
            logging.INFO,
            "Message edited successfully",
            action="edit_telegram_message",
            outcome="success",
            chat_id=str(chat_id),
            message_id=str(message_id)
        )
        return response.json()

    except Exception as e:
        log_with_context(
            logging.ERROR,
            "Error editing message",
            action="edit_telegram_message",
            outcome="error",
            chat_id=str(chat_id),
            message_id=str(message_id),
            error_type=type(e).__name__,
            error_message=str(e)
        )
        return {"ok": False, "error": str(e)}


def answer_callback_query(callback_query_id, text=None, show_alert=False):
    """Answer a callback query to remove loading state from button."""
    url = f"{TELEGRAM_API}/answerCallbackQuery"
    payload = {
        "callback_query_id": callback_query_id,
        "show_alert": show_alert
    }

    if text:
        payload["text"] = text

    try:
        response = requests.post(url, json=payload, timeout=5)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        log_with_context(
            logging.ERROR,
            "Error answering callback query",
            action="answer_callback_query",
            outcome="error",
            callback_query_id=callback_query_id,
            error_type=type(e).__name__,
            error_message=str(e)
        )
        return {"ok": False}


def create_inline_keyboard(buttons):
    """
    Create inline keyboard markup.
    buttons: List of button rows, where each row is a list of buttons
    Each button is a dict with 'text' and either 'callback_data' or 'url'
    """
    keyboard = []
    for row in buttons:
        keyboard_row = []
        for button in row:
            button_data = {"text": button["text"]}
            
            # Add callback_data or url depending on button type
            if "callback_data" in button:
                button_data["callback_data"] = button["callback_data"]
            elif "url" in button:
                button_data["url"] = button["url"]
            
            keyboard_row.append(button_data)
        keyboard.append(keyboard_row)
    
    return {"inline_keyboard": keyboard}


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
    log_with_context(
        logging.INFO,
        "Downloading file from Telegram",
        action="download_telegram_file",
        telegram_file_id=telegram_file_id
    )

    try:
        # Step 1: Get file path from Telegram
        get_file_url = f"{TELEGRAM_API}/getFile"
        response = requests.get(get_file_url, params={"file_id": telegram_file_id}, timeout=5)
        response.raise_for_status()

        result = response.json()
        if not result.get("ok"):
            log_with_context(
                logging.ERROR,
                "getFile API failed",
                action="download_telegram_file",
                outcome="error",
                telegram_file_id=telegram_file_id,
                api_response=str(result)
            )
            return (None, None)

        file_path = result.get("result", {}).get("file_path")
        if not file_path:
            log_with_context(
                logging.ERROR,
                "No file_path in getFile response",
                action="download_telegram_file",
                outcome="error",
                telegram_file_id=telegram_file_id
            )
            return (None, None)

        # Step 2: Download the file content
        # Use longer timeout for file download (up to 30 seconds for large files)
        download_url = f"{TELEGRAM_FILE_API}/{file_path}"
        file_response = requests.get(download_url, timeout=30)
        file_response.raise_for_status()

        file_size_bytes = len(file_response.content)
        log_with_context(
            logging.INFO,
            "File downloaded successfully",
            action="download_telegram_file",
            outcome="success",
            telegram_file_id=telegram_file_id,
            file_size_bytes=file_size_bytes,
            file_path=file_path
        )
        return (file_response.content, file_path)

    except requests.exceptions.Timeout as e:
        log_with_context(
            logging.ERROR,
            "Timeout downloading file from Telegram",
            action="download_telegram_file",
            outcome="error",
            telegram_file_id=telegram_file_id,
            error_type="Timeout",
            error_message=str(e)
        )
        return (None, None)
    except requests.exceptions.RequestException as e:
        log_with_context(
            logging.ERROR,
            "Error downloading file from Telegram",
            action="download_telegram_file",
            outcome="error",
            telegram_file_id=telegram_file_id,
            error_type=type(e).__name__,
            error_message=str(e)
        )
        return (None, None)


def upload_to_s3(file_bytes, s3_key, content_type="application/octet-stream"):
    """Upload file bytes to S3 bucket."""
    log_with_context(
        logging.INFO,
        "Uploading to S3",
        action="s3_upload",
        s3_bucket=S3_BUCKET_NAME,
        s3_key=s3_key,
        file_size_bytes=len(file_bytes),
        content_type=content_type
    )

    try:
        s3_client.put_object(
            Bucket=S3_BUCKET_NAME,
            Key=s3_key,
            Body=file_bytes,
            ContentType=content_type
        )
        log_with_context(
            logging.INFO,
            "File uploaded successfully to S3",
            action="s3_upload",
            outcome="success",
            s3_bucket=S3_BUCKET_NAME,
            s3_key=s3_key
        )
        return True
    except Exception as e:
        log_with_context(
            logging.ERROR,
            "Error uploading to S3",
            action="s3_upload",
            outcome="error",
            s3_bucket=S3_BUCKET_NAME,
            s3_key=s3_key,
            error_type=type(e).__name__,
            error_message=str(e)
        )
        return False


def list_user_files_from_s3(user_id):
    """List all files for a user from S3 bucket."""
    log_with_context(
        logging.INFO,
        "Listing files from S3",
        action="s3_list_files",
        s3_bucket=S3_BUCKET_NAME,
        user_id=str(user_id)
    )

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
            s3_filename = key.replace(prefix, "")

            # Remove file_type_timestamp_ prefix to get original filename
            # Format: photo_1234567890_original.jpg -> original.jpg
            parts = s3_filename.split('_', 2)  # Split into [file_type, timestamp, original_name]
            if len(parts) >= 3:
                clean_filename = parts[2]  # Get original filename
            else:
                clean_filename = s3_filename  # Fallback if format unexpected

            files.append({
                "s3_key": key,
                "file_name": clean_filename,
                "size": obj.get("Size", 0),
                "last_modified": obj.get("LastModified")
            })

        log_with_context(
            logging.INFO,
            "Files listed from S3",
            action="s3_list_files",
            outcome="success",
            s3_bucket=S3_BUCKET_NAME,
            user_id=str(user_id),
            files_count=len(files)
        )
        return files

    except Exception as e:
        log_with_context(
            logging.ERROR,
            "Error listing files from S3",
            action="s3_list_files",
            outcome="error",
            s3_bucket=S3_BUCKET_NAME,
            user_id=str(user_id),
            error_type=type(e).__name__,
            error_message=str(e)
        )
        return []


def generate_presigned_url(s3_key, expiration=3600):
    """Generate a presigned URL for downloading a file."""
    try:
        url = s3_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": S3_BUCKET_NAME, "Key": s3_key},
            ExpiresIn=expiration
        )
        log_with_context(
            logging.INFO,
            "Presigned URL generated",
            action="generate_presigned_url",
            outcome="success",
            s3_bucket=S3_BUCKET_NAME,
            s3_key=s3_key,
            expiration_seconds=expiration
        )
        return url
    except Exception as e:
        log_with_context(
            logging.ERROR,
            "Error generating presigned URL",
            action="generate_presigned_url",
            outcome="error",
            s3_bucket=S3_BUCKET_NAME,
            s3_key=s3_key,
            error_type=type(e).__name__,
            error_message=str(e)
        )
        return None


def handle_file_upload(chat_id, user_id, username, file_type, file_info):
    """Handle file upload from user."""
    log_with_context(
        logging.INFO,
        "Handling file upload",
        action="handle_file_upload",
        user_id=str(user_id),
        chat_id=str(chat_id),
        file_type=file_type,
        file_name=file_info.get("file_name", "unknown"),
        file_size_bytes=file_info.get("file_size", 0)
    )

    # Send progress message and get message_id
    progress_msg = send_message(chat_id, "Uploading file...")
    message_id = progress_msg.get("result", {}).get("message_id") if progress_msg else None

    # Download file from Telegram
    if message_id:
        edit_message(chat_id, message_id, "Downloading from Telegram...")

    file_bytes, _ = download_telegram_file(file_info["telegram_file_id"])
    if not file_bytes:
        log_with_context(
            logging.ERROR,
            "File upload failed at download stage",
            action="handle_file_upload",
            outcome="error",
            user_id=str(user_id),
            file_type=file_type,
            stage="download"
        )
        if message_id:
            edit_message(chat_id, message_id, "Failed to download file from Telegram. Please try again.")
        else:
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
    if message_id:
        edit_message(chat_id, message_id, "Uploading to storage...")

    if not upload_to_s3(file_bytes, s3_key, content_type):
        log_with_context(
            logging.ERROR,
            "File upload failed at S3 stage",
            action="handle_file_upload",
            outcome="error",
            user_id=str(user_id),
            file_type=file_type,
            s3_key=s3_key,
            stage="s3_upload"
        )
        if message_id:
            edit_message(chat_id, message_id, "Failed to upload file to storage. Please try again.")
        else:
            send_message(chat_id, "Failed to upload file to storage. Please try again.")
        return

    # Success message
    file_size_kb = file_info.get("file_size", 0) / 1024
    log_with_context(
        logging.INFO,
        "File upload completed successfully",
        action="handle_file_upload",
        outcome="success",
        user_id=str(user_id),
        file_type=file_type,
        s3_key=s3_key,
        file_size_kb=file_size_kb
    )

    success_message = (
        f"*File Uploaded Successfully*\n\n"
        f"Name: `{file_info.get('file_name')}`\n"
        f"Size: {file_size_kb:.1f} KB\n\n"
        f"Use `/files` to see all your files."
    )

    if message_id:
        edit_message(chat_id, message_id, success_message)
    else:
        send_message(chat_id, success_message)


def handle_files_command(chat_id, user_id, page=1, message_id=None, edit_mode=False):
    """Handle /files command - list user's uploaded files from S3 with inline buttons."""
    log_with_context(
        logging.INFO,
        "Handling /files command",
        action="handle_files_command",
        user_id=str(user_id),
        chat_id=str(chat_id),
        page=page,
        edit_mode=edit_mode
    )

    try:
        files = list_user_files_from_s3(user_id)

        if not files:
            msg = "You haven't uploaded any files yet.\n\nSimply send me a photo, video, or document to upload it!"
            log_with_context(
                logging.INFO,
                "No files found for user",
                action="handle_files_command",
                outcome="no_files",
                user_id=str(user_id)
            )
            if edit_mode and message_id:
                edit_message(chat_id, message_id, msg)
            else:
                send_message(chat_id, msg)
            return True

        # Sort by last_modified (newest first) - #1 is always the latest upload
        files.sort(key=lambda x: x.get("last_modified") or "", reverse=True)

        # Pagination
        items_per_page = 5
        total_pages = (len(files) + items_per_page - 1) // items_per_page
        page = max(1, min(page, total_pages))

        start_idx = (page - 1) * items_per_page
        end_idx = min(start_idx + items_per_page, len(files))
        page_files = files[start_idx:end_idx]

        message = f"*Your Uploaded Files ({len(files)} items)*\n"
        message += f"Page {page} of {total_pages}\n\n"

        for idx, file_item in enumerate(page_files, start=start_idx + 1):
            file_name = file_item.get("file_name", "unknown")
            # Escape markdown special characters in filename
            file_name = file_name.replace('_', '\\_').replace('*', '\\*').replace('[', '\\[').replace('`', '\\`')
            file_size_kb = file_item.get("size", 0) / 1024

            message += f"`{idx}.` {file_name}\n"
            message += f"    {file_size_kb:.1f} KB\n\n"

        # Create inline keyboard with file action buttons
        buttons = []

        # Add buttons for each file on this page
        for idx in range(start_idx + 1, end_idx + 1):
            buttons.append([
                {"text": f"File {idx}: Download", "callback_data": f"download_{idx}"},
                {"text": "Scan", "callback_data": f"scan_{idx}"},
                {"text": "Delete", "callback_data": f"delete_confirm_{idx}"}
            ])

        # Add pagination buttons if needed
        if total_pages > 1:
            nav_buttons = []
            if page > 1:
                nav_buttons.append({"text": "< Previous", "callback_data": f"files_page_{page-1}"})
            nav_buttons.append({"text": f"Page {page}/{total_pages}", "callback_data": "noop"})
            if page < total_pages:
                nav_buttons.append({"text": "Next >", "callback_data": f"files_page_{page+1}"})
            buttons.append(nav_buttons)

        # Add refresh button
        buttons.append([{"text": "Refresh", "callback_data": "files_refresh"}])

        keyboard = create_inline_keyboard(buttons)

        log_with_context(
            logging.INFO,
            "Files list prepared",
            action="handle_files_command",
            outcome="success",
            user_id=str(user_id),
            total_files=len(files),
            page=page,
            total_pages=total_pages
        )

        if edit_mode and message_id:
            edit_message(chat_id, message_id, message, reply_markup=keyboard)
        else:
            send_message(chat_id, message, reply_markup=keyboard)

        return True

    except Exception as e:
        log_with_context(
            logging.ERROR,
            "Error in handle_files_command",
            action="handle_files_command",
            outcome="error",
            user_id=str(user_id),
            error_type=type(e).__name__,
            error_message=str(e)
        )
        error_msg = f"Error loading files: {str(e)}"
        if edit_mode and message_id:
            edit_message(chat_id, message_id, error_msg)
        else:
            send_message(chat_id, error_msg)
        return False


def handle_getfile_command(chat_id, user_id, index_str):
    """Handle /getfile command - retrieve a specific file."""
    log_with_context(
        logging.INFO,
        "Handling /getfile command",
        action="handle_getfile_command",
        user_id=str(user_id),
        chat_id=str(chat_id),
        file_index=index_str
    )

    if not index_str or not index_str.strip().isdigit():
        log_with_context(
            logging.WARNING,
            "Invalid file index provided",
            action="handle_getfile_command",
            outcome="invalid_input",
            user_id=str(user_id),
            file_index=index_str
        )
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
        log_with_context(
            logging.WARNING,
            "File index out of range",
            action="handle_getfile_command",
            outcome="index_out_of_range",
            user_id=str(user_id),
            file_index=index,
            total_files=len(files)
        )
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

    log_with_context(
        logging.INFO,
        "Download link generated",
        action="handle_getfile_command",
        outcome="success",
        user_id=str(user_id),
        file_index=index,
        s3_key=s3_key
    )

    send_message(
        chat_id,
        f"*Download Link for:* `{file_name}`\n\n"
        f"[Click here to download]({presigned_url})\n\n"
        f"_Link expires in 1 hour._"
    )


def scan_file_with_virustotal(file_bytes, filename):
    """
    Upload file to VirusTotal and get scan results
    Returns: Dict with scan results or error
    """
    try:
        headers = {
            "x-apikey": VIRUSTOTAL_API_KEY
        }

        # Calculate file hash to check if already scanned
        import hashlib
        file_hash = hashlib.sha256(file_bytes).hexdigest()

        log_with_context(
            logging.INFO,
            "Scanning file with VirusTotal",
            action="virustotal_scan_file",
            filename=filename,
            file_hash=file_hash,
            file_size_bytes=len(file_bytes)
        )

        # Check if file already exists in VirusTotal
        check_url = f"{VIRUSTOTAL_API}/files/{file_hash}"
        check_response = requests.get(check_url, headers=headers, timeout=10)

        if check_response.status_code == 200:
            # File already scanned, use existing results
            log_with_context(
                logging.INFO,
                "File already exists in VirusTotal, using cached results",
                action="virustotal_scan_file",
                outcome="cached",
                filename=filename,
                file_hash=file_hash
            )
            existing_data = check_response.json()
            stats = existing_data['data']['attributes']['last_analysis_stats']
            return {
                "success": True,
                "malicious": stats.get('malicious', 0),
                "suspicious": stats.get('suspicious', 0),
                "undetected": stats.get('undetected', 0),
                "harmless": stats.get('harmless', 0),
                "total": sum(stats.values()),
                "scan_id": file_hash,
                "cached": True
            }

        # File not found, upload for scanning (only once)
        log_with_context(
            logging.INFO,
            "Uploading new file to VirusTotal",
            action="virustotal_scan_file",
            filename=filename,
            file_hash=file_hash
        )
        upload_url = f"{VIRUSTOTAL_API}/files"
        files = {
            "file": (filename, file_bytes)
        }

        upload_response = requests.post(upload_url, headers=headers, files=files, timeout=30)
        upload_response.raise_for_status()

        upload_result = upload_response.json()
        analysis_id = upload_result['data']['id']

        log_with_context(
            logging.INFO,
            "File uploaded to VirusTotal successfully",
            action="virustotal_scan_file",
            filename=filename,
            analysis_id=analysis_id
        )

        # Poll for analysis results (max 40 seconds, checking every 8 seconds)
        analysis_url = f"{VIRUSTOTAL_API}/analyses/{analysis_id}"
        max_attempts = 5
        wait_time = 8  # seconds between polls

        for attempt in range(max_attempts):
            time.sleep(wait_time)

            log_with_context(
                logging.INFO,
                "Polling VirusTotal scan results",
                action="virustotal_scan_file",
                analysis_id=analysis_id,
                attempt=attempt + 1,
                max_attempts=max_attempts
            )
            analysis_response = requests.get(analysis_url, headers=headers, timeout=10)

            if analysis_response.status_code != 200:
                log_with_context(
                    logging.WARNING,
                    "Poll attempt failed",
                    action="virustotal_scan_file",
                    analysis_id=analysis_id,
                    attempt=attempt + 1,
                    http_status=analysis_response.status_code
                )
                continue

            analysis_data = analysis_response.json()
            status = analysis_data['data']['attributes']['status']

            if status == 'completed':
                stats = analysis_data['data']['attributes']['stats']
                log_with_context(
                    logging.INFO,
                    "VirusTotal scan completed",
                    action="virustotal_scan_file",
                    outcome="success",
                    filename=filename,
                    file_hash=file_hash,
                    malicious_count=stats.get('malicious', 0),
                    suspicious_count=stats.get('suspicious', 0),
                    cached=False
                )
                return {
                    "success": True,
                    "malicious": stats.get('malicious', 0),
                    "suspicious": stats.get('suspicious', 0),
                    "undetected": stats.get('undetected', 0),
                    "harmless": stats.get('harmless', 0),
                    "total": sum(stats.values()),
                    "scan_id": file_hash,  # Use file hash for report URL
                    "cached": False
                }

        # Timeout waiting for results
        log_with_context(
            logging.WARNING,
            "VirusTotal scan timeout",
            action="virustotal_scan_file",
            outcome="timeout",
            filename=filename,
            timeout_seconds=max_attempts * wait_time
        )
        return {
            "success": False,
            "error": "Scan timeout - analysis still in progress. Try checking again in a few minutes."
        }

    except requests.exceptions.RequestException as e:
        log_with_context(
            logging.ERROR,
            "VirusTotal API error",
            action="virustotal_scan_file",
            outcome="error",
            filename=filename,
            error_type=type(e).__name__,
            error_message=str(e)
        )
        return {
            "success": False,
            "error": f"API error: {str(e)}"
        }


def scan_url_with_virustotal(url):
    """
    Scan a URL with VirusTotal
    Returns: Dict with scan results or error
    """
    try:
        headers = {
            "x-apikey": VIRUSTOTAL_API_KEY
        }

        # Submit URL for scanning
        log_with_context(
            logging.INFO,
            "Submitting URL to VirusTotal",
            action="virustotal_scan_url",
            url=url
        )
        submit_url = f"{VIRUSTOTAL_API}/urls"
        data = {"url": url}

        submit_response = requests.post(submit_url, headers=headers, data=data, timeout=10)
        submit_response.raise_for_status()

        submit_result = submit_response.json()
        analysis_id = submit_result['data']['id']

        log_with_context(
            logging.INFO,
            "URL submitted to VirusTotal",
            action="virustotal_scan_url",
            url=url,
            analysis_id=analysis_id
        )

        # Poll for analysis results (max 40 seconds)
        analysis_url = f"{VIRUSTOTAL_API}/analyses/{analysis_id}"
        max_attempts = 5
        wait_time = 8

        for attempt in range(max_attempts):
            time.sleep(wait_time)

            log_with_context(
                logging.INFO,
                "Polling VirusTotal URL scan results",
                action="virustotal_scan_url",
                analysis_id=analysis_id,
                attempt=attempt + 1,
                max_attempts=max_attempts
            )
            analysis_response = requests.get(analysis_url, headers=headers, timeout=10)

            if analysis_response.status_code != 200:
                log_with_context(
                    logging.WARNING,
                    "URL scan poll attempt failed",
                    action="virustotal_scan_url",
                    analysis_id=analysis_id,
                    attempt=attempt + 1,
                    http_status=analysis_response.status_code
                )
                continue

            analysis_data = analysis_response.json()
            status = analysis_data['data']['attributes']['status']

            if status == 'completed':
                stats = analysis_data['data']['attributes']['stats']
                # Get URL identifier for report link
                import base64
                url_id = base64.urlsafe_b64encode(url.encode()).decode().strip('=')

                log_with_context(
                    logging.INFO,
                    "VirusTotal URL scan completed",
                    action="virustotal_scan_url",
                    outcome="success",
                    url=url,
                    malicious_count=stats.get('malicious', 0),
                    suspicious_count=stats.get('suspicious', 0)
                )

                return {
                    "success": True,
                    "malicious": stats.get('malicious', 0),
                    "suspicious": stats.get('suspicious', 0),
                    "undetected": stats.get('undetected', 0),
                    "harmless": stats.get('harmless', 0),
                    "total": sum(stats.values()),
                    "scan_id": url_id,  # Use URL-safe base64 identifier
                    "url": url
                }

        # Timeout waiting for results
        log_with_context(
            logging.WARNING,
            "VirusTotal URL scan timeout",
            action="virustotal_scan_url",
            outcome="timeout",
            url=url,
            timeout_seconds=max_attempts * wait_time
        )
        return {
            "success": False,
            "error": "Scan timeout - analysis still in progress. Try again in a few minutes."
        }

    except requests.exceptions.RequestException as e:
        log_with_context(
            logging.ERROR,
            "VirusTotal URL scan error",
            action="virustotal_scan_url",
            outcome="error",
            url=url,
            error_type=type(e).__name__,
            error_message=str(e)
        )
        return {
            "success": False,
            "error": f"API error: {str(e)}"
        }


def format_scan_results(scan_result, filename_or_url, file_index=None):
    """Format scan results for Telegram message (files or URLs). Returns (message, keyboard)"""
    if not scan_result.get('success'):
        return (f"*Scan Failed*\n\nTarget: `{filename_or_url}`\nError: {scan_result.get('error', 'Unknown error')}", None)

    malicious = scan_result['malicious']
    suspicious = scan_result['suspicious']
    total = scan_result['total']
    is_cached = scan_result.get('cached', False)
    is_url = 'url' in scan_result

    # Determine threat level
    if malicious > 0:
        status_text = "*MALICIOUS*"
    elif suspicious > 0:
        status_text = "*SUSPICIOUS*"
    else:
        status_text = "*CLEAN*"

    message = f"*Scan Results*\n\n"
    if is_url:
        message += f"URL: `{filename_or_url}`\n"
    else:
        message += f"File: `{filename_or_url}`\n"
        if is_cached:
            message += f"_Results from previous scan_\n"
    message += f"\nStatus: {status_text}\n"
    message += f"Malicious: {malicious}/{total}\n"
    message += f"Suspicious: {suspicious}/{total}\n"
    message += f"Undetected: {scan_result['undetected']}/{total}\n"
    message += f"Harmless: {scan_result['harmless']}/{total}\n"

    # Create inline keyboard with action buttons
    buttons = []
    report_url = f"https://www.virustotal.com/gui/{'url' if is_url else 'file'}/{scan_result['scan_id']}"
    
    # Use URL button type instead of callback_data for external links
    buttons.append([
        {"text": "View Full Report", "url": report_url}
    ])
    
    if file_index and not is_url:
        buttons.append([
            {"text": "Download File", "callback_data": f"download_{file_index}"},
            {"text": "Rescan", "callback_data": f"scan_{file_index}"}
        ])
    
    buttons.append([
        {"text": "Back to Files", "callback_data": "files_refresh"}
    ])

    keyboard = create_inline_keyboard(buttons)
    return (message, keyboard)


def save_user_data(user_id, username, data):
    """Save user data to DynamoDB."""
    log_with_context(
        logging.INFO,
        "Saving user data to DynamoDB",
        action="dynamodb_save_data",
        dynamodb_table=TABLE_NAME,
        user_id=str(user_id),
        username=username,
        data_length=len(data)
    )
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
        log_with_context(
            logging.INFO,
            "Data saved successfully to DynamoDB",
            action="dynamodb_save_data",
            outcome="success",
            dynamodb_table=TABLE_NAME,
            user_id=str(user_id),
            item_timestamp=timestamp
        )
        return True
    except Exception as e:
        log_with_context(
            logging.ERROR,
            "Error saving data to DynamoDB",
            action="dynamodb_save_data",
            outcome="error",
            dynamodb_table=TABLE_NAME,
            user_id=str(user_id),
            error_type=type(e).__name__,
            error_message=str(e)
        )
        return False


def get_user_data(user_id):
    """Retrieve all data for a specific user from DynamoDB."""
    log_with_context(
        logging.INFO,
        "Retrieving user data from DynamoDB",
        action="dynamodb_get_data",
        dynamodb_table=TABLE_NAME,
        user_id=str(user_id)
    )
    try:
        response = table.query(
            KeyConditionExpression="user_id = :uid",
            ExpressionAttributeValues={":uid": str(user_id)},
        )

        items = response.get("Items", [])
        log_with_context(
            logging.INFO,
            "Data retrieved from DynamoDB",
            action="dynamodb_get_data",
            outcome="success",
            dynamodb_table=TABLE_NAME,
            user_id=str(user_id),
            items_count=len(items)
        )
        return items
    except Exception as e:
        log_with_context(
            logging.ERROR,
            "Error retrieving data from DynamoDB",
            action="dynamodb_get_data",
            outcome="error",
            dynamodb_table=TABLE_NAME,
            user_id=str(user_id),
            error_type=type(e).__name__,
            error_message=str(e)
        )
        return []


def delete_user_data(user_id, timestamp):
    """Delete a specific data entry for a user."""
    log_with_context(
        logging.INFO,
        "Deleting user data from DynamoDB",
        action="dynamodb_delete_data",
        dynamodb_table=TABLE_NAME,
        user_id=str(user_id),
        item_timestamp=int(timestamp)
    )
    try:
        table.delete_item(
            Key={
                "user_id": str(user_id),
                "timestamp": int(timestamp)
            }
        )
        log_with_context(
            logging.INFO,
            "Data deleted successfully from DynamoDB",
            action="dynamodb_delete_data",
            outcome="success",
            dynamodb_table=TABLE_NAME,
            user_id=str(user_id),
            item_timestamp=int(timestamp)
        )
        return True
    except Exception as e:
        log_with_context(
            logging.ERROR,
            "Error deleting data from DynamoDB",
            action="dynamodb_delete_data",
            outcome="error",
            dynamodb_table=TABLE_NAME,
            user_id=str(user_id),
            error_type=type(e).__name__,
            error_message=str(e)
        )
        return False


def handle_start_command(chat_id, username):
    """Handle /start command with interactive buttons."""
    log_with_context(
        logging.INFO,
        "Handling /start command",
        action="handle_start_command",
        chat_id=str(chat_id),
        username=username
    )
    welcome_message = f"""
*Welcome to AWS File Manager Bot*

Hello @{username}! I can help you store and retrieve your data and files.

Choose an action below or use commands:
    """

    buttons = [
        [{"text": "View My Files", "callback_data": "files_refresh"}],
        [
            {"text": "Save Text", "callback_data": "action_save"},
            {"text": "View Saved Text", "callback_data": "menu_gettext"}
        ],
        [{"text": "Scan URL", "callback_data": "action_scanurl"}],
        [{"text": "Help & Commands", "callback_data": "menu_help"}]
    ]

    keyboard = create_inline_keyboard(buttons)
    send_message(chat_id, welcome_message, reply_markup=keyboard)


def handle_help_command(chat_id):
    """Handle /help command - show all available commands."""
    help_message = """
*Available Commands*

*File Management:*
`/files` - View all uploaded files with action buttons
`/getfile <number>` - Get download link for a file
`/scan <number>` - Scan file with VirusTotal
`/scanurl <url>` - Scan URL for threats

*Text Storage:*
`/save <text>` - Save text data
`/list` - View all saved text entries
`/delete <number>` - Delete a text entry

*General:*
`/start` - Show welcome screen with quick actions
`/menu` - Show main menu
`/help` - Show this help message

*How to use:*
Simply send me any photo, video, or document to upload it automatically!
    """
    
    buttons = [
        [{"text": "View My Files", "callback_data": "files_refresh"}],
        [{"text": "Main Menu", "callback_data": "action_menu"}]
    ]
    
    keyboard = create_inline_keyboard(buttons)
    send_message(chat_id, help_message, reply_markup=keyboard)


def handle_menu_command(chat_id, user_id):
    """Handle the /menu command - show main menu with quick actions."""
    message = (
        "*Main Menu*\n\n"
        "Choose an action:"
    )
    
    buttons = [
        [{"text": "View Files", "callback_data": "files_refresh"}],
        [
            {"text": "Get Saved Text", "callback_data": "menu_gettext"},
            {"text": "Delete Text", "callback_data": "menu_deletetext"}
        ],
        [{"text": "Help", "callback_data": "menu_help"}]
    ]
    
    keyboard = create_inline_keyboard(buttons)
    send_message(chat_id, message, reply_markup=keyboard)


def handle_save_command(chat_id, user_id, username, data):
    """Handle /save command."""
    log_with_context(
        logging.INFO,
        "Handling /save command",
        action="handle_save_command",
        user_id=str(user_id),
        chat_id=str(chat_id),
        data_length=len(data)
    )

    if not data or data.strip() == "":
        log_with_context(
            logging.WARNING,
            "Empty data provided for save command",
            action="handle_save_command",
            outcome="empty_data",
            user_id=str(user_id)
        )
        send_message(chat_id, "Please provide some data to save!\n\nUsage: `/save your data here`")
        return

    success = save_user_data(user_id, username, data.strip())

    if success:
        log_with_context(
            logging.INFO,
            "Save command completed successfully",
            action="handle_save_command",
            outcome="success",
            user_id=str(user_id)
        )
        send_message(chat_id, f"*Data Saved Successfully*\n\n*Your data:*\n`{data.strip()}`")
    else:
        log_with_context(
            logging.ERROR,
            "Save command failed",
            action="handle_save_command",
            outcome="error",
            user_id=str(user_id)
        )
        send_message(chat_id, "Failed to save data. Please try again later.")


def handle_list_command(chat_id, user_id):
    """Handle /list command."""
    log_with_context(
        logging.INFO,
        "Handling /list command",
        action="handle_list_command",
        user_id=str(user_id),
        chat_id=str(chat_id)
    )

    items = get_user_data(user_id)

    if not items:
        log_with_context(
            logging.INFO,
            "No saved data found for user",
            action="handle_list_command",
            outcome="no_data",
            user_id=str(user_id)
        )
        send_message(chat_id, "You don't have any saved data yet.\n\nUse `/save <data>` to store something!")
        return

    # Sort by timestamp (newest first)
    items.sort(key=lambda x: x.get("timestamp", 0), reverse=True)

    message = f"*Your Saved Data ({len(items)} items):*\n\n"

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
            log_with_context(
                logging.WARNING,
                "Failed to parse timestamp",
                action="handle_list_command",
                user_id=str(user_id),
                timestamp=str(timestamp),
                error_message=str(e)
            )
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

    message += f"\nUse `/delete <number>` to remove an entry"

    log_with_context(
        logging.INFO,
        "List command completed",
        action="handle_list_command",
        outcome="success",
        user_id=str(user_id),
        items_count=len(items)
    )
    send_message(chat_id, message)


def handle_delete_command(chat_id, user_id, index_str):
    """Handle /delete command."""
    log_with_context(
        logging.INFO,
        "Handling /delete command",
        action="handle_delete_command",
        user_id=str(user_id),
        chat_id=str(chat_id),
        index=index_str
    )

    if not index_str or not index_str.strip().isdigit():
        log_with_context(
            logging.WARNING,
            "Invalid index provided for delete",
            action="handle_delete_command",
            outcome="invalid_input",
            user_id=str(user_id),
            index=index_str
        )
        send_message(chat_id, "Please provide a valid number!\n\nUsage: `/delete <number>`\n\nUse `/list` to see your data with numbers.")
        return

    index = int(index_str.strip())

    # Get user's data
    items = get_user_data(user_id)

    if not items:
        log_with_context(
            logging.INFO,
            "No data to delete",
            action="handle_delete_command",
            outcome="no_data",
            user_id=str(user_id)
        )
        send_message(chat_id, "You don't have any saved data to delete.")
        return

    # Sort by timestamp (newest first) to match /list order
    items.sort(key=lambda x: x.get("timestamp", 0), reverse=True)

    if index < 1 or index > len(items):
        log_with_context(
            logging.WARNING,
            "Index out of range for delete",
            action="handle_delete_command",
            outcome="index_out_of_range",
            user_id=str(user_id),
            index=index,
            total_items=len(items)
        )
        send_message(chat_id, f"Invalid number! Please choose between 1 and {len(items)}.\n\nUse `/list` to see your data.")
        return

    # Get the item to delete (index-1 because list is 0-indexed)
    item_to_delete = items[index - 1]
    timestamp = item_to_delete.get("timestamp")
    data = item_to_delete.get("data", "")

    success = delete_user_data(user_id, timestamp)

    if success:
        log_with_context(
            logging.INFO,
            "Delete command completed successfully",
            action="handle_delete_command",
            outcome="success",
            user_id=str(user_id),
            index=index
        )
        send_message(chat_id, f"*Data Deleted Successfully*\n\n*Deleted:*\n`{data[:100]}`")
    else:
        log_with_context(
            logging.ERROR,
            "Delete command failed",
            action="handle_delete_command",
            outcome="error",
            user_id=str(user_id),
            index=index
        )
        send_message(chat_id, "Failed to delete data. Please try again later.")


def handle_scan_command(chat_id, user_id, file_index_str):
    """Handle /scan command - scan user's file with VirusTotal"""
    log_with_context(
        logging.INFO,
        "Handling /scan command",
        action="handle_scan_command",
        user_id=str(user_id),
        chat_id=str(chat_id),
        file_index=file_index_str
    )

    try:
        # Validate file index
        if not file_index_str:
            send_message(chat_id, "Usage: `/scan <file_number>`\n\nUse `/files` to see your file list.")
            return

        try:
            file_index = int(file_index_str)
        except ValueError:
            log_with_context(
                logging.WARNING,
                "Invalid file index for scan",
                action="handle_scan_command",
                outcome="invalid_input",
                user_id=str(user_id),
                file_index=file_index_str
            )
            send_message(chat_id, "Invalid file number. Please provide a valid number.")
            return

        # List user's files
        files = list_user_files_from_s3(user_id)

        if not files:
            send_message(chat_id, "You don't have any files uploaded. Upload a file first!")
            return

        # Sort by last_modified (newest first) to match /files order
        files.sort(key=lambda x: x.get("last_modified") or "", reverse=True)

        if file_index < 1 or file_index > len(files):
            log_with_context(
                logging.WARNING,
                "File index out of range for scan",
                action="handle_scan_command",
                outcome="index_out_of_range",
                user_id=str(user_id),
                file_index=file_index,
                total_files=len(files)
            )
            send_message(chat_id, f"Invalid file number. Choose between 1 and {len(files)}.")
            return

        # Get selected file
        selected_file = files[file_index - 1]
        s3_key = selected_file['s3_key']
        filename = selected_file['file_name']

        # Download file from S3
        send_message(chat_id, f"Downloading file: `{filename}`")

        log_with_context(
            logging.INFO,
            "Downloading file from S3 for scanning",
            action="handle_scan_command",
            user_id=str(user_id),
            s3_key=s3_key,
            filename=filename
        )
        response = s3_client.get_object(Bucket=S3_BUCKET_NAME, Key=s3_key)
        file_bytes = response['Body'].read()

        # Check file size (VirusTotal free tier limit: 32MB)
        file_size_mb = len(file_bytes) / (1024 * 1024)
        if file_size_mb > 32:
            log_with_context(
                logging.WARNING,
                "File too large for VirusTotal scan",
                action="handle_scan_command",
                outcome="file_too_large",
                user_id=str(user_id),
                filename=filename,
                file_size_mb=file_size_mb
            )
            send_message(chat_id, f"*File Too Large*\n\n{file_size_mb:.1f}MB exceeds VirusTotal free tier limit (32MB)")
            return

        # Scan with VirusTotal
        send_message(chat_id, f"Scanning with VirusTotal...\n\n_This may take up to 40 seconds._")

        scan_result = scan_file_with_virustotal(file_bytes, filename)

        # Send formatted results with buttons
        result_message, keyboard = format_scan_results(scan_result, filename, file_index)
        send_message(chat_id, result_message, reply_markup=keyboard)

        log_with_context(
            logging.INFO,
            "Scan command completed",
            action="handle_scan_command",
            outcome="success",
            user_id=str(user_id),
            filename=filename
        )

    except Exception as e:
        log_with_context(
            logging.ERROR,
            "Error in scan command",
            action="handle_scan_command",
            outcome="error",
            user_id=str(user_id),
            error_type=type(e).__name__,
            error_message=str(e)
        )
        send_message(chat_id, f"An error occurred while scanning the file:\n\n`{str(e)}`")


def handle_scanurl_command(chat_id, user_id, url):
    """Handle /scanurl command - scan a URL with VirusTotal"""
    log_with_context(
        logging.INFO,
        "Handling /scanurl command",
        action="handle_scanurl_command",
        user_id=str(user_id),
        chat_id=str(chat_id),
        url=url
    )

    try:
        # Validate URL
        if not url or not url.strip():
            send_message(chat_id, "Usage: `/scanurl <url>`\n\nExample: `/scanurl https://example.com`")
            return

        url = url.strip()

        # Basic URL validation
        if not (url.startswith('http://') or url.startswith('https://')):
            log_with_context(
                logging.WARNING,
                "Invalid URL provided for scan",
                action="handle_scanurl_command",
                outcome="invalid_url",
                user_id=str(user_id),
                url=url
            )
            send_message(chat_id, "Invalid URL. Please provide a complete URL starting with http:// or https://")
            return

        # Single progress message
        send_message(chat_id, f"Scanning URL with VirusTotal...\n\n`{url}`\n\n_This may take up to 40 seconds._")

        scan_result = scan_url_with_virustotal(url)

        # Send formatted results with buttons
        result_message, keyboard = format_scan_results(scan_result, url)
        send_message(chat_id, result_message, reply_markup=keyboard)

        log_with_context(
            logging.INFO,
            "Scanurl command completed",
            action="handle_scanurl_command",
            outcome="success",
            user_id=str(user_id),
            url=url
        )

    except Exception as e:
        log_with_context(
            logging.ERROR,
            "Error in scanurl command",
            action="handle_scanurl_command",
            outcome="error",
            user_id=str(user_id),
            url=url,
            error_type=type(e).__name__,
            error_message=str(e)
        )
        send_message(chat_id, f"An error occurred while scanning the URL:\n\n`{str(e)}`")


def handle_message(text, chat_id, user_id, username):
    """Route messages to appropriate handlers based on command."""
    # Extract command and arguments
    parts = text.strip().split(maxsplit=1)
    command = parts[0].lower()
    args = parts[1] if len(parts) > 1 else ""

    log_with_context(
        logging.INFO,
        "Routing message to command handler",
        action="handle_message",
        user_id=str(user_id),
        chat_id=str(chat_id),
        username=username,
        command=command,
        has_args=len(args) > 0
    )

    # Route to appropriate handler
    if command == "/start":
        handle_start_command(chat_id, username)
    elif command == "/help":
        handle_help_command(chat_id)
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
    elif command == "/scan":
        handle_scan_command(chat_id, user_id, args)
    elif command == "/scanurl":
        handle_scanurl_command(chat_id, user_id, args)
    elif command == "/menu":
        handle_menu_command(chat_id, user_id)
    else:
        log_with_context(
            logging.INFO,
            "Unknown command received",
            action="handle_message",
            outcome="unknown_command",
            user_id=str(user_id),
            command=command
        )
        send_message(chat_id, f"Unknown command: `{command}`\n\nUse `/help` to see available commands.")


def handle_callback_query(callback_query):
    """Handle inline keyboard button callbacks."""
    callback_id = callback_query.get("id")
    callback_data = callback_query.get("data")
    message = callback_query.get("message")
    chat_id = message.get("chat", {}).get("id")
    message_id = message.get("message_id")
    user_id = callback_query.get("from", {}).get("id")

    log_with_context(
        logging.INFO,
        "Handling callback query",
        action="handle_callback_query",
        user_id=str(user_id),
        chat_id=str(chat_id),
        callback_data=callback_data
    )

    try:
        # Handle different callback actions
        if callback_data == "noop":
            # No operation (page indicator button)
            answer_callback_query(callback_id)
            return
        
        elif callback_data == "files_refresh":
            # Refresh file list
            answer_callback_query(callback_id, "Refreshing...")
            # Edit the message instead of sending new one
            result = handle_files_command(chat_id, user_id, page=1, message_id=message_id, edit_mode=True)
            if not result:
                send_message(chat_id, "Error refreshing files. Please try `/files` command.")
        
        elif callback_data.startswith("files_page_"):
            # Navigate to specific page
            page = int(callback_data.split("_")[2])
            answer_callback_query(callback_id)
            handle_files_command(chat_id, user_id, page=page, message_id=message_id, edit_mode=True)
        
        elif callback_data.startswith("download_"):
            # Download file
            file_index = callback_data.split("_")[1]
            answer_callback_query(callback_id, "Generating download link...")
            handle_getfile_command(chat_id, user_id, file_index)
        
        elif callback_data.startswith("scan_"):
            # Scan file
            file_index = callback_data.split("_")[1]
            answer_callback_query(callback_id, "Starting scan...")
            handle_scan_command(chat_id, user_id, file_index)
        
        elif callback_data.startswith("delete_confirm_"):
            # Show delete confirmation
            file_index = callback_data.split("_")[2]
            answer_callback_query(callback_id)
            show_delete_confirmation(chat_id, user_id, file_index, message_id)
        
        elif callback_data.startswith("delete_yes_"):
            # Confirm deletion
            file_index = callback_data.split("_")[2]
            answer_callback_query(callback_id, "Deleting...")
            handle_delete_file(chat_id, user_id, file_index)
        
        elif callback_data.startswith("delete_no_"):
            # Cancel deletion
            answer_callback_query(callback_id, "Deletion cancelled")
            handle_files_command(chat_id, user_id, page=1)
        
        elif callback_data == "menu_gettext":
            # Get saved text
            answer_callback_query(callback_id)
            handle_list_command(chat_id, user_id)
        
        elif callback_data == "menu_deletetext":
            # Delete text menu
            answer_callback_query(callback_id)
            send_message(chat_id, "Use `/delete <number>` to delete a specific text entry.\n\nUse `/list` to see all your saved text entries.")
        
        elif callback_data == "menu_help":
            # Show help
            answer_callback_query(callback_id)
            handle_help_command(chat_id)
        
        elif callback_data == "action_save":
            # Prompt for save command
            answer_callback_query(callback_id)
            send_message(chat_id, "To save text, use:\n\n`/save <your text here>`\n\nExample:\n`/save Remember to buy groceries`")
        
        elif callback_data == "action_scanurl":
            # Prompt for scanurl command
            answer_callback_query(callback_id)
            send_message(chat_id, "To scan a URL, use:\n\n`/scanurl <url>`\n\nExample:\n`/scanurl https://example.com`")
        
        elif callback_data == "action_menu":
            # Show main menu
            answer_callback_query(callback_id)
            handle_menu_command(chat_id, user_id)
        
        else:
            log_with_context(
                logging.WARNING,
                "Unknown callback data received",
                action="handle_callback_query",
                outcome="unknown_callback",
                user_id=str(user_id),
                callback_data=callback_data
            )
            answer_callback_query(callback_id, "Unknown action")

    except Exception as e:
        log_with_context(
            logging.ERROR,
            "Error handling callback query",
            action="handle_callback_query",
            outcome="error",
            user_id=str(user_id),
            callback_data=callback_data,
            error_type=type(e).__name__,
            error_message=str(e)
        )
        answer_callback_query(callback_id, "Error processing request", show_alert=True)


def show_delete_confirmation(chat_id, user_id, file_index_str, message_id):
    """Show confirmation dialog before deleting a file."""
    log_with_context(
        logging.INFO,
        "Showing delete confirmation",
        action="show_delete_confirmation",
        user_id=str(user_id),
        chat_id=str(chat_id),
        file_index=file_index_str
    )

    try:
        file_index = int(file_index_str)
        files = list_user_files_from_s3(user_id)

        if not files:
            send_message(chat_id, "No files found.")
            return

        files.sort(key=lambda x: x.get("last_modified") or "", reverse=True)

        if file_index < 1 or file_index > len(files):
            send_message(chat_id, f"Invalid file number. Choose between 1 and {len(files)}.")
            return

        selected_file = files[file_index - 1]
        filename = selected_file['file_name']
        file_size_kb = selected_file.get("size", 0) / 1024

        message = f"*Confirm Deletion*\n\n"
        message += f"Are you sure you want to delete:\n\n"
        message += f"`{filename}`\n"
        message += f"Size: {file_size_kb:.1f} KB\n\n"
        message += f"This action cannot be undone."

        buttons = [
            [
                {"text": "Yes, Delete", "callback_data": f"delete_yes_{file_index}"},
                {"text": "Cancel", "callback_data": f"delete_no_{file_index}"}
            ]
        ]

        keyboard = create_inline_keyboard(buttons)
        edit_message(chat_id, message_id, message, reply_markup=keyboard)

    except Exception as e:
        log_with_context(
            logging.ERROR,
            "Error showing delete confirmation",
            action="show_delete_confirmation",
            outcome="error",
            user_id=str(user_id),
            file_index=file_index_str,
            error_type=type(e).__name__,
            error_message=str(e)
        )
        send_message(chat_id, f"Error showing confirmation: {str(e)}")


def handle_delete_file(chat_id, user_id, file_index_str):
    """Delete a file from S3."""
    log_with_context(
        logging.INFO,
        "Handling file deletion",
        action="handle_delete_file",
        user_id=str(user_id),
        chat_id=str(chat_id),
        file_index=file_index_str
    )

    try:
        file_index = int(file_index_str)
        files = list_user_files_from_s3(user_id)

        if not files:
            send_message(chat_id, "No files found.")
            return

        files.sort(key=lambda x: x.get("last_modified") or "", reverse=True)

        if file_index < 1 or file_index > len(files):
            send_message(chat_id, f"Invalid file number.")
            return

        selected_file = files[file_index - 1]
        s3_key = selected_file['s3_key']
        filename = selected_file['file_name']

        # Delete from S3
        s3_client.delete_object(Bucket=S3_BUCKET_NAME, Key=s3_key)

        log_with_context(
            logging.INFO,
            "File deleted from S3",
            action="handle_delete_file",
            outcome="success",
            user_id=str(user_id),
            s3_bucket=S3_BUCKET_NAME,
            s3_key=s3_key,
            filename=filename
        )

        send_message(chat_id, f"*File Deleted*\n\n`{filename}` has been deleted successfully.")

        # Show updated file list
        handle_files_command(chat_id, user_id, page=1)

    except Exception as e:
        log_with_context(
            logging.ERROR,
            "Error deleting file",
            action="handle_delete_file",
            outcome="error",
            user_id=str(user_id),
            file_index=file_index_str,
            error_type=type(e).__name__,
            error_message=str(e)
        )
        send_message(chat_id, f"Error deleting file: {str(e)}")


def lambda_handler(event, context):
    """Main Lambda handler for Telegram webhook with structured logging."""
    start_time = time.time()

    # Initialize request context
    RequestContext.clear()
    RequestContext.set('aws_request_id', context.aws_request_id)
    RequestContext.set('function_name', context.function_name)
    RequestContext.set('function_version', context.function_version)

    log_with_context(
        logging.INFO,
        "Lambda function invoked",
        action="lambda_invocation"
    )

    try:
        # Validate environment variables
        if not TELEGRAM_TOKEN:
            log_with_context(
                logging.ERROR,
                "BOT_TOKEN environment variable not set",
                action="validation",
                outcome="error"
            )
            return {"statusCode": 500, "body": json.dumps({"error": "BOT_TOKEN not configured"})}

        log_with_context(
            logging.INFO,
            "AWS resources configured",
            dynamodb_table=TABLE_NAME,
            s3_bucket=S3_BUCKET_NAME
        )

        # Parse webhook payload from API Gateway
        body = event.get('body', '{}')
        if isinstance(body, str):
            webhook_data = json.loads(body)
        else:
            webhook_data = body


        # Extract update_id for deduplication and add to context
        update_id = webhook_data.get("update_id")
        if update_id:
            RequestContext.set('update_id', update_id)

            # Check if we've already processed this update
            try:
                response = table.get_item(
                    Key={
                        "user_id": "SYSTEM_UPDATE_TRACKER",
                        "timestamp": int(update_id)
                    }
                )
                if "Item" in response:
                    log_with_context(
                        logging.WARNING,
                        "Duplicate update detected, skipping",
                        action="deduplication_check",
                        outcome="duplicate"
                    )
                    return {
                        "statusCode": 200,
                        "body": json.dumps({"message": "Duplicate update, already processed"})
                    }
                
                # Store this update_id to prevent future duplicates
                table.put_item(
                    Item={
                        "user_id": "SYSTEM_UPDATE_TRACKER",
                        "timestamp": int(update_id),
                        "processed_at": datetime.now(timezone.utc).isoformat(),
                        "created_at": datetime.now(timezone.utc).isoformat()
                    }
                )
                log_with_context(
                    logging.INFO,
                    "Update ID registered for deduplication",
                    action="deduplication_register"
                )
            except Exception as e:
                log_with_context(
                    logging.WARNING,
                    "Error in deduplication check",
                    action="deduplication_check",
                    error_type=type(e).__name__,
                    error_message=str(e)
                )
                # Continue processing even if deduplication check fails

        # Check for callback query (button press)
        callback_query = webhook_data.get("callback_query")
        if callback_query:
            # Extract user info from callback query
            user_info = callback_query.get("from", {})
            RequestContext.set('user_id', str(user_info.get("id", "")))
            RequestContext.set('username', user_info.get("username", ""))

            log_with_context(
                logging.INFO,
                "Processing callback query",
                action="callback_query_routing"
            )
            handle_callback_query(callback_query)
            return {
                "statusCode": 200,
                "body": json.dumps({"message": "Callback query processed"})
            }

        # Extract message from webhook payload
        message = webhook_data.get("message")
        if not message:
            log_with_context(
                logging.WARNING,
                "Webhook missing message payload",
                action="message_extraction",
                outcome="missing_message"
            )
            return {
                "statusCode": 200,
                "body": json.dumps({"message": "Not a message update"})
            }

        # Extract message details and add to context
        chat_id = message.get("chat", {}).get("id")
        user_id = message.get("from", {}).get("id")
        username = message.get("from", {}).get("username", "")
        text = message.get("text", "")

        RequestContext.set('user_id', str(user_id) if user_id else "")
        RequestContext.set('chat_id', str(chat_id) if chat_id else "")
        RequestContext.set('username', username)
        RequestContext.set('message_id', str(message.get("message_id", "")))

        log_with_context(
            logging.INFO,
            "Message extracted from webhook",
            action="message_extraction",
            has_text=bool(text),
            text_preview=text[:50] if text else None
        )

        if not chat_id:
            log_with_context(
                logging.WARNING,
                "Message missing chat_id",
                action="validation",
                outcome="invalid_message"
            )
            return {
                "statusCode": 200,
                "body": json.dumps({"message": "Invalid message format"})
            }

        # Check for file attachments first
        file_type, file_info = detect_file_in_message(message)

        if file_type and file_info:
            # Handle file upload
            RequestContext.set('file_type', file_type)
            RequestContext.set('file_size_bytes', file_info.get('file_size', 0))

            log_with_context(
                logging.INFO,
                "File upload detected",
                action="file_detection",
                file_name=file_info.get('file_name', 'unknown')
            )

            handle_file_upload(chat_id, user_id, username, file_type, file_info)

            duration_ms = (time.time() - start_time) * 1000
            log_with_context(
                logging.INFO,
                "File upload processed",
                action="lambda_completion",
                outcome="success",
                duration_ms=duration_ms
            )

            return {
                "statusCode": 200,
                "body": json.dumps({
                    "message": "File processed",
                    "file_type": file_type
                })
            }

        # Handle text messages/commands
        if text:
            RequestContext.set('command', text.split()[0] if text else "")

            log_with_context(
                logging.INFO,
                "Text message received",
                action="message_routing"
            )

            handle_message(text, chat_id, user_id, username)

            duration_ms = (time.time() - start_time) * 1000
            log_with_context(
                logging.INFO,
                "Text message processed",
                action="lambda_completion",
                outcome="success",
                duration_ms=duration_ms
            )

            return {
                "statusCode": 200,
                "body": json.dumps({
                    "message": "Message processed successfully",
                    "user_id": user_id,
                    "command": text.split()[0] if text else ""
                })
            }

        # Message has neither text nor file
        log_with_context(
            logging.WARNING,
            "Unsupported message type",
            action="message_validation",
            outcome="unsupported"
        )

        send_message(chat_id, "I can only process text commands or file uploads (photos, videos, documents).")
        return {
            "statusCode": 200,
            "body": json.dumps({"message": "Unsupported message type"})
        }

    except Exception as e:
        duration_ms = (time.time() - start_time) * 1000
        log_with_context(
            logging.ERROR,
            "Lambda execution failed",
            action="lambda_completion",
            outcome="error",
            error_type=type(e).__name__,
            error_message=str(e),
            duration_ms=duration_ms
        )

        return {
            "statusCode": 500,
            "body": json.dumps({
                "error": "Internal server error",
                "details": str(e)
            })
        }
    finally:
        RequestContext.clear()