#!/bin/bash

# AWRI Processing Setup Script

echo "Setting up AWRI Processing environment..."

# Create directory structure
echo "Creating directory structure..."
mkdir -p extraction/{wwii,korea,shared}
mkdir -p validation/web
mkdir -p ingestion/pipelines
mkdir -p admin/dashboard
mkdir -p data/{raw,processed,staging}
mkdir -p logs
mkdir -p docs/methodology

# Create Python virtual environment
echo "Creating Python virtual environment..."
python3 -m venv venv
source venv/bin/activate

# Install Python dependencies
echo "Installing Python dependencies..."
pip install --upgrade pip
pip install opencv-python pillow numpy
pip install psycopg2-binary sqlalchemy
pip install flask flask-cors
pip install pandas openpyxl
pip install python-dotenv
pip install pytest black flake8

# Create .env template
echo "Creating .env template..."
cat > .env.template << EOF
# Database Configuration
DB_HOST=localhost
DB_PORT=5432
DB_NAME=awri_processing
DB_USER=your_username
DB_PASSWORD=your_password

# Azure OCR API
AZURE_OCR_ENDPOINT=your_endpoint
AZURE_OCR_KEY=your_key

# NARA API
NARA_API_KEY=your_key

# Application
FLASK_ENV=development
FLASK_DEBUG=1
LOG_LEVEL=INFO
EOF

# Initialize Git
if [ ! -d .git ]; then
    echo "Initializing Git repository..."
    git init
    git add .
    git commit -m "Initial commit: AWRI Processing setup"
fi

# Create PostgreSQL database (if PostgreSQL is running)
if command -v psql &> /dev/null; then
    echo "Creating PostgreSQL database..."
    createdb awri_processing 2>/dev/null || echo "Database may already exist"
    psql -d awri_processing -f database/init_schemas.sql
else
    echo "PostgreSQL not found. Please install and run database/init_schemas.sql manually."
fi

echo ""
echo "Setup complete!"
echo ""
echo "Next steps:"
echo "1. Copy .env.template to .env and fill in your credentials"
echo "2. Activate virtual environment: source venv/bin/activate"
echo "3. Run database setup if not done: psql -d awri_processing -f database/init_schemas.sql"
echo "4. Copy OCR scripts from BASELINE_PRESERVE to extraction/wwii/"
echo ""
echo "Directory structure created:"
tree -L 2 -d 2>/dev/null || ls -la