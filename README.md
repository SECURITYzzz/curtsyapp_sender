[Русская версия](README.ru.md)

# Curtsyapp Sender

Automated message sender for the Curtsyapp marketplace with a Tkinter GUI, async networking, and proxy rotation.

## Features

- **GUI interface** — configure message text, cookies, and proxy list through a desktop window
- **Async message sending** — concurrent page processing and message delivery via `aiohttp`
- **Proxy rotation** — random proxy selection with automatic removal after repeated failures
- **Rate limit handling** — automatic pause and retry on 429 / 500 responses with exponential backoff
- **Seller blacklist** — SQLite-based tracking to avoid sending duplicate messages
- **Settings persistence** — save and restore session configuration to JSON

## Project Structure

```
curtsyapp_sender/
├── main.py                 # Tkinter GUI application entry point
├── curtsyapp_sender.py     # Core async sender logic (proxy, retry, messaging)
├── db.py                   # Async SQLite database wrapper (blacklist)
├── utils.py            # Path utilities and safe data access helpers
├── settings/
│   └── settings.json       # Persisted user settings (auto-created)
├── blacklist/
│   └── blacklist.db        # SQLite blacklist database (auto-created)
├── requirements.txt        # Python dependencies
└── .gitignore
```

## Installation

```bash
git clone <repository-url>
cd curtsyapp_sender
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

## Usage

```bash
python main.py
```

1. Enter the message text
2. Paste your authentication cookie
3. Select a proxy file
4. Click **Start**

## Configuration

| Field | Description |
|-------|-------------|
| Message | Message template with optional placeholders (see below) |
| Cookie | Authentication cookie string from the browser session |
| Proxy | Text file with one `host:port` or `user:pass@host:port` proxy per line |

## Message Placeholders

Use these placeholders in the message template — only the fields present in the template are fetched:

| Placeholder | Description |
|-------------|-------------|
| `{name}` | Seller's full name |
| `{title}` | Item title |
| `{price}` | Item price |
| `{photo}` | Item owner's avatar URL |
| `{item_url}` | Direct link to the item |
| `{item_id}` | Item ID |

Example: `Hi {name}, I'm interested in your item: {item_url}`

## Building Executable

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --icon=icon.ico main.py
```

The executable will be in the `dist/` directory.
