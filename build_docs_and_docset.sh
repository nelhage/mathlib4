#!/usr/bin/env bash
# Build Mathlib4 documentation and convert to Dash docset

set -e

echo "======================================"
echo "Mathlib4 Documentation & Docset Builder"
echo "======================================"
echo ""

# Check if we're in the mathlib4_docs repository or mathlib4
if [ -f "lakefile.toml" ] || [ -f "lakefile.lean" ]; then
    REPO_DIR="$(pwd)"
else
    echo "Error: Not in a mathlib4 or mathlib4_docs directory"
    exit 1
fi

# Add elan to PATH
export PATH="$HOME/.elan/bin:$PATH"

echo "Step 1: Checking Lean installation..."
if ! command -v lake &> /dev/null; then
    echo "Error: Lake not found. Please install Lean/elan first."
    echo "Run: curl https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -sSf | sh"
    exit 1
fi

echo "✓ Lake version: $(lake --version)"
echo ""

# If we're in mathlib4, suggest using mathlib4_docs
if [ -d "Mathlib" ] && [ ! -d "../mathlib4_docs" ]; then
    echo "Note: For building documentation, you should use the mathlib4_docs repository."
    echo "Clone it with: git clone https://github.com/leanprover-community/mathlib4_docs.git ../mathlib4_docs"
    echo "Then run this script from that directory."
    echo ""
    read -p "Continue anyway? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

echo "Step 2: Downloading cached build files..."
echo "(This may take several minutes)"
lake exe cache get || {
    echo "Warning: Failed to get cache. Documentation build will take much longer."
}
echo ""

echo "Step 3: Building documentation..."
echo "(This may take 20+ minutes on first run)"
lake build Mathlib:docs || {
    echo "Error: Documentation build failed"
    exit 1
}
echo ""

echo "Step 4: Locating documentation output..."
DOC_DIR=".lake/build/doc"

if [ ! -d "$DOC_DIR" ]; then
    echo "Error: Documentation directory not found at $DOC_DIR"
    exit 1
fi

echo "✓ Documentation found at: $DOC_DIR"
echo ""

echo "Step 5: Converting to Dash docset..."

# Find the converter script
CONVERTER="$REPO_DIR/build_mathlib_docset.py"
if [ ! -f "$CONVERTER" ]; then
    # Try looking in mathlib4 directory
    CONVERTER="$(dirname "$REPO_DIR")/mathlib4/build_mathlib_docset.py"
fi

if [ ! -f "$CONVERTER" ]; then
    echo "Error: Converter script not found"
    echo "Expected at: build_mathlib_docset.py"
    exit 1
fi

python3 "$CONVERTER" "$DOC_DIR" "$(dirname "$REPO_DIR")" || {
    echo "Error: Docset conversion failed"
    exit 1
}

echo ""
echo "======================================"
echo "✓ Build Complete!"
echo "======================================"
echo ""
echo "Your Mathlib4.docset has been created."
echo "To install in Dash:"
echo "  1. Open Dash"
echo "  2. Preferences > Downloads > '+' button"
echo "  3. Select the Mathlib4.docset folder"
echo ""
