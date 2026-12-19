# ===========================================================================================================================================
#                                         Data Shield: Automated Incremental Backup System
# ===========================================================================================================================================
# Project Name : Data Shield: Automated Incremental Backup System
#                with Scheduling, Zip Archiving and Email Alerts
#
# Author       : Balraj Jagtap
# Date         : 19 December 2026
#
# Description  :
# This project automatically backs up a source folder at a fixed
# time interval. It copies only new or changed files (detected using
# MD5 hash comparison), skips unwanted file extensions, and creates a
# timestamped zip archive of every backup. Old zips are removed using
# a retention limit. Each run is recorded in a log file and a CSV
# history, and an email report with the log and zip attached is sent
# through Gmail SMTP. Email credentials are read from environment
# variables. A backup can be restored from any zip file, and past
# backups can be viewed from the command line.
#
# ===========================================================================================================================================

import sys
import os
import time
import glob
import schedule
import shutil
import hashlib
import zipfile
import logging
import smtplib
import ssl
from email.message import EmailMessage


BACKUP_NAME = "DataShieldBackup"
DEFAULT_IGNORE_EXTENSIONS = {'.tmp', '.log', '.exe'}

# How many zip files to keep. Older ones are deleted after each backup.
# Override with the BACKUP_KEEP_ZIPS environment variable.
DEFAULT_KEEP_ZIPS = 5


# ---------------------- LOGGER SETUP ----------------------

# Creates a new timestamped log file in the logs folder and returns its path.
def setup_logger():
    os.makedirs("logs", exist_ok=True)

    log_filename = time.strftime("logs/backup_%Y-%m-%d_%H-%M-%S.log")

    logging.basicConfig(
        filename=log_filename,
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        force=True
    )

    return log_filename


# ---------------------- ZIP CREATION ----------------------

# Zips the given folder into a timestamped .zip file and returns its name.
def make_zip(folder):
    timestamp = time.strftime("%Y-%m-%d_%H-%M-%S")
    zip_name = folder + "_" + timestamp + ".zip"

    with zipfile.ZipFile(zip_name, 'w', zipfile.ZIP_DEFLATED) as zobj:
        for root, dirs, files in os.walk(folder):
            for file in files:
                full_path = os.path.join(root, file)
                relative_path = os.path.relpath(full_path, folder)
                zobj.write(full_path, relative_path)

    return zip_name


# ---------------------- ZIP RETENTION ----------------------

# Reads how many zips to keep from the environment, falling back to the default.
def get_keep_zips():
    value = os.environ.get("BACKUP_KEEP_ZIPS")

    if value is None:
        return DEFAULT_KEEP_ZIPS

    if value.isdigit() and int(value) >= 1:
        return int(value)

    logging.warning(
        f"Invalid BACKUP_KEEP_ZIPS value '{value}', using {DEFAULT_KEEP_ZIPS}"
    )
    return DEFAULT_KEEP_ZIPS


# Deletes the oldest zips, keeping only the newest 'keep'. Returns how many were removed.
def cleanup_old_zips(folder, keep):
    # Timestamp is part of the name, so sorting by name sorts by time.
    zips = sorted(glob.glob(folder + "_*.zip"))
    old_zips = zips[:-keep] if len(zips) > keep else []

    for old_zip in old_zips:
        try:
            os.remove(old_zip)
            logging.info(f"Old zip removed: {old_zip}")
        except Exception as e:
            logging.error(f"Could not remove old zip {old_zip}: {str(e)}")

    return len(old_zips)


# ---------------------- HASH FUNCTION ----------------------

# Returns the MD5 hash of a file, used to detect whether it has changed.
def calculate_hash(path):
    hobj = hashlib.md5()

    with open(path, "rb") as fobj:
        while True:
            data = fobj.read(1024)
            if not data:
                break
            hobj.update(data)

    return hobj.hexdigest()


# ---------------------- IGNORE EXTENSIONS ----------------------

# Returns True if the file's extension is in the ignore list.
def should_ignore(file_name, ignore_extensions):
    _, ext = os.path.splitext(file_name)
    return ext.lower() in ignore_extensions


# ---------------------- BACKUP FILES ----------------------

# Copies new or changed files from source to destination.
# Returns (list of copied files, number of errors).
def backup_files(source, destination, ignore_extensions):
    copied_files = []
    error_count = 0

    try:
        os.makedirs(destination, exist_ok=True)

        for root, dirs, files in os.walk(source):
            for file in files:

                if should_ignore(file, ignore_extensions):
                    logging.info(f"Ignored file: {file}")
                    continue

                src_path = os.path.join(root, file)
                relative_path = os.path.relpath(src_path, source)
                dest_path = os.path.join(destination, relative_path)

                os.makedirs(os.path.dirname(dest_path), exist_ok=True)

                try:
                    if (not os.path.exists(dest_path) or
                            calculate_hash(src_path) != calculate_hash(dest_path)):

                        shutil.copy2(src_path, dest_path)
                        copied_files.append(relative_path)
                        logging.info(f"File Copied: {relative_path}")

                except Exception as e:
                    error_count += 1
                    logging.error(f"Error copying {relative_path}: {str(e)}")

    except Exception as e:
        error_count += 1
        logging.critical(f"Backup process failed: {str(e)}")

    return copied_files, error_count


