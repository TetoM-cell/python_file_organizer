import os
import shutil
import pathlib
import json
import argparse
import sys
from datetime import datetime


# Default Configuration

DEFAULT_CONFIG = {
    "file_categories": {
        "Documents": [".pdf", ".docx", ".doc", ".txt", ".md"],
        "Data Files": [".csv", ".xlsx", ".xls", ".json", ".xml"],
        "Images": [".jpg", ".jpeg", ".png", ".svg", ".gif", ".bmp"],
        "Code": [".py", ".ipynb", ".js", ".java", ".cpp", ".html", ".css"],
        "Archives": [".zip", ".tar", ".gz", ".rar"]
    },
    "project_indicators": {
        "files": ["requirements.txt", "package.json", "setup.py", "pom.xml", "go.mod"],
        "dirs": [".git", ".venv", "node_modules", ".vscode", ".idea"],
        "keywords": ["project", "workspace", "app", "dev", "engine"],
        "min_mixed_files": 3
    },
    "settings": {
        "source_directory": "./",
        "destination_directory": "./organized",
        "quarantine_directory": "./quarantine",
        "dry_run": True,
        "log_file": "organization_log.json",
        "error_log": "errors.log"
    }
}

CONFIG_FILE = "config.json"
current_config = DEFAULT_CONFIG.copy()


# Logging System

# Function to log organization activities with a timestamp.
LOG_FILE = current_config["settings"]["log_file"]

# Function to log organization activities in JSON format for rollback support.
LOG_FILE = current_config["settings"]["log_file"]

def log_event(event_type, source, destination, category, session_id):
    """Writes a structured log entry to the log file."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = {
        "timestamp": timestamp,
        "session_id": session_id,
        "type": event_type,
        "source": str(source),
        "destination": str(destination),
        "category": category
    }
    with open(LOG_FILE, "a") as f:
        f.write(json.dumps(log_entry) + "\n")

def log_message(message):
    """Legacy support for plain text logging if needed, or simple status messages."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = {
        "timestamp": timestamp,
        "type": "info",
        "message": message
    }
    with open(LOG_FILE, "a") as f:
        f.write(json.dumps(log_entry) + "\n")

def log_error(message, details=None):
    """Logs detailed error information to a separate errors.log file."""
    error_log_path = current_config["settings"].get("error_log", "errors.log")
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    error_entry = f"[{timestamp}] ERROR: {message}\n"
    if details:
        error_entry += f"    Details: {details}\n"
    
    with open(error_log_path, "a", encoding="utf-8") as f:
        f.write(error_entry)


# Core Categorization Logic

def get_file_category(file_path):
    """
    Categorizes a file based on its extension or naming conventions.
    
    Args:
        file_path (str or Path): Path to the file.
        
    Returns:
        str: The category name (e.g., 'Documents', 'Images') or 'Uncategorized'.
    """
    try:
        path = pathlib.Path(file_path).resolve()
        
        # 1. Handle Symbolic Links (Safety: don't move links that might break)
        if path.is_symlink():
            return "Symlinks/Shortcuts"

        # 2. Check for empty files
        if path.exists() and path.stat().st_size == 0:
            return "Empty Files"

        # 3. Handle hidden and system files
        # Files starting with '.' are often hidden/config files (e.g., .gitignore, .env)
        if path.name.startswith('.'):
            return "System/Hidden"
            
        # 2. Extract extensions
        # .suffixes gets all extensions (e.g., ['.tar', '.gz'] for file.tar.gz)
        suffixes = [s.lower() for s in path.suffixes]
        
        if not suffixes:
            # File has no extension
            return "Uncategorized"

        # 3. Check for multi-part extension (e.g., .tar.gz) first
        multi_ext = "".join(suffixes)
        
        # 4. Find matching category
        categories = current_config["file_categories"]
        for category, extensions in categories.items():
            # Check if the full extension (like .tar.gz) matches
            if multi_ext in extensions:
                return category
            # Check if any individual suffix matches (fallback)
            for ext in suffixes:
                if ext in extensions:
                    return category
        
        return "Uncategorized"

    except Exception as e:
        log_message(f"Error categorizing file {file_path}: {str(e)}")
        return "Uncategorized"


