#!/bin/bash

# Rails Upgrade Automation Runner Script
# This script provides an easy interface to run the Rails upgrade automation

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_color() {
    echo -e "${2}${1}${NC}"
}

# Function to check if a command exists
command_exists() {
    command -v "$1" >/dev/null 2>&1
}

# Header
print_color "================================================" "$GREEN"
print_color "       Rails Upgrade Automation Tool" "$GREEN"
print_color "================================================" "$GREEN"
echo

# Check prerequisites
print_color "Checking prerequisites..." "$YELLOW"

# Check for Python
if ! command_exists python3; then
    print_color "Error: Python 3 is not installed" "$RED"
    exit 1
fi
print_color "✓ Python 3 found" "$GREEN"

# Check for Ruby
if ! command_exists ruby; then
    print_color "Error: Ruby is not installed" "$RED"
    exit 1
fi
print_color "✓ Ruby found ($(ruby --version | cut -d' ' -f2))" "$GREEN"

# Check for Bundler
if ! command_exists bundle; then
    print_color "Warning: Bundler is not installed. Installing..." "$YELLOW"
    gem install bundler
fi
print_color "✓ Bundler found" "$GREEN"

# Check for Git
if ! command_exists git; then
    print_color "Error: Git is not installed" "$RED"
    exit 1
fi
print_color "✓ Git found" "$GREEN"

# Check for .env file
if [ ! -f ".env" ]; then
    print_color "Warning: .env file not found" "$YELLOW"
    
    if [ -f "env.example" ]; then
        print_color "Would you like to create .env from env.example? (y/n)" "$YELLOW"
        read -r response
        if [[ "$response" == "y" ]]; then
            cp env.example .env
            print_color ".env file created. Please edit it with your API keys." "$GREEN"
            print_color "Opening .env in your default editor..." "$YELLOW"
            ${EDITOR:-nano} .env
        fi
    fi
else
    print_color "✓ .env file found" "$GREEN"
fi

# Check for virtual environment
if [ ! -d "venv" ]; then
    print_color "Python virtual environment not found. Creating..." "$YELLOW"
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate
print_color "✓ Virtual environment activated" "$GREEN"

# Install/upgrade Python dependencies
print_color "Installing/updating Python dependencies..." "$YELLOW"
pip install -q --upgrade pip
pip install -q -r requirements.txt
print_color "✓ Dependencies installed" "$GREEN"

echo
print_color "================================================" "$GREEN"
print_color "           Setup Complete!" "$GREEN"
print_color "================================================" "$GREEN"
echo

# Check if arguments were provided
if [ $# -eq 0 ]; then
    print_color "Usage: $0 <repo_url> <target_rails_version> [--branch <branch_name>]" "$YELLOW"
    echo
    print_color "Examples:" "$YELLOW"
    echo "  $0 https://github.com/myorg/myapp.git 7.1.0"
    echo "  $0 git@github.com:myorg/myapp.git 7.0.8 --branch custom-upgrade-branch"
    echo
    print_color "Interactive mode:" "$YELLOW"
    echo
    
    # Interactive mode
    print_color "Enter repository URL:" "$YELLOW"
    read -r repo_url
    
    print_color "Enter target Rails version (e.g., 7.1.0):" "$YELLOW"
    read -r rails_version
    
    print_color "Enter custom branch name (optional, press Enter to skip):" "$YELLOW"
    read -r branch_name
    
    if [ -z "$branch_name" ]; then
        python3 rails_upgrade_automation.py "$repo_url" "$rails_version"
    else
        python3 rails_upgrade_automation.py "$repo_url" "$rails_version" --branch "$branch_name"
    fi
else
    # Run with provided arguments
    python3 rails_upgrade_automation.py "$@"
fi

# Check exit code
exit_code=$?

echo
if [ $exit_code -eq 0 ]; then
    print_color "================================================" "$GREEN"
    print_color "     Rails Upgrade Completed Successfully!" "$GREEN"
    print_color "================================================" "$GREEN"
else
    print_color "================================================" "$RED"
    print_color "        Rails Upgrade Failed" "$RED"
    print_color "     Check rails_upgrade.log for details" "$RED"
    print_color "================================================" "$RED"
fi

exit $exit_code
