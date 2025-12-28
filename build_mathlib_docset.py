#!/usr/bin/env python3
"""
Mathlib4 to Dash Docset Converter

This script converts mathlib4 HTML documentation into a Dash docset format.
It can work with locally built documentation or downloaded HTML files.

Usage:
    python build_mathlib_docset.py <docs_dir> [output_dir]

Arguments:
    docs_dir:   Path to the mathlib4 HTML documentation directory
                (e.g., .lake/build/doc or path to downloaded docs)
    output_dir: Optional output directory for the docset (default: current directory)
"""

import os
import re
import sqlite3
import shutil
import sys
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
import plistlib


class DocParser(HTMLParser):
    """Parse HTML documentation to extract searchable entries."""

    def __init__(self):
        super().__init__()
        self.entries = []
        self.current_entry = None
        self.in_declaration = False
        self.current_text = []

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)

        # Look for declaration elements (adjust based on doc-gen4 structure)
        if 'class' in attrs_dict:
            classes = attrs_dict['class'].split()

            # Definitions, theorems, functions, etc.
            if 'decl' in classes or 'declaration' in classes:
                self.in_declaration = True
                self.current_entry = {
                    'type': self._determine_type(classes),
                    'name': None,
                    'id': attrs_dict.get('id', '')
                }

            # Name elements
            if self.in_declaration and ('decl_name' in classes or 'declaration_name' in classes):
                self.current_text = []

    def handle_data(self, data):
        if self.in_declaration and self.current_text is not None:
            self.current_text.append(data.strip())

    def handle_endtag(self, tag):
        if self.in_declaration:
            if self.current_text:
                name = ' '.join(self.current_text).strip()
                if name and self.current_entry:
                    self.current_entry['name'] = name
                    if self.current_entry['name']:
                        self.entries.append(self.current_entry)
                self.current_text = None

            if tag in ('div', 'section'):
                self.in_declaration = False
                self.current_entry = None

    def _determine_type(self, classes):
        """Determine the Dash entry type from HTML classes."""
        # Map doc-gen4 classes to Dash types
        type_mapping = {
            'theorem': 'Theorem',
            'lemma': 'Lemma',
            'def': 'Definition',
            'axiom': 'Axiom',
            'inductive': 'Type',
            'structure': 'Struct',
            'class': 'Class',
            'instance': 'Instance',
            'abbrev': 'Abbreviation'
        }

        for cls in classes:
            if cls in type_mapping:
                return type_mapping[cls]
        return 'Entry'


class SimpleDocParser(HTMLParser):
    """Simple parser that extracts anchors and headings from documentation."""

    def __init__(self, filepath):
        super().__init__()
        self.filepath = filepath
        self.entries = []
        self.current_heading = None
        self.current_id = None
        self.capture_text = False
        self.text_buffer = []

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)

        # Look for elements with IDs (potential anchors)
        if 'id' in attrs_dict:
            self.current_id = attrs_dict['id']

            # Determine entry type from tag and context
            entry_type = 'Entry'
            if tag in ('h1', 'h2', 'h3', 'h4'):
                entry_type = 'Section'
            elif 'def' in self.current_id or 'definition' in self.current_id:
                entry_type = 'Definition'
            elif 'theorem' in self.current_id or 'lemma' in self.current_id:
                entry_type = 'Theorem'
            elif 'class' in self.current_id or 'structure' in self.current_id:
                entry_type = 'Class'
            elif 'instance' in self.current_id:
                entry_type = 'Instance'

            self.capture_text = True
            self.text_buffer = []

        # Look for declaration markers
        if 'class' in attrs_dict:
            classes = attrs_dict['class'].split()
            if any(c in classes for c in ['decl', 'declaration', 'decl_name']):
                self.capture_text = True

    def handle_data(self, data):
        if self.capture_text:
            text = data.strip()
            if text:
                self.text_buffer.append(text)

    def handle_endtag(self, tag):
        if self.capture_text and self.text_buffer:
            name = ' '.join(self.text_buffer)
            # Clean up the name
            name = re.sub(r'\s+', ' ', name).strip()

            if self.current_id and name and len(name) < 200:
                # Avoid duplicates
                if not any(e['name'] == name and e['anchor'] == self.current_id
                          for e in self.entries):
                    entry_type = self._guess_type(name, self.current_id)
                    self.entries.append({
                        'name': name,
                        'type': entry_type,
                        'anchor': self.current_id
                    })

            self.capture_text = False
            self.text_buffer = []
            self.current_id = None

    def _guess_type(self, name, anchor):
        """Guess the entry type from the name and anchor."""
        name_lower = name.lower()
        anchor_lower = anchor.lower()

        # Check for keywords in name or anchor
        if any(kw in name_lower for kw in ['theorem', 'lemma', 'corollary', 'proposition']):
            return 'Theorem'
        if any(kw in anchor_lower for kw in ['theorem', 'lemma']):
            return 'Theorem'
        if any(kw in name_lower for kw in ['def', 'definition']):
            return 'Definition'
        if any(kw in anchor_lower for kw in ['def.', 'definition']):
            return 'Definition'
        if any(kw in name_lower for kw in ['class', 'typeclass']):
            return 'Class'
        if 'class' in anchor_lower or 'structure' in anchor_lower:
            return 'Class'
        if 'instance' in anchor_lower or 'inst' in anchor_lower:
            return 'Instance'
        if 'axiom' in name_lower or 'axiom' in anchor_lower:
            return 'Axiom'

        # Default types based on patterns
        if name[0].isupper() and '.' in name:
            return 'Module'

        return 'Entry'