# File Movement Logic

def move_file_safely(source_path, category, destination_base, session_id):
    """
    Moves a file to its category folder, handling duplicates, long paths, 
    locked files, and moving failed attempts to quarantine.
    """
    source = None
    try:
        # Resolve path to handle long paths on Windows (prepends \\?\)
        # and normalize special characters
        source = pathlib.Path(source_path).resolve()
        
        if not source.exists():
            raise FileNotFoundError(f"Source file not found: {source}")

        # If it's a symlink, we might want to skip it for safety unless specified
        if source.is_symlink():
            log_error(f"Skipping symbolic link: {source.name}")
            return False

        dest_dir = pathlib.Path(destination_base) / category
        dest_dir.mkdir(parents=True, exist_ok=True)
        
        filename = source.name
        destination = dest_dir / filename
        
        # Duplicate handling
        if destination.exists():
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            new_name = f"{source.stem}_{timestamp}{source.suffix}"
            destination = dest_dir / new_name

        # Perform the move
        original_source_str = str(source.absolute())
        shutil.move(str(source), str(destination))
        
        log_event("move", original_source_str, str(destination.absolute()), category, session_id)
        return True

    except PermissionError:
        err = f"Permission Denied / File in use: {source_path}"
        log_error(err)
        handle_quarantine(source, "PermissionError", session_id)
        return False
    except OSError as e:
        # Handles long path issues or special char failures in some environments
        err = f"System error moving {source_path}"
        log_error(err, str(e))
        handle_quarantine(source, e.__class__.__name__, session_id)
        return False
    except Exception as e:
        err = f"Unexpected error with {source_path}"
        log_error(err, str(e))
        handle_quarantine(source, "UnknownError", session_id)
        return False

def handle_quarantine(source_path, reason, session_id):
    """Attempts to move a problematic file to the quarantine folder."""
    if not source_path or not source_path.exists():
        return

    try:
        q_dir = pathlib.Path(current_config["settings"].get("quarantine_directory", "./quarantine"))
        q_dir.mkdir(parents=True, exist_ok=True)
        
        dest = q_dir / f"{reason}_{source_path.name}"
        shutil.move(str(source_path), str(dest))
        
        log_event("quarantine", str(source_path.absolute()), str(dest.absolute()), "Quarantine", session_id)
        log_message(f"File quarantined: {source_path.name} (Reason: {reason})")
    except Exception as e:
        log_error(f"Failed to quarantine {source_path.name}", str(e))


# Configuration Management

def create_default_config():
    """Generates a default config.json file."""
    try:
        with open(CONFIG_FILE, "w") as f:
            json.dump(DEFAULT_CONFIG, f, indent=4)
        log_message(f"Created default configuration: {CONFIG_FILE}")
        return True
    except Exception as e:
        print(f"Error creating default config: {e}")
        return False

def load_config():
    """Loads configuration from JSON file or returns defaults."""
    global current_config
    if not os.path.exists(CONFIG_FILE):
        create_default_config()
        return DEFAULT_CONFIG

    try:
        with open(CONFIG_FILE, "r") as f:
            loaded_config = json.load(f)
        
        # Basic validation: Check if top-level keys exist
        required_keys = ["file_categories", "project_indicators", "settings"]
        if all(key in loaded_config for key in required_keys):
            current_config = loaded_config
            return loaded_config
        else:
            print("Invalid config structure. Using defaults.")
            return DEFAULT_CONFIG
    except Exception as e:
        print(f"Error loading config (using defaults): {e}")
        return DEFAULT_CONFIG


# Rollback System

