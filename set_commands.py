#!/usr/bin/env python3
"""
Script to set bot commands in Telegram.
This makes commands appear in the Telegram command menu.
"""

import requests
import sys

# Get bot token from command line or prompt
if len(sys.argv) > 1:
    BOT_TOKEN = sys.argv[1]
else:
    BOT_TOKEN = input("Enter your Telegram Bot Token: ").strip()

TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"

# Define commands to register
commands = [
    {"command": "start", "description": "Start bot and show welcome screen"},
    {"command": "help", "description": "Show all available commands"},
    {"command": "mode", "description": "Set AI persona (usage: /mode wick)"},
    {"command": "clear", "description": "Clear conversation history"},
    {"command": "whoami", "description": "Show current AI mode and stats"},
    {"command": "menu", "description": "Show main menu with quick actions"},
    {"command": "files", "description": "View all uploaded files"},
    {"command": "getfile", "description": "Get download link (usage: /getfile 1)"},
    {"command": "scan", "description": "Scan file with VirusTotal (usage: /scan 1)"},
    {"command": "scanurl", "description": "Scan URL (usage: /scanurl https://...)"},
    {"command": "save", "description": "Save text data (usage: /save text)"},
    {"command": "list", "description": "View all saved text entries"},
    {"command": "delete", "description": "Delete text entry (usage: /delete 1)"},
]

def set_commands():
    """Set the bot commands in Telegram."""
    url = f"{TELEGRAM_API}/setMyCommands"
    
    payload = {
        "commands": commands
    }
    
    try:
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
        
        result = response.json()
        
        if result.get("ok"):
            print("✓ Bot commands set successfully!")
            print("\nRegistered commands:")
            for cmd in commands:
                print(f"  /{cmd['command']} - {cmd['description']}")
            print("\nCommands will now appear in the Telegram command menu (/) in your chat with the bot.")
        else:
            print(f"✗ Failed to set commands: {result}")
            sys.exit(1)
            
    except requests.exceptions.RequestException as e:
        print(f"✗ Error: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    print("Setting Telegram Bot Commands...")
    print("=" * 50)
    set_commands()
