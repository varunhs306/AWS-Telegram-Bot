# Bot Features

## Interactive UI Features

### 1. File List with Action Buttons
- **Command**: `/files`
- **Features**:
  - Paginated list (5 files per page)
  - Each file has three action buttons:
    - **Download** - Get presigned download link
    - **Scan** - Scan file with VirusTotal
    - **Delete** - Delete file with confirmation
  - Navigation buttons for multiple pages
  - Refresh button to reload file list
  - Clean display without emojis
  - Files sorted FIFO (newest first, #1 = latest upload)

### 2. Delete Confirmation Dialog
- When clicking "Delete" button:
  - Shows file name and size
  - Displays "Yes, Delete" and "Cancel" buttons
  - Prevents accidental deletions
  - Returns to file list after action

### 3. Main Menu
- **Command**: `/menu`
- **Quick Actions**:
  - View Files - Opens paginated file list
  - Get Saved Text - Lists all saved text data
  - Delete Text - Instructions for text deletion
  - Help - Shows bot commands and usage

### 4. Upload Progress Updates
- Real-time progress messages during file upload:
  1. "Uploading file..."
  2. "Downloading from Telegram..."
  3. "Uploading to storage..."
  4. "File Uploaded Successfully" (final)
- Uses message editing for smooth UX
- Shows file name and size on completion

### 5. Scan Results with Buttons
- VirusTotal scan results include:
  - Summary (Malicious/Suspicious/Undetected/Clean)
  - Detection details
  - "View Full Report" button linking to VirusTotal
- Works for both file and URL scans
- Clean formatting without emojis

### 6. Menu Callback Actions
From the main menu, buttons trigger:
- `files_refresh` - Opens file list
- `menu_gettext` - Shows saved text entries
- `menu_deletetext` - Instructions for deletion
- `menu_help` - Displays help information

## Command Reference

### File Commands
- `/files` - View all files with action buttons
- `/getfile [number]` - Get download link (also via button)
- `/scan [number]` - Scan file with VirusTotal (also via button)
- `/scanurl [url]` - Scan URL with VirusTotal

### Text Commands
- `/save <data>` - Save text data
- `/list` - View all saved text data
- `/delete <number>` - Delete a text entry
- `/deletealltext` - Delete all saved text

### General Commands
- `/start` - Welcome message and command list
- `/menu` - Interactive main menu
- `/help` - Show help information

## Technical Details

### Inline Keyboard Structure
Buttons use callback queries with structured data:
- `download_{index}` - Download file at index
- `scan_{index}` - Scan file at index
- `delete_confirm_{index}` - Show delete confirmation
- `delete_yes_{index}` - Confirm file deletion
- `delete_no_{index}` - Cancel deletion
- `files_page_{page}` - Navigate to page number
- `files_refresh` - Refresh file list
- `menu_*` - Menu action handlers
- `noop` - No operation (page indicators)

### Callback Query Handler
All button presses are processed through `handle_callback_query()`:
1. Parses callback_data to determine action
2. Answers the callback query (removes loading state)
3. Routes to appropriate handler function
4. Updates or sends new messages as needed

### Progress Update Mechanism
File uploads use message editing:
1. Send initial progress message
2. Store `message_id` from response
3. Edit message at each stage
4. Final edit shows success/error

### No Emoji Policy
All messages throughout the bot are emoji-free:
- File lists show clean filenames and sizes
- Success/error messages use text indicators
- Command responses use markdown formatting
- Focus on clarity and professional appearance

## User Experience Improvements

1. **Reduced Message Spam**: Edit messages instead of sending new ones
2. **Clear Actions**: Buttons replace numbered menu selections
3. **Confirmation Safety**: Delete actions require explicit confirmation
4. **Visual Progress**: Users see upload status in real-time
5. **Easy Navigation**: Pagination handles large file collections
6. **Quick Access**: Main menu provides instant access to key features
7. **Professional Look**: Clean, emoji-free interface

## Future Enhancement Ideas

- [ ] Batch file operations (multi-select)
- [ ] File search and filtering
- [ ] Upload from URL
- [ ] Share files between users
- [ ] File preview thumbnails
- [ ] Scheduled scans
- [ ] Webhook notifications for scan results
- [ ] File encryption toggle
- [ ] Storage quota display
- [ ] File versioning