def rollback_last_operation():
    """Reads the log and undoes the most recent organization session."""
    if not os.path.exists(LOG_FILE):
        print("No log file found. Cannot rollback.")
        return

    try:
        # 1. Read all logs
        with open(LOG_FILE, "r") as f:
            logs = [json.loads(line) for line in f if line.strip()]
        
        # 2. Find the last move session
        move_logs = [log for log in logs if log.get("type") == "move"]
        if not move_logs:
            print("No move operations found in logs to rollback.")
            return

        last_session_id = move_logs[-1].get("session_id")
        session_moves = [log for log in move_logs if log.get("session_id") == last_session_id]

        print(f"\n--- Rollback Started (Session: {last_session_id}) ---")
        print(f"Undoing {len(session_moves)} moves...")

        success_count = 0
        fail_count = 0

        # 3. Perform rollback in REVERSE order
        for move in reversed(session_moves):
            src = pathlib.Path(move["destination"])
            dest = pathlib.Path(move["source"])

            if not src.exists():
                print(f"[FAIL] Could not find file to move back: {src}")
                fail_count += 1
                continue

            try:
                # Create original parent directory if it was deleted
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(src), str(dest))
                print(f"[OK] Restored: {dest.name}")
                log_event("rollback", str(src), str(dest), move["category"], f"rollback_{last_session_id}")
                success_count += 1
            except Exception as e:
                print(f"[FAIL] Error restoring {dest.name}: {e}")
                fail_count += 1

        print(f"\nRollback Complete: {success_count} restored, {fail_count} failed.")
        log_message(f"Rollback of session {last_session_id} completed. Success: {success_count}, Fail: {fail_count}")

    except Exception as e:
        print(f"Error during rollback: {e}")


# Intelligence: Project Detection

def is_project_folder(directory_path):
    """
    Determines if a folder is a software project or workspace that should remain intact.
    """
    try:
        path = pathlib.Path(directory_path)
        if not path.is_dir():
            return False

        # 1. Check for specific project files/directories
        indicators = current_config["project_indicators"]
        for p_file in indicators["files"]:
            if (path / p_file).exists():
                return True
        
        for p_dir in indicators["dirs"]:
            if (path / p_dir).exists():
                return True

        # 2. Check for keywords in folder name
        folder_name_lower = path.name.lower()
        if any(keyword in folder_name_lower for keyword in indicators["keywords"]):
            return True

        # 3. Check for mixed content
        found_categories = set()
        file_count = 0
        for item in path.iterdir():
            if item.is_file():
                cat = get_file_category(item)
                if cat not in ["System/Hidden", "Uncategorized"]:
                    found_categories.add(cat)
                file_count += 1
            
            if len(found_categories) >= 2 and file_count >= indicators["min_mixed_files"]:
                return True

        return False

    except Exception as e:
        log_message(f"Error checking project folder {directory_path}: {e}")
        return False


# Preview / Dry Run Feature

def preview_organization(source_directory):
    """
    Scans the directory and provides a preview of the planned organization.
    
    Args:
        source_directory (str or Path): The folder to scan.
        
    Returns:
        list: A list of dictionaries containing planned moves.
    """
    source_path = pathlib.Path(source_directory)
    planned_moves = []
    category_summary = {}

    if not source_path.exists() or not source_path.is_dir():
        print(f"Error: {source_directory} is not a valid directory.")
        return []

    print(f"\n{'='*60}")
    print(f" PREVIEW: Organizing {source_path.absolute()}")
    print(f"{'='*60}")

    # Scan files (non-recursively)
    for item in source_path.iterdir():
        # Handle Folders
        if item.is_dir():
            if is_project_folder(item):
                print(f"[SKIP] Project folder detected: {item.name}")
                log_message(f"Skipping project folder: {item.name}")
                continue
            # Note: Non-project folders are currently skipped in non-recursive mode 
            # but we could add logic to recurse into them if needed.
            continue

        if item.is_file():
            # Skip the log file and the script itself if they are in the source
            if item.name in [LOG_FILE, "file_organizer.py"]:
                continue
                
            category = get_file_category(item)
            # Use configured destination
            dest_base = pathlib.Path(current_config["settings"]["destination_directory"])
            dest_cat_dir = dest_base / category
            dest_path = dest_cat_dir / item.name
            
            planned_moves.append({
                "source": item,
                "destination": dest_path,
                "category": category
            })
            
            # Update summary count
            category_summary[category] = category_summary.get(category, 0) + 1

    # Print Summary Table
    if not planned_moves:
        print("No files found to organize.")
        return []

    print(f"{'CATEGORY':<20} | {'COUNT':<5}")
    print("-" * 30)
    for cat, count in sorted(category_summary.items()):
        print(f"{cat:<20} | {count:<5}")
    
    print(f"\n{'DETAILED PLAN (EXCERPT)':<40}")
    print("-" * 60)
    # Show up to 10 examples for brevity
    for move in planned_moves[:10]:
        # Safely show destination relative to its own base to avoid ValueError
        dest_display = move['destination']
        try:
            dest_display = f"{category}/{move['source'].name}"
        except:
            pass
        print(f"[{move['category']}] {move['source'].name} -> {dest_display}")
    
    if len(planned_moves) > 10:
        print(f"... and {len(planned_moves) - 10} more files.")
        
    print(f"{'='*60}\n")
    return planned_moves


