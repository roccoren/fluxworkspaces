#!/bin/bash

# Flux Image Generator Setup Script
# This script sets up the environment for the Flux image generator

echo "======================================"
echo "Flux Image Generator Setup"
echo "======================================"
echo ""

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "❌ Error: Python 3 is not installed"
    echo "Please install Python 3.8 or higher"
    exit 1
fi

# Check Python version
PYTHON_VERSION=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
echo "✅ Found Python $PYTHON_VERSION"

# Create virtual environment
echo ""
echo "Creating virtual environment..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "✅ Virtual environment created"
else
    echo "⚠️  Virtual environment already exists"
fi

# Activate virtual environment
echo ""
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo ""
echo "Upgrading pip..."
pip install --upgrade pip -q

# Install dependencies
echo ""
echo "Installing dependencies..."
pip install -r requirements.txt

# Create output directory
echo ""
echo "Creating output directory..."
mkdir -p output
echo "✅ Output directory created"

# Check for .env file
echo ""
if [ ! -f ".env" ]; then
    echo "⚠️  No .env file found"
    echo ""
    echo "To configure Azure AI credentials:"
    echo "1. Copy .env.example to .env:"
    echo "   cp .env.example .env"
    echo ""
    echo "2. Edit .env and add your credentials:"
    echo "   - AZURE_AI_ENDPOINT: Your Azure AI Foundry endpoint"
    echo "   - AZURE_AI_API_KEY: Your API key"
    echo ""
    
    read -p "Would you like to create .env from template now? (y/n) " -n 1 -r
    echo ""
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        cp .env.example .env
        echo "✅ Created .env file. Please edit it with your credentials."
    fi
else
    echo "✅ .env file found"
fi

# Make scripts executable
chmod +x flux_generator.py
chmod +x examples.py

echo ""
echo "======================================"
echo "✅ Setup complete!"
echo "======================================"
echo ""
echo "To use the Flux Image Generator:"
echo ""
echo "1. Activate the virtual environment:"
echo "   source venv/bin/activate"
echo ""
echo "2. Configure your Azure credentials in .env"
echo ""
echo "3. Run the generator:"
echo "   python flux_generator.py --prompt 'your prompt here'"
echo ""
echo "4. Or try the examples:"
echo "   python examples.py"
echo ""