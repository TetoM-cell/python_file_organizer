# 📂 Python File Organizer Pro

A robust, intelligent, and safe automated file organization tool built with Python. This script helps you declutter your directories by automatically categorizing files into logical folders while preserving important project structures and providing a safety net through a rollback system.

---

## ✨ Key Features

- **🧠 Intelligent Categorization**: Automatically groups files into categories (Documents, Images, Code, etc.) based on their extensions.
- **🛡️ Project Awareness**: Detects and skips software project folders (e.g., Git repos, Node.js projects, Python virtual environments) to ensure your development workspaces remain intact.
- **📉 Dry Run Mode**: Provides a detailed preview of all planned file moves before any physical changes are made.
- **↩️ One-Click Rollback**: Easily undo the last organization session if you're not satisfied with the results.
- **⚠️ Safety First**: 
  - Handles filename collisions by appending timestamps.
  - Quarantines files that encounter permission or system errors.
  - Safely handles long paths and symbolic links.
- **⚙️ Fully Configurable**: Customize file categories, project indicators, and directory paths via an external `config.json` file.
- **📝 Detailed Logging**: Maintains a comprehensive JSON log of every operation for transparency and rollback support.

---

## 🚀 Getting Started

### Prerequisites

- Python 3.6 or higher.
- No external dependencies required! (Uses standard libraries like `pathlib`, `shutil`, and `argparse`).

### Installation

1. Clone or download this repository.
2. Open your terminal/command prompt and navigate to the project folder.

---

## 📖 Usage

Run the script from the command line using:

```powershell
python file_organizer.py [OPTIONS]
```

### Command-Line Arguments

| Argument | Description |
| :--- | :--- |
| `--source` | Specify the folder to organize (Default: current directory). |
| `--destination` | Specify where to move organized files (Default: `./organized`). |
| `--dry-run` | Preview the organization without moving any files. |
| `--rollback` | Undo the most recent organization session. |
| `--config` | Path to a custom configuration JSON file. |

### Examples

**1. Preview organization in the current folder:**
```powershell
python file_organizer.py --dry-run
```

**2. Organize a specific downloads folder:**
```powershell
python file_organizer.py --source "C:/Users/Name/Downloads" --destination "C:/Users/Name/Sorted"
```

**3. Rollback the last operation:**
```powershell
python file_organizer.py --rollback
```

---

## 🛠️ Configuration

On the first run, the script generates a `config.json` file. You can modify this file to suit your needs:

```json
{
    "file_categories": {
        "Documents": [".pdf", ".docx", ".txt"],
        "Media": [".jpg", ".mp4", ".mp3"],
        "Code": [".py", ".js", ".html"]
    },
    "project_indicators": {
        "files": ["package.json", "requirements.txt"],
        "dirs": [".git", "node_modules"]
    },
    "settings": {
        "dry_run": true,
        "log_file": "organization_log.json"
    }
}
```

- **file_categories**: Add or remove extensions to customize how files are grouped.
- **project_indicators**: Define files or directories that signal a folder should be treated as a "Project" and skipped.
- **settings**: Default paths and operational flags.

---

## 🛡️ Safety & Error Handling

- **Duplicate Handling**: If `report.pdf` already exists in the destination, the script will move the new file as `report_20231027_120000.pdf`.
- **Quarantine**: If a file is locked or permission is denied, it is moved to a `./quarantine` folder, and the error is logged in `errors.log`.
- **System Files**: Hidden files (starting with `.`) and system files are handled separately to prevent accidental system breakage.

---

## 👨‍💻 Development & Testing

The script includes a built-in test dataset generator for developers. To generate a dummy folder structure for testing:

1. Open `file_organizer.py`.
2. Call `create_test_dataset("test_folder")` within the script or a testing environment.
3. Use `validate_organization()` to verify the results of your changes.

---

## 📜 License

This project is open-source and available under the [MIT License](LICENSE).
