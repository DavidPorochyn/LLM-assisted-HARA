#!/bin/bash

# This script creates a Python virtual environment, activates it,
# and installs packages from a requirements.txt file.

echo "Looking for Python..."

# Find a Python 3.12+ command, preferring explicitly versioned ones
# (on macOS, plain python3 is often the older system Python)
PYTHON_CMD=""
for cmd in python3.13 python3.12 python3 python; do
    if command -v "$cmd" &>/dev/null && "$cmd" -c 'import sys; sys.exit(sys.version_info < (3, 12))' &>/dev/null; then
        PYTHON_CMD="$cmd"
        break
    fi
done

if [ -z "$PYTHON_CMD" ]; then
    echo "Error: Python 3.12 or newer is not found on your system."
    echo "Please install Python 3.12+ and try again."
    exit 1
fi

echo "Using: $PYTHON_CMD"

# Create the virtual environment
echo "Creating virtual environment named '.venv'..."
"$PYTHON_CMD" -m venv .venv

if [ $? -ne 0 ]; then
    echo "Error: Failed to create the virtual environment."
    exit 1
fi

# Activate the virtual environment
echo "Activating virtual environment..."
source .venv/bin/activate

# Check if requirements.txt exists
if [ ! -f "requirements.txt" ]; then
    echo "Warning: requirements.txt not found."
    echo "Skipping package installation."
else
    # Install the required packages from requirements.txt
    echo "Installing packages from requirements.txt..."
    pip install -r requirements.txt

    if [ $? -ne 0 ]; then
        echo "Error: Failed to install packages."
        echo "Please check your internet connection and requirements.txt file."
        # Note: We don't exit here, as the environment is still created
        # and the user might want to try installing manually.
    else
        echo "Successfully installed all packages."
    fi
fi

echo ""
echo "Setup complete! To use the python environment: source .venv/bin/activate"
echo "To deactivate it, simply run: deactivate"