# ---------------------- EMAIL NOTIFICATION ----------------------

# Reads email settings from environment variables.
# Returns (sender, password, receiver), or None if any is missing.
def get_email_config():
    sender = os.environ.get("BACKUP_EMAIL_SENDER")
    password = os.environ.get("BACKUP_EMAIL_PASSWORD")
    receiver = os.environ.get("BACKUP_EMAIL_RECEIVER")

    if not (sender and password and receiver):
        return None

    return sender, password, receiver


# Sends an email with attachments through Gmail SMTP. Returns True on success, False on failure.
def send_email_notification(sender_email, sender_password, receiver_email,
                            subject, body, attachments):
    try:
        msg = EmailMessage()
        msg["From"] = sender_email
        msg["To"] = receiver_email
        msg["Subject"] = subject
        msg.set_content(body)

        for file_path in attachments:
            with open(file_path, "rb") as f:
                file_data = f.read()
                file_name = os.path.basename(file_path)

            msg.add_attachment(file_data,
                               maintype="application",
                               subtype="octet-stream",
                               filename=file_name)

        context = ssl.create_default_context()

        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
            server.login(sender_email, sender_password)
            server.send_message(msg)

        logging.info("Email notification sent successfully")
        return True

    except Exception as e:
        logging.error(f"Email sending failed: {str(e)}")
        return False


# Sends a notification using the environment-variable email settings. Returns True/False.
def notify(subject, body, attachments):
    config = get_email_config()

    if config is None:
        logging.warning(
            "Email not configured. Set BACKUP_EMAIL_SENDER, "
            "BACKUP_EMAIL_PASSWORD and BACKUP_EMAIL_RECEIVER."
        )
        return False

    sender_email, sender_password, receiver_email = config
    return send_email_notification(sender_email, sender_password,
                                   receiver_email, subject, body, attachments)


# ---------------------- BACKUP HISTORY ----------------------

# Appends one row (date, files copied, zip size in KB) to backup_history.csv.
def update_backup_history(date, file_count, zip_filename):
    history_file = "backup_history.csv"

    zip_size = os.path.getsize(zip_filename)
    zip_size_kb = round(zip_size / 1024, 2)

    if not os.path.exists(history_file):
        with open(history_file, "w") as f:
            f.write("Date,FilesCopied,ZipSize(KB)\n")

    with open(history_file, "a") as f:
        f.write(f"{date},{file_count},{zip_size_kb}\n")


# Prints the backup history as a table.
def display_history():
    history_file = "backup_history.csv"

    if not os.path.exists(history_file):
        print("No backup history found.")
        return

    print("-" * 60)
    print(f"{'Date':<25} {'Files':<10} {'Zip Size (KB)':<15}")
    print("-" * 60)

    with open(history_file, "r") as f:
        next(f)
        for line in f:
            date, files, size = line.strip().split(",")
            print(f"{date:<25} {files:<10} {size:<15}")

    print("-" * 60)


# ---------------------- BACKUP START FUNCTION ----------------------

# Runs one full backup: copy files, zip, update history, clean old zips, send email.
def data_shield_start(source="Data", ignore_extensions=None):

    if ignore_extensions is None:
        ignore_extensions = set(DEFAULT_IGNORE_EXTENSIONS)

    border = "-" * 50

    log_file = setup_logger()

    print(border)
    print("Backup Process started at :", time.ctime())
    print(border)

    logging.info("Backup Process Started")

    backup_date = time.strftime("%Y-%m-%d %H:%M:%S")

    try:
        if not os.path.isdir(source):
            raise FileNotFoundError(f"Source folder not found: {source}")

        files, error_count = backup_files(source, BACKUP_NAME, ignore_extensions)
        zip_file = make_zip(BACKUP_NAME)

        update_backup_history(backup_date, len(files), zip_file)

        removed = cleanup_old_zips(BACKUP_NAME, get_keep_zips())

        logging.info(f"Total Files Copied: {len(files)}")
        logging.info(f"Errors: {error_count}")
        logging.info(f"Zip File Created: {zip_file}")
        logging.info(f"Old zips removed: {removed}")

        if error_count == 0:
            status = "Completed Successfully"
        else:
            status = f"Completed with {error_count} error(s)"

        subject = f"Backup {status}"

        body = f"""
Backup {status.lower()}.

Start Time: {backup_date}
Files Copied: {len(files)}
Errors: {error_count}
Zip File: {zip_file}

See the attached log file for details.
"""

        email_sent = notify(subject, body, [log_file, zip_file])

        print(border)
        print(f"Backup {status.lower()}")
        print("Files copied :", len(files))
        print("Errors :", error_count)
        print("Zip file created :", zip_file)
        print("Old zips removed :", removed)
        if email_sent:
            print("Email sent successfully")
        else:
            print("Email NOT sent. Check the log file.")
        print(border)

    except Exception as e:
        logging.critical(f"Fatal Error: {str(e)}")
        print("Error occurred. Check log file.")

        body = f"""
Backup FAILED.

Start Time: {backup_date}
Error: {str(e)}

See the attached log file for details.
"""
        notify("Backup Failed", body, [log_file])