def create_info_plist(docset_path, name="Mathlib4"):
    """Create the Info.plist file for the docset."""
    info = {
        'CFBundleIdentifier': f'org.leanprover.{name}',
        'CFBundleName': name,
        'DocSetPlatformFamily': name.lower(),
        'isDashDocset': True,
        'dashIndexFilePath': 'index.html',
        'DashDocSetFamily': 'dashtoc',
        'isJavaScriptEnabled': True,
    }

    plist_path = docset_path / 'Contents' / 'Info.plist'
    with open(plist_path, 'wb') as f:
        plistlib.dump(info, f)
    print(f"Created Info.plist at {plist_path}")


def create_docset_structure(docset_name="Mathlib4"):
    """Create the basic docset directory structure."""
    docset_path = Path(f"{docset_name}.docset")

    # Remove existing docset if present
    if docset_path.exists():
        print(f"Removing existing docset at {docset_path}")
        shutil.rmtree(docset_path)

    # Create directory structure
    contents_path = docset_path / 'Contents'
    resources_path = contents_path / 'Resources'
    documents_path = resources_path / 'Documents'

    documents_path.mkdir(parents=True, exist_ok=True)
    print(f"Created docset structure at {docset_path}")

    return docset_path, documents_path, resources_path


def create_search_index(resources_path):
    """Create the SQLite search index database."""
    db_path = resources_path / 'docSet.dsidx'

    # Remove existing database
    if db_path.exists():
        db_path.unlink()

    # Create database and table
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE searchIndex(
            id INTEGER PRIMARY KEY,
            name TEXT,
            type TEXT,
            path TEXT
        )
    ''')

    cursor.execute('''
        CREATE UNIQUE INDEX anchor ON searchIndex (name, type, path)
    ''')

    conn.commit()
    print(f"Created search index at {db_path}")

    return conn


def copy_documentation(source_dir, dest_dir):
    """Copy HTML documentation files to the docset."""
    source_path = Path(source_dir)

    if not source_path.exists():
        raise FileNotFoundError(f"Documentation directory not found: {source_dir}")

    print(f"Copying documentation from {source_dir} to {dest_dir}...")

    # Copy all files
    for item in source_path.rglob('*'):
        if item.is_file():
            # Calculate relative path
            rel_path = item.relative_to(source_path)
            dest_file = dest_dir / rel_path

            # Create parent directories
            dest_file.parent.mkdir(parents=True, exist_ok=True)

            # Copy file
            shutil.copy2(item, dest_file)

    print(f"Copied documentation files")


def index_html_files(documents_path, conn):
    """Parse HTML files and add entries to the search index."""
    cursor = conn.cursor()
    total_entries = 0

    print("Indexing HTML files...")

    for html_file in documents_path.rglob('*.html'):
        try:
            # Get relative path for the database
            rel_path = html_file.relative_to(documents_path)

            # Read and parse HTML
            with open(html_file, 'r', encoding='utf-8') as f:
                content = f.read()

            parser = SimpleDocParser(str(rel_path))
            parser.feed(content)

            # Add entries to database
            for entry in parser.entries:
                name = entry['name']
                entry_type = entry['type']
                path = f"{rel_path}#{entry['anchor']}"

                try:
                    cursor.execute(
                        'INSERT OR IGNORE INTO searchIndex(name, type, path) VALUES (?, ?, ?)',
                        (name, entry_type, str(path))
                    )
                    if cursor.rowcount > 0:
                        total_entries += 1
                except sqlite3.IntegrityError:
                    pass  # Duplicate entry, skip

            # Also add the file itself as a module/section if it has a reasonable name
            file_stem = html_file.stem
            if file_stem and file_stem != 'index' and not file_stem.startswith('_'):
                # Create a nice display name from the file path
                display_name = file_stem.replace('_', '.')
                try:
                    cursor.execute(
                        'INSERT OR IGNORE INTO searchIndex(name, type, path) VALUES (?, ?, ?)',
                        (display_name, 'Module', str(rel_path))
                    )
                    if cursor.rowcount > 0:
                        total_entries += 1
                except sqlite3.IntegrityError:
                    pass

        except Exception as e:
            print(f"Error processing {html_file}: {e}")
            continue

    conn.commit()
    print(f"Indexed {total_entries} entries from HTML files")


def build_docset(docs_dir, output_dir=None, docset_name="Mathlib4"):
    """Main function to build the Dash docset."""
    print(f"Building {docset_name} docset...")
    print(f"Source documentation: {docs_dir}")

    # Change to output directory if specified
    if output_dir:
        os.chdir(output_dir)
        print(f"Output directory: {output_dir}")

    # Create docset structure
    docset_path, documents_path, resources_path = create_docset_structure(docset_name)

    # Copy documentation
    copy_documentation(docs_dir, documents_path)

    # Create search index
    conn = create_search_index(resources_path)

    # Index HTML files
    index_html_files(documents_path, conn)

    # Close database
    conn.close()

    # Create Info.plist
    create_info_plist(docset_path, docset_name)

    print(f"\n✓ Successfully created {docset_name}.docset")
    print(f"  Location: {docset_path.absolute()}")
    print(f"\nTo use this docset in Dash:")
    print(f"  1. Open Dash")
    print(f"  2. Go to Preferences > Downloads")
    print(f"  3. Click the '+' button and select the .docset folder")

    return docset_path


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        print("\nError: Documentation directory is required")
        sys.exit(1)

    docs_dir = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else None

    try:
        build_docset(docs_dir, output_dir)
    except Exception as e:
        print(f"\nError: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
