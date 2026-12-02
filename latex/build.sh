#!/bin/bash

# Build script for LaTeX project with abntex2
# This script sets up the necessary environment and compiles the document

echo "=== Building LaTeX Project ==="
echo ""

# Set TEXINPUTS to include the abntex2 directory
# The double slash (//) tells TeX to search recursively in subdirectories
export TEXINPUTS=./abntex2//:

# Clean previous build files (optional - uncomment if you want a fresh build)
# echo "Cleaning previous build files..."
# latexmk -C main.tex

# Build the PDF using latexmk with xelatex
# -xelatex: Use XeLaTeX compiler (required for fontspec and Arial font)
# -interaction=nonstopmode: Don't stop for errors, continue building
# main.tex: The main document file
echo "Compiling main.tex..."
latexmk -xelatex -interaction=nonstopmode main.tex

# Check if the build was successful
if [ $? -eq 0 ]; then
    echo ""
    echo "=== Build Successful! ==="
    echo "PDF generated: main.pdf"
    ls -lh main.pdf
else
    echo ""
    echo "=== Build Failed ==="
    echo "Check the output above for errors"
    exit 1
fi
