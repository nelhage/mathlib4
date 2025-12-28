#!/usr/bin/env bash

# Script to build mathlib4 documentation and convert to Dash docset
# Usage: ./build_and_convert.sh [--skip-build] [--output-dir DIR]

set -e  # Exit on error

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Default values
SKIP_BUILD=false
OUTPUT_DIR="."
DOCBUILD_DIR="docbuild"
KEEP_DOCBUILD=false

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        --skip-build)
            SKIP_BUILD=true
            shift
            ;;
        --output-dir)
            OUTPUT_DIR="$2"
            shift 2
            ;;
        --keep-docbuild)
            KEEP_DOCBUILD=true
            shift
            ;;
        --help)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --skip-build        Skip building documentation (use existing build)"
            echo "  --output-dir DIR    Output directory for docset (default: current directory)"
            echo "  --keep-docbuild     Don't delete docbuild directory after conversion"
            echo "  --help              Show this help message"
            exit 0
            ;;
        *)
            echo -e "${RED}Error: Unknown option $1${NC}"
            echo "Use --help for usage information"
            exit 1
            ;;
    esac
done

# Helper functions
info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check prerequisites
check_prerequisites() {
    info "Checking prerequisites..."

    if ! command -v python3 &> /dev/null; then
        error "Python 3 is required but not found"
        exit 1
    fi

    if [ "$SKIP_BUILD" = false ]; then
        if ! command -v lake &> /dev/null; then
            error "Lake (Lean build tool) is not found"
            error "Please install elan and ensure it's in your PATH"
            error "Visit: https://github.com/leanprover/elan"
            exit 1
        fi
        success "Lake found: $(which lake)"
    fi

    success "Prerequisites check passed"
}

# Build documentation
build_documentation() {
    if [ "$SKIP_BUILD" = true ]; then
        warning "Skipping documentation build (--skip-build specified)"
        if [ ! -d "$DOCBUILD_DIR/.lake/build/doc" ]; then
            error "Documentation not found at $DOCBUILD_DIR/.lake/build/doc"
            error "Remove --skip-build flag to build documentation"
            exit 1
        fi
        return
    fi

    info "Setting up docbuild project..."

    # Create docbuild directory
    mkdir -p "$DOCBUILD_DIR"
    cd "$DOCBUILD_DIR"

    # Create lakefile.toml
    info "Creating lakefile.toml..."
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

    # Copy toolchain
    if [ -f "../lean-toolchain" ]; then
        info "Copying lean-toolchain..."
        cp ../lean-toolchain .
    else
        warning "No lean-toolchain file found in parent directory"
    fi

    # Copy packages if they exist
    if [ -d "../.lake/packages" ]; then
        info "Copying existing packages..."
        mkdir -p .lake/packages
        cp -r ../.lake/packages/* .lake/packages/ 2>/dev/null || true
    fi

    # Copy references.bib if it exists
    if [ -f "../docs/references.bib" ]; then
        info "Copying references.bib..."
        mkdir -p docs/
        cp ../docs/references.bib docs/references.bib
    fi

    # Update dependencies
    info "Updating dependencies..."
    MATHLIB_NO_CACHE_ON_UPDATE=1 lake update

    # Try to get cache
    info "Attempting to fetch cached build files..."
    lake exe cache get || warning "Could not fetch cache, build will take longer"

    # Build documentation
    info "Building documentation (this may take 20+ minutes)..."
    info "Building Mathlib docs..."
    lake build Mathlib:docs

    info "Building additional docs..."
    lake build Archive:docs Counterexamples:docs docs:docs 2>/dev/null || warning "Some additional docs failed to build"

    info "Building docs header..."
    lake build Mathlib:docsHeader 2>/dev/null || warning "Docs header failed to build"

    cd ..

    success "Documentation built successfully"
}

# Convert to Dash docset
convert_to_docset() {
    info "Converting documentation to Dash docset..."

    local docs_path="$DOCBUILD_DIR/.lake/build/doc"

    if [ ! -d "$docs_path" ]; then
        error "Documentation directory not found: $docs_path"
        exit 1
    fi

    # Create output directory if it doesn't exist
    mkdir -p "$OUTPUT_DIR"

    # Run Python conversion script
    python3 create_dash_docset.py "$docs_path" "$OUTPUT_DIR"

    success "Docset conversion completed"
}

# Cleanup
cleanup() {
    if [ "$KEEP_DOCBUILD" = false ] && [ -d "$DOCBUILD_DIR" ]; then
        info "Cleaning up docbuild directory..."
        rm -rf "$DOCBUILD_DIR"
        success "Cleanup completed"
    else
        info "Keeping docbuild directory (--keep-docbuild specified or directory doesn't exist)"
    fi
}

# Main execution
main() {
    info "Starting Mathlib4 Dash Docset creation..."
    echo ""

    check_prerequisites
    echo ""

    build_documentation
    echo ""

    convert_to_docset
    echo ""

    cleanup
    echo ""

    success "✓ All done!"
    echo ""
    echo "Your Mathlib4 docset is ready at: ${GREEN}${OUTPUT_DIR}/Mathlib4.docset${NC}"
    echo ""
    echo "To install in Dash:"
    echo "  1. Open Dash"
    echo "  2. Go to Preferences > Docsets"
    echo "  3. Click '+' and select 'Add Local Docset'"
    echo "  4. Navigate to ${OUTPUT_DIR}/Mathlib4.docset"
    echo ""
}

# Run main function
main
