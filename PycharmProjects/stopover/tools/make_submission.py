#!/usr/bin/env python3
"""Build the submission ZIP in the required folder structure.

    Nachname-Vorname_Matrikelnummer_Kurs/
        01-Project-management/            project profile, project plans
        02-Requirements/                  requirements, glossary
        03-Architecture-documentation/    system design, diagrams
        04-Implementation/                code documentation (Word), technical debt, git workflow, test report
        Nachname-Vorname_MatrNr_Kurs_Submission_Code/    the complete source code

Usage:
    python tools/make_submission.py --name Mustermann-Max --matr 1234567 --course WEB101
Options:
    --author "Max Mustermann"   name printed in the Word documents (default: derived from --name)
    --out DIR                   where to create the folder and the ZIP (default: ./submission)
    --code-as-zip               put the code folder into the main folder as a ZIP file instead of a folder
    --refresh-docs              regenerate Module-Reference.md and Test-Report.txt before packaging
    --e2e                       with --refresh-docs: also run the browser test (needs Playwright + Chromium)
Without arguments, placeholders (Nachname-Vorname, Matrikelnummer, Kurs) are used.
"""
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
DOC_MAP = {
    "project-management": "01-Project-management",
    "requirements": "02-Requirements",
    "architecture": "03-Architecture-documentation",
    "implementation": "04-Implementation",
}
EXTRA_FOR_IMPLEMENTATION = ["TECHNICAL_DEBT.docx", "GIT_WORKFLOW.docx"]   # Word versions of the Markdown documents
EXCLUDE_DIRS = {".git", ".venv", "venv", "env", "__pycache__", ".pytest_cache", "staticfiles", "node_modules",
                ".idea", ".vscode", "htmlcov", "submission"}
EXCLUDE_FILES = {".env", "db.sqlite3", ".coverage", ".DS_Store"}
TEXT_SUFFIXES = {".md", ".txt", ".csv"}
NAME_RE = re.compile(r"^[\wÄÖÜäöüß.\-]+$")


def replace_tokens_text(path, mapping):
    text = path.read_text(encoding="utf-8")
    for key, value in mapping.items():
        text = text.replace(key, value)
    path.write_text(text, encoding="utf-8")


def replace_tokens_docx(path, mapping):
    """Replace {{AUTHOR}}, {{MATR}}, {{COURSE}} inside a .docx (a ZIP of XML files)."""
    tmp = Path(tempfile.mkstemp(suffix=".docx")[1])
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename.startswith("word/") and item.filename.endswith(".xml"):
                text = data.decode("utf-8")
                for key, value in mapping.items():
                    text = text.replace(key, escape(value))
                data = text.encode("utf-8")
            zout.writestr(item, data)
    shutil.move(str(tmp), path)


def fill_tokens(folder, mapping):
    for path in folder.rglob("*"):
        if path.is_file():
            if path.suffix == ".docx":
                replace_tokens_docx(path, mapping)
            elif path.suffix in TEXT_SUFFIXES and "{{" in path.read_text(encoding="utf-8", errors="ignore"):
                replace_tokens_text(path, mapping)


def ignore_code(directory, names):
    return [n for n in names if n in EXCLUDE_DIRS or n in EXCLUDE_FILES or n.endswith(".pyc")]


def zip_folder(folder, zip_path):
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(folder.rglob("*")):
            z.write(path, path.relative_to(folder.parent).as_posix())


def show_tree(folder, prefix="", depth=0, max_depth=2):
    items = sorted(folder.iterdir(), key=lambda p: (p.is_file(), p.name))
    for i, p in enumerate(items):
        last = i == len(items) - 1
        print(f"{prefix}{'└── ' if last else '├── '}{p.name}{'/' if p.is_dir() else ''}")
        if p.is_dir() and depth < max_depth:
            show_tree(p, prefix + ("    " if last else "│   "), depth + 1, max_depth)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", default="Nachname-Vorname", help="Nachname-Vorname (used in folder names)")
    ap.add_argument("--matr", default="Matrikelnummer", help="matriculation number")
    ap.add_argument("--course", default="Kurs", help="course")
    ap.add_argument("--author", help="display name in the documents, e.g. 'Max Mustermann'")
    ap.add_argument("--out", default="submission")
    ap.add_argument("--code-as-zip", action="store_true")
    ap.add_argument("--refresh-docs", action="store_true")
    ap.add_argument("--e2e", action="store_true")
    a = ap.parse_args()

    for label, value in (("--name", a.name), ("--matr", a.matr), ("--course", a.course)):
        if not NAME_RE.match(value):
            sys.exit(f"{label} contains characters that are not allowed in folder names: {value!r}")
    author = a.author or (" ".join(reversed(a.name.split("-", 1))) if "-" in a.name else a.name)
    mapping = {"{{AUTHOR}}": author, "{{MATR}}": a.matr, "{{COURSE}}": a.course}

    if a.refresh_docs:
        subprocess.check_call([sys.executable, str(ROOT / "tools" / "gen_code_docs.py")])
        if shutil.which("pandoc"):
            subprocess.check_call([sys.executable, str(ROOT / "tools" / "md_to_docx.py")])
        else:
            print("Warning: pandoc not found - the .docx versions of the Markdown documents were not refreshed.")
        subprocess.check_call([sys.executable, str(ROOT / "tools" / "test_report.py")] + (["--e2e"] if a.e2e else []))

    out = Path(a.out).resolve()
    main_name = f"{a.name}_{a.matr}_{a.course}"
    code_name = f"{a.name}_{a.matr}_{a.course}_Submission_Code"
    main_dir = out / main_name
    if main_dir.exists():
        shutil.rmtree(main_dir)
    main_dir.mkdir(parents=True)

    # 01 .. 04: documentation
    for src, dst in DOC_MAP.items():
        if not (ROOT / "docs" / src).exists():
            continue   # Markdown sources stay in the code folder (GitHub shows them); the hand-in gets Word
        shutil.copytree(ROOT / "docs" / src, main_dir / dst, ignore=shutil.ignore_patterns("*.md"))
    for extra in EXTRA_FOR_IMPLEMENTATION:
        shutil.copy2(ROOT / "docs" / extra, main_dir / DOC_MAP["implementation"] / extra)
    fill_tokens(main_dir, mapping)

    code_dir = main_dir / code_name
    shutil.copytree(ROOT, code_dir, ignore=ignore_code)
    fill_tokens(code_dir / "docs", mapping)
    if a.code_as_zip:
        zip_folder(code_dir, main_dir / f"{code_name}.zip")
        shutil.rmtree(code_dir)

    zip_path = out / f"{main_name}.zip"
    if zip_path.exists():
        zip_path.unlink()
    zip_folder(main_dir, zip_path)

    print(f"\nCreated {zip_path}  ({zip_path.stat().st_size / 1024:.0f} KB)\n")
    print(main_name + "/")
    show_tree(main_dir, max_depth=1)
    if "Nachname" in a.name or a.matr == "Matrikelnummer" or a.course == "Kurs":
        print("\nNote: placeholders were used. Run again with --name, --matr and --course to get your real folder names.")


if __name__ == "__main__":
    main()
