# Building Mathlib4 Dash Docset

This guide explains how to build the mathlib4 documentation and convert it to a Dash docset.

## Prerequisites

- [elan](https://github.com/leanprover/elan) (Lean version manager)
- Python 3.6 or later
- Sufficient disk space (~10GB for building documentation)

## Step 1: Install Lean Toolchain

If you don't have elan installed, install it with:

```bash
curl https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -sSf | sh
```

Then restart your shell or run:

```bash
source ~/.elan/env
```

## Step 2: Build Mathlib4 Documentation

The mathlib4 documentation is built using a separate docbuild project. Here's how to do it:

### Method 1: Using the mathlib4_docs repository (Recommended)

```bash
# Clone the mathlib4_docs repository
git clone https://github.com/leanprover-community/mathlib4_docs.git
cd mathlib4_docs

# Copy the toolchain from mathlib4
cp ../mathlib4/lean-toolchain .

# Get cached build files (this speeds up the build significantly)
lake exe cache get

# Build the documentation (this may take 20+ minutes)
lake build Mathlib:docs
```

The documentation will be generated in `.lake/build/doc`.

### Method 2: Create a local docbuild project

```bash
# Create a docbuild directory
mkdir -p docbuild
cd docbuild

# Create lakefile.toml
cat > lakefile.toml << 'EOF'
name = "docbuild"
reservoir = false
version = "0.1.0"
packagesDir = "../.lake/packages"

[[require]]
name = "mathlib"
path = "../"

[[require]]
scope = "leanprover"
name = "doc-gen4"
git = "https://github.com/leanprover/doc-gen4.git"
rev = "main"
EOF

# Copy the toolchain and set up packages
cp ../lean-toolchain .
mkdir -p .lake/packages
cp -r ../.lake/packages/* .lake/packages/ 2>/dev/null || true

# Copy references.bib
mkdir -p docs/
cp ../docs/references.bib docs/references.bib 2>/dev/null || true

# Update dependencies
MATHLIB_NO_CACHE_ON_UPDATE=1 lake update

# Build documentation
lake build Mathlib:docs Archive:docs Counterexamples:docs docs:docs
lake build Mathlib:docsHeader
```

The documentation will be generated in `.lake/build/doc`.

## Step 3: Convert to Dash Docset

Once the documentation is built, use the provided Python script to convert it to a Dash docset:

```bash
# From the mathlib4 repository root
python3 create_dash_docset.py docbuild/.lake/build/doc

# Or if you used mathlib4_docs repository:
python3 create_dash_docset.py path/to/mathlib4_docs/.lake/build/doc
```

This will create a `Mathlib4.docset` directory in the current folder.

### Optional: Specify output directory

```bash
python3 create_dash_docset.py docbuild/.lake/build/doc /path/to/output
```

## Step 4: Install the Docset in Dash

### On macOS with Dash:

1. Open Dash
2. Go to **Preferences** > **Docsets**
3. Click the **+** button at the bottom
4. Select **Add Local Docset**
5. Navigate to and select the `Mathlib4.docset` folder

### On Linux/Windows with Zeal:

1. Open Zeal
2. Go to **Tools** > **Docsets**
3. Click **Add feed**
4. Browse to the `Mathlib4.docset` folder

## Automated Script

For convenience, you can use the provided `build_and_convert.sh` script to automate the entire process:

```bash
./build_and_convert.sh
```

This script will:
1. Create a docbuild project
2. Build the mathlib4 documentation
3. Convert it to a Dash docset
4. Clean up temporary files

## Troubleshooting

### Build takes too long

- Make sure you run `lake exe cache get` to download precompiled files
- Use a machine with multiple CPU cores (the build is parallelized)
- Expect the first build to take 20-60 minutes depending on your hardware

### Out of disk space

- The build process requires significant disk space (~10GB)
- Make sure you have enough free space before starting

### Import errors

- Make sure all dependencies are up to date: `lake update`
- Try cleaning the build: `lake clean`
- Re-fetch the cache: `lake exe cache get!`

### Python script errors

- Ensure you have Python 3.6 or later
- The script uses only standard library modules (no external dependencies needed)

## Dash Docset Format

The created docset follows the standard Dash docset format:

```
Mathlib4.docset/
├── Contents/
│   ├── Info.plist          # Docset metadata
│   └── Resources/
│       ├── docSet.dsidx    # SQLite search index
│       └── Documents/       # HTML documentation
│           ├── index.html
│           └── ...
```

The SQLite index includes entries for:
- Modules
- Theorems and Lemmas
- Definitions and Functions
- Classes and Structures
- Instances
- And other Lean declarations

## References

- [Mathlib4 Documentation](https://leanprover-community.github.io/mathlib4_docs/)
- [Dash Docset Format](https://kapeli.com/docsets)
- [doc-gen4](https://github.com/leanprover/doc-gen4)