# Testing & Validation Tools

def create_test_dataset(test_directory):
    """Generates a comprehensive set of files and folders for testing."""
    test_path = pathlib.Path(test_directory)
    test_path.mkdir(parents=True, exist_ok=True)
    
    print(f"Generating test dataset in: {test_path.absolute()}")
    
    # 1. Standard Category Files
    categories = current_config["file_categories"]
    for category, extensions in categories.items():
        for i, ext in enumerate(extensions):
            # Create a few files for each extension
            for j in range(2):
                file_name = f"test_{category.lower().replace(' ', '_')}_{i}_{j}{ext}"
                (test_path / file_name).write_text("dummy content")

    # 2. Mock Project Folder
    project_path = test_path / "mock_project_app"
    project_path.mkdir(exist_ok=True)
    (project_path / "requirements.txt").write_text("python-magic==0.4.15")
    (project_path / "main.py").write_text("print('hello')")
    (project_path / "data.csv").write_text("id,name\n1,test")
    
    # 3. Edge Cases
    # Multi-extension
    (test_path / "archive.tar.gz").write_text("compressed")
    # No extension
    (test_path / "README").write_text("no extension here")
    # Special characters
    (test_path / "special_!@#$%^&().txt").write_text("special chars")
    # Hidden file
    (test_path / ".test_config").write_text("hidden")
    # Empty file (Should go to 'Empty Files' category)
    (test_path / "empty_file.txt").touch()

    print("Test dataset generated successfully (~60+ items).")

def validate_organization(source, destination, log_file):
    """Verifies the results of an organization run against the logs."""
    source_path = pathlib.Path(source)
    dest_base = pathlib.Path(destination)
    log_path = pathlib.Path(log_file)

    if not log_path.exists():
        print("Log file not found. Cannot validate.")
        return

    print(f"\n{'='*60}")
    print(f" VALIDATION REPORT ")
    print(f"{'='*60}")

    try:
        with open(log_path, "r") as f:
            logs = [json.loads(line) for line in f if line.strip()]
        
        # Only check the most recent 'move' session
        move_logs = [log for log in logs if log.get("type") == "move"]
        if not move_logs:
            print("No move operations found to validate.")
            return

        last_session_id = move_logs[-1].get("session_id")
        session_moves = [log for log in move_logs if log.get("session_id") == last_session_id]

        total_checked = len(session_moves)
        success_count = 0
        
        for move in session_moves:
            actual_dest = pathlib.Path(move["destination"])
            if actual_dest.exists():
                success_count += 1
            else:
                print(f"[MISSING] File should be at: {actual_dest}")

        # Check for Project Folders preservation
        # (They should still exist in source)
        project_folders = [item for item in source_path.iterdir() if item.is_dir() and is_project_folder(item)]
        projects_intact = all(item.exists() for item in project_folders)

        accuracy = (success_count / total_checked * 100) if total_checked > 0 else 0
        
        print(f"Files Correctly Located: {success_count}/{total_checked}")
        print(f"Project Folders Intact: {'YES' if projects_intact else 'NO'}")
        print(f"Overall Accuracy:       {accuracy:.2f}%")
        print(f"{'='*60}\n")

    except Exception as e:
        print(f"Error during validation: {e}")