# ---------------------- RESTORE FUNCTION ----------------------

# Extracts a backup zip file into the destination folder.
def restore_backup(zip_filename, destination):

    log_file = setup_logger()
    logging.info("Restore Process Started")

    try:
        if not os.path.exists(zip_filename):
            print("Zip file does not exist.")
            return

        os.makedirs(destination, exist_ok=True)

        with zipfile.ZipFile(zip_filename, 'r') as zobj:
            zobj.extractall(destination)

        print("Backup restored successfully to:", destination)
        logging.info(f"Backup restored from {zip_filename} to {destination}")
        print("Log file created:", log_file)

    except Exception as e:
        logging.error(f"Restore failed: {str(e)}")
        print("Restore failed. Check log file.")


# ---------------------- MAIN FUNCTION ----------------------

# Parses command-line arguments and runs backup, restore, history or help.
def main():

    border = "-" * 50
    print(border)
    print("---------- Data Shield System ----------")
    print(border)

    if len(sys.argv) == 2 and sys.argv[1] in ("--h", "--H"):
        print("Usage:")
        print("Backup  : python Script.py <interval_minutes> <source_folder> [.ext1 .ext2]")
        print("          (runs one backup immediately, then repeats every <interval_minutes>)")
        print("Restore : python Script.py --restore <zip_file> <destination>")
        print("History : python Script.py --history")
        print()
        print("Email settings (environment variables):")
        print("  BACKUP_EMAIL_SENDER, BACKUP_EMAIL_PASSWORD, BACKUP_EMAIL_RECEIVER")
        print("Optional:")
        print(f"  BACKUP_KEEP_ZIPS  number of zip files to keep (default {DEFAULT_KEEP_ZIPS})")

    elif len(sys.argv) == 2 and sys.argv[1] == "--history":
        display_history()

    elif len(sys.argv) == 4 and sys.argv[1] == "--restore":
        zip_file = sys.argv[2]
        destination = sys.argv[3]
        print("Starting Restore Process...")
        restore_backup(zip_file, destination)

    elif len(sys.argv) >= 3 and sys.argv[1].isdigit():

        time_interval = int(sys.argv[1])
        source_directory = sys.argv[2]

        if time_interval < 1:
            print("Interval must be at least 1 minute.")
            return

        ignore_extensions = set(DEFAULT_IGNORE_EXTENSIONS)

        if len(sys.argv) > 3:
            user_ext = sys.argv[3:]
            ignore_extensions.update(
                ext if ext.startswith('.') else '.' + ext
                for ext in user_ext
            )

        if get_email_config() is None:
            print("Warning: email is not configured, notifications will be skipped.")
            print("Run with --h to see the required environment variables.")

        print(border)
        print("Data Shield System started successfully")
        print(f"Backing up every {time_interval} minute(s). Press Ctrl + C to stop")
        print(border)

        # Run the first backup right away instead of waiting for the interval.
        data_shield_start(source_directory, ignore_extensions)

        schedule.every(time_interval).minutes.do(
            data_shield_start,
            source_directory,
            ignore_extensions
        )

        try:
            while True:
                schedule.run_pending()
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nData Shield System stopped.")

    else:
        print("Invalid arguments. Use --h for help.")


if __name__ == "__main__":
    main()


# HOW TO USE

# Set email settings first (Gmail app password, not your normal password)
#   Linux/macOS:
#     export BACKUP_EMAIL_SENDER="you@gmail.com"
#     export BACKUP_EMAIL_PASSWORD="your_app_password"
#     export BACKUP_EMAIL_RECEIVER="receiver@gmail.com"
#     export BACKUP_KEEP_ZIPS=5        (optional)
#   Windows (PowerShell):
#     $env:BACKUP_EMAIL_SENDER="you@gmail.com"
#     $env:BACKUP_EMAIL_PASSWORD="your_app_password"
#     $env:BACKUP_EMAIL_RECEIVER="receiver@gmail.com"

# Start Backup every 5 minutes (default ignore)
#python Script.py 5 Data

# Start Backup (custom ignore)
#python Script.py 5 Data .jpg .mp4

# Restore
#python Script.py --restore DataShieldBackup_2026-03-05_10-00-00.zip RestoredData

# View Backup History
#python Script.py --history
