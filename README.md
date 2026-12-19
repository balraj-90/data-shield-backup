# Data Shield: Automated Incremental Backup System

A command-line backup tool written in Python. It watches a source folder, copies only the files that are new or changed, packs every backup into a timestamped zip archive, keeps a log and a CSV history of each run, and emails you a report with the log and zip attached.

**Author:** Balraj Jagtap

---

## Table of Contents

1. [Features](#features)
2. [How It Works](#how-it-works)
3. [Project Structure](#project-structure)
4. [Requirements](#requirements)
5. [Installation](#installation)
6. [Email Setup (Gmail)](#email-setup-gmail)
7. [Usage](#usage)
8. [Configuration](#configuration)
9. [Example Output](#example-output)
10. [Generated Files](#generated-files)
11. [Function Reference](#function-reference)
12. [Security Notes](#security-notes)
13. [Known Limitations](#known-limitations)
14. [Future Improvements](#future-improvements)
15. [License](#license)

---

## Features

- **Scheduled backups**: runs one backup immediately, then repeats every N minutes.
- **Incremental copy**: compares MD5 hashes and copies only new or changed files.
- **Extension filter**: skips `.tmp`, `.log` and `.exe` by default, and you can add more from the command line.
- **Zip archives**: every run produces a timestamped `.zip` of the backup folder.
- **Retention limit**: keeps only the newest N zips (default 5) and deletes older ones.
- **Email reports**: sends the result by Gmail with the log file and zip attached.
- **Honest status**: the report says whether the backup succeeded, finished with errors, or failed, and the console shows whether the email was really sent.
- **Logging**: a new timestamped log file is created for every run.
- **Backup history**: each run is recorded in `backup_history.csv` and can be shown as a table.
- **Restore**: extract any backup zip into a folder of your choice.
- **No hardcoded secrets**: email credentials are read from environment variables.

---

## How It Works

```
python Script.py 5 Data
        |
        v
 Run one backup now  ---------------------------+
        |                                       |
        v                                       |
 Walk through the "Data" folder                 |
        |                                       |
        v                                       |
 Skip ignored extensions                        |
        |                                       |
        v                                       |
 New file, or hash differs from backup copy?    |
        |  yes                                  |
        v                                       |
 Copy to DataShieldBackup/ (keeps folders)      |
        |                                       |
        v                                       |
 Zip DataShieldBackup/ -> timestamped .zip      |
        |                                       |
        v                                       |
 Update history CSV, delete old zips            |
        |                                       |
        v                                       |
 Send email report (log + zip attached)         |
        |                                       |
        v                                       |
 Wait N minutes -------- repeat ----------------+
```

1. **Scan**: the source folder is walked recursively.
2. **Filter**: files with an ignored extension are skipped and logged.
3. **Compare**: if a file is missing from the backup folder, or its MD5 hash differs from the stored copy, it is copied with `shutil.copy2` (this keeps timestamps).
4. **Archive**: the whole `DataShieldBackup` folder is zipped with a timestamp in the name.
5. **Record**: the date, number of files copied and zip size are added to `backup_history.csv`.
6. **Clean up**: zips beyond the retention limit are deleted, oldest first.
7. **Notify**: an email is sent with a subject of *Completed Successfully*, *Completed with N error(s)* or *Failed*.

---

## Project Structure

```
DataShield/
├── Script.py          # The complete application
├── README.md          # This file
├── requirements.txt   # Python dependencies
├── LICENSE            # MIT License
└── .gitignore         # Keeps backups, logs and secrets out of Git
```

Folders and files created while running (not committed to Git):

```
logs/                          # One log file per run
DataShieldBackup/              # Mirror of your source folder
DataShieldBackup_<time>.zip    # Zip archives
backup_history.csv             # History of all backups
```

---

## Requirements

- Python 3.8 or newer
- The [`schedule`](https://pypi.org/project/schedule/) library
- A Gmail account with an App Password (only needed for email reports)

Everything else (`os`, `shutil`, `hashlib`, `zipfile`, `logging`, `smtplib`, `ssl`, `email`, `glob`, `time`, `sys`) is part of the Python standard library.

---

## Installation

```bash
# 1. Clone the repository
git clone https://github.com/<your-username>/DataShield.git
cd DataShield

# 2. (Optional) create a virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# 3. Install the dependency
pip install -r requirements.txt
```

---

## Email Setup (Gmail)

Email reports are optional. If the settings below are missing, the tool still runs and prints a warning, and the report is simply skipped.

1. Turn on **2-Step Verification** in your Google account.
2. Create an **App Password** (Google Account > Security > App passwords). Use this 16-character password, not your normal Gmail password.
3. Set the environment variables:

**Linux / macOS**

```bash
export BACKUP_EMAIL_SENDER="you@gmail.com"
export BACKUP_EMAIL_PASSWORD="your_app_password"
export BACKUP_EMAIL_RECEIVER="receiver@gmail.com"
```

**Windows (PowerShell)**

```powershell
$env:BACKUP_EMAIL_SENDER="you@gmail.com"
$env:BACKUP_EMAIL_PASSWORD="your_app_password"
$env:BACKUP_EMAIL_RECEIVER="receiver@gmail.com"
```

> Never write your password inside the script or commit it to GitHub.

---

## Usage

### Show help

```bash
python Script.py --h
```

### Start automatic backups

```bash
python Script.py <interval_minutes> <source_folder> [.ext1 .ext2 ...]
```

| Command | What it does |
|---|---|
| `python Script.py 5 Data` | Back up `Data` now, then every 5 minutes |
| `python Script.py 10 Data .jpg .mp4` | Same, every 10 minutes, also ignoring `.jpg` and `.mp4` |
| `python Script.py 5 Data jpg` | The leading dot is optional |

Press `Ctrl + C` to stop.

### Restore a backup

```bash
python Script.py --restore <zip_file> <destination_folder>
```

Example:

```bash
python Script.py --restore DataShieldBackup_2026-12-19_18-08-50.zip RestoredData
```

### View backup history

```bash
python Script.py --history
```

---

## Configuration

| Setting | Where | Default | Description |
|---|---|---|---|
| `BACKUP_EMAIL_SENDER` | Environment variable | none | Gmail address used to send reports |
| `BACKUP_EMAIL_PASSWORD` | Environment variable | none | Gmail App Password |
| `BACKUP_EMAIL_RECEIVER` | Environment variable | none | Address that receives the reports |
| `BACKUP_KEEP_ZIPS` | Environment variable | `5` | Number of newest zip files to keep |
| `BACKUP_NAME` | `Script.py` constant | `DataShieldBackup` | Name of the backup folder and zip prefix |
| `DEFAULT_IGNORE_EXTENSIONS` | `Script.py` constant | `.tmp .log .exe` | Extensions that are never backed up |

---

## Example Output

```
--------------------------------------------------
---------- Data Shield System ----------
--------------------------------------------------
Data Shield System started successfully
Backing up every 5 minute(s). Press Ctrl + C to stop
--------------------------------------------------
--------------------------------------------------
Backup Process started at : Sat Dec 19 18:08:50 2026
--------------------------------------------------
--------------------------------------------------
Backup completed successfully
Files copied : 2
Errors : 0
Zip file created : DataShieldBackup_2026-12-19_18-08-50.zip
Old zips removed : 0
Email sent successfully
--------------------------------------------------
```

History table (`--history`):

```
------------------------------------------------------------
Date                      Files      Zip Size (KB)
------------------------------------------------------------
2026-12-19 18:08:50       2          0.21
2026-12-19 18:08:54       1          0.22
------------------------------------------------------------
```

---

## Generated Files

**Log file** (`logs/backup_<timestamp>.log`):

```
2026-12-19 18:08:50,101 - INFO - Backup Process Started
2026-12-19 18:08:50,103 - INFO - File Copied: a.txt
2026-12-19 18:08:50,104 - INFO - Ignored file: skip.tmp
2026-12-19 18:08:50,110 - INFO - Total Files Copied: 2
```

**History file** (`backup_history.csv`):

```
Date,FilesCopied,ZipSize(KB)
2026-12-19 18:08:50,2,0.21
```

---

## Function Reference

| Function | Purpose |
|---|---|
| `setup_logger()` | Creates a timestamped log file and returns its path |
| `make_zip(folder)` | Zips a folder into a timestamped archive |
| `get_keep_zips()` | Reads the retention limit from the environment |
| `cleanup_old_zips(folder, keep)` | Deletes the oldest zips beyond the limit |
| `calculate_hash(path)` | Returns the MD5 hash of a file |
| `should_ignore(name, extensions)` | Checks a file against the ignore list |
| `backup_files(source, destination, ignore)` | Copies new or changed files, returns `(copied, errors)` |
| `get_email_config()` | Reads email settings from the environment |
| `send_email_notification(...)` | Sends an email with attachments, returns `True` or `False` |
| `notify(subject, body, attachments)` | Sends a report using the configured settings |
| `update_backup_history(...)` | Adds a row to the history CSV |
| `display_history()` | Prints the history as a table |
| `data_shield_start(source, ignore)` | Runs one complete backup cycle |
| `restore_backup(zip, destination)` | Extracts a backup zip |
| `main()` | Parses command-line arguments and starts the right mode |

---

## Security Notes

- Credentials are read from environment variables, so they never appear in the source code or in Git history.
- `.gitignore` excludes `.env`, logs, backups and your `Data` folder.
- Use a Gmail **App Password**, which can be revoked at any time without changing your main password.
- Only restore zip files you created yourself (see the limitations below).

---

## Known Limitations

- **Deleted files stay in the backup.** If you delete a file from the source folder, its copy remains in `DataShieldBackup` and in later zips.
- **Zips are full snapshots of the mirror.** Each zip contains the whole backup folder, not only the files changed in that run, so zip size grows with your data.
- **Restore does not check paths.** `extractall` can overwrite existing files in the destination, so only restore zips you trust.
- **Hashing is thorough but slow on large data.** Both files are fully hashed on every run, and the read chunk size is small (1 KB).
- **Gmail only.** The SMTP server is fixed to `smtp.gmail.com`.
- **History uses simple CSV parsing.** It assumes the date has no commas.
- **One scheduler.** The tool runs in a terminal window; it is not a system service.

---

## Future Improvements

- Compare file size and modified time before hashing to speed up large backups
- Remove deleted files from the backup folder (mirror mode)
- Validate paths when restoring zips
- Use the `csv` module for the history file
- Configurable SMTP server and a config file
- Run as a background service (systemd, Windows Task Scheduler)
- Encryption of zip archives and cloud upload (Google Drive, S3)

---

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

---

## Author

**Balraj Jagtap**
