# Adobe Disconnect

[![Tests](https://github.com/osumy/adobe-disconnect/actions/workflows/test.yml/badge.svg)](https://github.com/osumy/adobe-disconnect/actions/workflows/test.yml)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)
![Recorder platform](https://img.shields.io/badge/recorder-Linux-333333?logo=linux&logoColor=white)

Adobe Disconnect finds Adobe Connect recordings in Shahid Beheshti University's learning management system (LMS), plays them in Chromium, and captures video and audio as MP4 files. Operators manage a shared recording queue through Telegram, Bale, or both.

[Quick start](#quick-start) · [Configuration](#configuration) · [Usage](#usage) · [CLI tools](#cli-tools) · [Development](#development)

## Features

- Discover new sessions every two hours and skip previously seen recording links.
- Group sessions by date, number multipart lectures, and parse Persian LMS timestamps.
- Record one session at a time using a dedicated Xvfb display and PulseAudio sink.
- Set global recording defaults and override them for individual courses.
- Save videos locally or publish them to Namasha with playlists, tags, and upload retries.
- Use the standalone Aparat client for video, playlist, user, and comment operations.

> [!IMPORTANT]
> Only record or publish classes you have permission to use. The recorder captures playback in real time. The LMS URLs and page selectors target Shahid Beheshti University.

## Quick start

### 1. Install the recorder dependencies

Use Python 3.11 or later on Linux. On Debian, install Chromium and its matching driver alongside the audio and video tools.

```bash
sudo apt update
sudo apt install git python3 python3-venv ffmpeg xvfb pulseaudio pulseaudio-utils chromium chromium-driver
```

### 2. Set up the project

Run the application as a regular user with access to PulseAudio.

```bash
git clone https://github.com/osumy/adobe-disconnect.git
cd adobe-disconnect
umask 077
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

### 3. Configure a bot

Telegram is the default. Edit `.env` and replace the example values with your bot token and numeric user ID.

```dotenv
BOT_PLATFORM=telegram
TELEGRAM_BOT_TOKEN=replace_with_your_token
TELEGRAM_ALLOWED_USER_IDS=123456789
```

For Bale, set `BOT_PLATFORM=bale` and supply the two `BALE_` variables listed below. For simultaneous polling, set `BOT_PLATFORM=both` and configure both accounts.

### 4. Start the application

```bash
python -m adobe_disconnect
```

Send `/start` in a private chat with your bot. Choose **Add Account**, then **Select Course**. Enter a course title and at least three tags, one per line. The next scan adds newly discovered sessions to the queue.

## Configuration

See [`.env.example`](.env.example) for the complete template.

| Variable | Purpose | Default |
| --- | --- | --- |
| `BOT_PLATFORM` | Select `telegram`, `bale`, or `both` | `telegram` |
| `TELEGRAM_BOT_TOKEN` | Telegram bot token | Required for Telegram |
| `TELEGRAM_ALLOWED_USER_IDS` | Comma-separated Telegram operator IDs | Required for Telegram |
| `BALE_BOT_TOKEN` | Bale bot token | Required for Bale |
| `BALE_ALLOWED_USER_IDS` | Comma-separated Bale operator IDs | Required for Bale |
| `TELEGRAM_API_BASE_URL` | Optional [Telegram API](https://core.telegram.org/bots/api) host | `https://api.telegram.org` |
| `BALE_API_BASE_URL` | Optional [Bale API](https://github.com/balemessenger/bale-bot-samples/blob/master/new_api_example/conversationbot.py) host | `https://tapi.bale.ai` |
| `LMS_ENCRYPTION_KEY` | Optional [Fernet key](https://cryptography.io/en/latest/fernet/) supplied by your secret manager | Local key file |
| `FILES_PATH` | Directory for completed videos | `recordings/` |
| `NAMASHA_USERNAME` | Namasha account name | Empty |
| `NAMASHA_PASSWORD` | Namasha account password | Empty |

**Automatic publishing** starts when both Namasha credentials are set. Leave them empty to keep recordings local.

**Dual mode** requires two distinct bot IDs. Each platform has its own operator list and conversation state. Both bots share the same LMS accounts, database, and recording controls. Run one application instance per database.

> [!WARNING]
> The messaging service receives your LMS password during enrollment. The bot requests deletion of the message and encrypts the password before storage. Restrict access to the service account, key, database, `.env`, `.sessions/`, and backups. Use only trusted API hosts because they receive your bot token.

## Usage

### Manage recordings

| Control | Effect |
| --- | --- |
| **Manage Courses** | View episodes, edit their status, change recording settings, or remove a course assignment. |
| **Stop Recording** | Stop the current capture and pause the shared queue. |
| **Skip Recording** | Return the current episode to the queue and continue with the next course. |
| **Start Recording** | Resume processing pending episodes. |
| **Default Config** | Update the recording defaults using JSON. |
| `/cancel` | Leave the current conversation and return to the menu. |

Each cycle processes at most one episode per course assignment, then waits 30 seconds. A successful capture replaces the temporary file with `<episode_id>.mp4`. Stopping a capture preserves any previous completed file.

### Adjust recording quality

Open **Recording Controls → Default Config** and send a JSON object. These are the [built-in defaults](adobe_disconnect/recording/settings.py).

```json
{
  "resolution": "1280x720",
  "framerate": 5,
  "crf": 30,
  "audio_bitrate": "128k"
}
```

Send only the fields you want to change. To override one course, choose **Manage Courses → Config** for that course. Send `{}` there to restore the global defaults.

## CLI tools

Run commands from the repository root with the virtual environment active.

| Command | Purpose |
| --- | --- |
| `python -m adobe_disconnect.cli.check_db` | Report account counts and episode states without showing passwords or recording URLs. |
| `python -m adobe_disconnect.cli.retry_uploads` | Publish selected recorded or failed episodes that have a local video. |
| `python -m adobe_disconnect.cli.copy_episodes` | Copy course videos into a folder using Jalali dates as filenames. |
| `python -m adobe_disconnect.cli.bulk_upload` | Publish from a local folder, dated links, or links matched to existing episode IDs. |
| `python -m adobe_disconnect.cli.channel_stats CHANNEL` | Count videos on a Namasha channel's playlist page. |

For folder uploads, use names such as `1405-01-16.mp4` or `1405-01-16-part2.mp4`. Link imports accept dates such as `1405-01-16` and `16/01/1405`.

## LMS credentials and database upgrades

The recorder needs the original password to sign in to the LMS. It uses [Fernet authenticated encryption](https://cryptography.io/en/latest/fernet/) for the password field and the temporary enrollment state. This protects the password in a database copy. It does not encrypt usernames, recordings, or the rest of the database.

1. **Before upgrading**, stop any older instance, close other SQLite clients, and make a protected backup of `adobe.db`. Existing backups may still contain plaintext passwords.
2. **Choose the key source** before the first launch. By default the application generates `~/.config/adobe-disconnect/lms.key` under the service user's home directory, with owner-only permissions on Linux. For a managed deployment, provide a persistent `LMS_ENCRYPTION_KEY` generated with `Fernet.generate_key()` instead. The environment value takes precedence.
3. **Start the updated application** with the same working directory. Before polling or scanning, it encrypts legacy text passwords in one SQLite transaction. Existing account IDs, course assignments, and episode records stay intact. Subsequent starts validate encrypted entries without rewriting them.
4. **Back up the key separately** from the database. On another host, restore the original key before starting the service. When using containers, persist the key across deployments.

A missing or incorrect key or an unreadable encrypted value stops startup. Restore the matching key and database. Generating a new key cannot recover old passwords. To run a pre-encryption release again, restore its corresponding pre-upgrade backup.

## Deployment and upgrades

- For a persistent Linux installation, see the [systemd user service](deploy/adobe-disconnect.service). Adjust the paths if your checkout is outside `~/adobe-disconnect`.
- Back up `adobe.db`, local settings, and videos before upgrading. Keep the same working directory to reuse the existing database and `default_recording_config.json`. The legacy `python main.py` entry point remains available.
- Single-bot installations can use the legacy `BOT_TOKEN` and `API_BASE_URL` when the platform-specific token is unset. Select `bale` explicitly for existing Bale deployments and set the matching operator IDs.
- Sign in again to rebuild account-specific cookie caches. The application ignores old pickle session files.

## Project structure

| Module | Responsibility |
| --- | --- |
| [`bot/`](adobe_disconnect/bot) | Platform selection, access controls, conversation handlers, and keyboards |
| [`lms/`](adobe_disconnect/lms) | LMS page parsing, discovery, and episode numbering |
| [`recording/`](adobe_disconnect/recording) | Browser playback, virtual devices, FFmpeg capture, and queue management |
| [`platforms/`](adobe_disconnect/platforms) | Aparat and Namasha clients and account-specific cookies |
| [`storage/`](adobe_disconnect/storage) | SQLAlchemy models and asynchronous SQLite sessions |
| [`cli/`](adobe_disconnect/cli) | Administrative commands and bulk uploads |
| [`upload.py`](adobe_disconnect/upload.py) | Playlist persistence, upload attempts, and status updates |

## Development

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
ruff check .
ruff format --check .
```

The [test suite](tests) uses temporary SQLite databases, simulated bot updates, and mocked HTTP responses. It runs without live credentials. Verifying browser playback, audio capture, and publication requires a Linux host and authorized test accounts.

## Contributing

Keep changes focused and add regression tests for behavior changes. Before submitting a pull request, run the checks above and remove any private URLs, account details, cookies, or recordings from fixtures and logs.