# Main Execution Logic

def main():
    """Main entry point for the file organizer script."""
    parser = argparse.ArgumentParser(description="Automated File Organizer with Intelligence and Rollback support.")
    
    # CLI Arguments
    parser.add_argument("--config", type=str, default="config.json", help="Path to custom config file.")
    parser.add_argument("--dry-run", action="store_true", help="Force dry-run mode (no files moved).")
    parser.add_argument("--rollback", action="store_true", help="Rollback the last organization session.")
    parser.add_argument("--source", type=str, help="Override source directory from config.")
    parser.add_argument("--destination", type=str, help="Override destination directory from config.")
    
    args = parser.parse_args()

    # 1. Configuration Setup
    global CONFIG_FILE
    CONFIG_FILE = args.config
    config = load_config()

    # Override config with CLI arguments if provided
    if args.source:
        config["settings"]["source_directory"] = args.source
    if args.destination:
        config["settings"]["destination_directory"] = args.destination
    if args.dry_run:
        config["settings"]["dry_run"] = True

    # 2. Handle Rollback
    if args.rollback:
        rollback_last_operation()
        sys.exit(0)

    # 3. Welcome Message
    print(f"\n{'='*60}")
    print(f" PYTHON FILE ORGANIZER PRO ")
    print(f"{'='*60}")
    source_dir = config["settings"]["source_directory"]
    dest_dir = config["settings"]["destination_directory"]
    is_dry_run = config["settings"]["dry_run"]
    
    print(f"Source:      {os.path.abspath(source_dir)}")
    print(f"Destination: {os.path.abspath(dest_dir)}")
    print(f"Mode:        {'PREVIEW ONLY (Dry Run)' if is_dry_run else 'LIVE ORGANIZATION'}")
    print(f"{'='*60}\n")

    # 4. Preview / Scannning
    planned_moves = preview_organization(source_dir)
    
    if not planned_moves:
        print("No files found to organize. Check your source path or categories.")
        sys.exit(0)

    # 5. Confirmation and Execution
    if is_dry_run:
        print("Dry run complete. No files were moved.")
        proceed = input("\nWould you like to run the organization FOR REAL now? (y/n): ")
        if proceed.lower() != 'y':
            print("Exiting.")
            sys.exit(0)
        # Disable dry run for this session
        is_dry_run = False

    # Perform actual moves
    session_id = f"run_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    log_message(f"Starting organization session: {session_id}")
    
    print(f"\nOrganizing {len(planned_moves)} files...")
    success_count = 0
    fail_count = 0

    for i, move in enumerate(planned_moves, 1):
        # Primitive progress indicator
        print(f"[{i}/{len(planned_moves)}] ", end="")
        if move_file_safely(move['source'], move['category'], dest_dir, session_id):
            success_count += 1
        else:
            fail_count += 1

    # 6. Final Summary
    print(f"\n{'='*60}")
    print(f" ORGANIZATION SUMMARY ")
    print(f"{'='*60}")
    print(f"Total Files Handled: {len(planned_moves)}")
    print(f"Successfully Moved:  {success_count}")
    print(f"Failed Operations:   {fail_count}")
    print(f"Session ID:          {session_id}")
    print(f"Log File:            {LOG_FILE}")
    print(f"{'='*60}\n")
    
    print("Tip: Use '--rollback' to undo this operation if needed.")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nProcess interrupted by user. Exiting safely.")
        sys.exit(1)
    except Exception as e:
        print(f"\nAn unexpected error occurred: {e}")
        sys.exit(1)
