# Deploy Script from Git (PowerShell)
# This script deploys the latest code from GitHub to ensure local changes are NOT included.
$ErrorActionPreference = "Stop"

Write-Host "🚀 SchoolPick Web Git Deployment Starting..." -ForegroundColor Green

# Configuration
$REPO_URL = "https://github.com/heojinwoo7/schoolpick-web.git"
$TEMP_DIR = "deploy_temp_$(Get-Date -Format 'yyyyMMddHHmmss')"
$EC2_USER = "ubuntu"
$EC2_HOST = "3.35.3.225"
$EC2_KEY_NAME = "godingpick_ec2_key.pem"
$ORIGINAL_DIR = Get-Location

# Checks
if (-not (Test-Path $EC2_KEY_NAME)) {
    Write-Error "Key file not found: $EC2_KEY_NAME"
    exit 1
}

try {
    # 1. Clone Repository
    Write-Host "📥 Cloning Repository from Git..." -ForegroundColor Cyan
    git clone $REPO_URL $TEMP_DIR
    if ($LASTEXITCODE -ne 0) { throw "Git clone failed" }

    # 2. Setup Temp Environment (Copy Secrets)
    Write-Host "🔑 Copying Secrets..." -ForegroundColor Cyan
    Copy-Item $EC2_KEY_NAME "$TEMP_DIR\$EC2_KEY_NAME"
    if (Test-Path ".env") {
        Copy-Item ".env" "$TEMP_DIR\.env"
    } else {
        Write-Warning ".env file not found in root. Deployment might miss environment variables."
    }

    Set-Location $TEMP_DIR
    $KeyPath = ".\$EC2_KEY_NAME"

    # 3. Frontend Build (Need to install dependencies first)
    Write-Host "📦 Installing Frontend Dependencies (This may take a while)..." -ForegroundColor Cyan
    Set-Location "frontend-teacher"
    if (Test-Path "package-lock.json") {
        npm ci
    } else {
        npm install
    }
    
    Write-Host "📦 Building Frontend..." -ForegroundColor Cyan
    $env:NEXT_PUBLIC_API_URL = "http://web.godingpick.com:8000"
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "Frontend build failed" }
    Set-Location ..

    # 4. Transfer Frontend
    Write-Host "📤 Transferring Frontend Files..." -ForegroundColor Cyan
    $EC2_FRONTEND_DEST = "/home/ubuntu/frontend-dist"
    scp -i $KeyPath -r "frontend-teacher\out" "${EC2_USER}@${EC2_HOST}:${EC2_FRONTEND_DEST}"
    if ($LASTEXITCODE -ne 0) { throw "Frontend transfer failed" }

    # 5. Compress and Transfer Backend
    Write-Host "📤 Processing Backend..." -ForegroundColor Cyan
    $BACKEND_DIR = "backend-teacher"
    $BackendArchive = "backend-teacher.tar.gz"

    tar -czf $BackendArchive --exclude="node_modules" --exclude="venv" --exclude="__pycache__" --exclude=".git" --exclude="*.pyc" -C $BACKEND_DIR .
    if ($LASTEXITCODE -ne 0) { throw "Backend compression failed" }

    scp -i $KeyPath $BackendArchive "${EC2_USER}@${EC2_HOST}:/tmp/"
    if ($LASTEXITCODE -ne 0) { throw "Backend transfer failed" }
    
    # Transfer Service File (Required for first-time setup or if missing)
    Write-Host "📤 Transferring Service File..." -ForegroundColor Cyan
    # Check if file exists in root of temp (cloned) dir
    if (Test-Path "backend-teacher.service") {
        scp -i $KeyPath "backend-teacher.service" "${EC2_USER}@${EC2_HOST}:/tmp/"
        if ($LASTEXITCODE -ne 0) { throw "Service file transfer failed" }
    } else {
        Write-Warning "backend-teacher.service not found in repository root."
    }

    # 6. Remote Deployment Script
    # We create a local script file and upload it to avoid SSH argument escaping issues
    Write-Host "🔄 Preparing Remote Execution Script..." -ForegroundColor Cyan
$RemoteScriptContent = @"
#!/bin/bash
set -e

echo "🔧 Checking System Environment..."

# 1. Swap File Setup (Prevent OOM)
if [ ! -f /swapfile ]; then
    echo "Creating 2GB Swap file..."
    sudo fallocate -l 2G /swapfile
    sudo chmod 600 /swapfile
    sudo mkswap /swapfile
    sudo swapon /swapfile
    echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
    echo "Swap created successfully."
else
    echo "Swap file already exists."
fi

# 2. Install Build Dependencies
echo "Installing build dependencies..."
sudo apt-get update
sudo apt-get install -y build-essential python3-dev

# 3. Setup Systemd Service
if [ -f /tmp/backend-teacher.service ]; then
    echo "Installing systemd service..."
    sudo mv /tmp/backend-teacher.service /etc/systemd/system/backend-teacher.service
    sudo systemctl daemon-reload
    sudo systemctl enable backend-teacher
fi

# 4. Backup existing backend
if [ -d ~/backend-teacher ]; then
    echo "Creating backup..."
    cp -r ~/backend-teacher ~/backend-teacher.backup.`$(date +%Y%m%d_%H%M%S)
fi

echo "Unpacking new code..."
cd ~
rm -rf backend-teacher
mkdir backend-teacher
tar -xzf /tmp/backend-teacher.tar.gz -C backend-teacher

echo "Setting up backend..."
cd backend-teacher
if [ ! -d venv ]; then
    python3 -m venv venv
fi
source venv/bin/activate

# 4. Install Python Dependencies
# Upgrade build tools first
pip install -q --upgrade pip setuptools wheel
# Install requirements with preference for binaries
echo "Installing requirements (this might take a few minutes)..."
pip install --prefer-binary -r requirements.txt

echo "Restarting service..."
sudo systemctl daemon-reload
sudo systemctl restart backend-teacher
sudo systemctl enable backend-teacher

echo "Health check..."
sleep 5
sudo systemctl status backend-teacher --no-pager | head -10
sleep 2
curl -s http://localhost:8000/health || echo "⚠️ Backend not responding"

echo "Reloading Nginx..."
sudo nginx -t && sudo systemctl reload nginx
echo "Done!"
"@
    # Write to a file with LF line endings (important for Linux)
    [IO.File]::WriteAllText("$PWD\remote_deploy.sh", $RemoteScriptContent.Replace("`r`n", "`n"))

    # Upload script
    Write-Host "📤 Uploading Deployment Script..." -ForegroundColor Cyan
    scp -i $KeyPath "remote_deploy.sh" "${EC2_USER}@${EC2_HOST}:/tmp/remote_deploy.sh"
    
    # Execute script
    Write-Host "▶️ Executing Remote Deployment Script..." -ForegroundColor Cyan
    ssh -i $KeyPath "${EC2_USER}@${EC2_HOST}" "chmod +x /tmp/remote_deploy.sh && /tmp/remote_deploy.sh"
    if ($LASTEXITCODE -ne 0) { throw "Remote deployment execution failed with exit code $LASTEXITCODE" }

    Write-Host "✅ Deployment Complete!" -ForegroundColor Green

} catch {
    Write-Error "Deployment Failed: $_"
} finally {
    # Cleanup
    Set-Location $ORIGINAL_DIR
    if (Test-Path $TEMP_DIR) {
        Write-Host "🧹 Cleaning up temp directory..." -ForegroundColor Gray
        Remove-Item $TEMP_DIR -Recurse -Force
    }
}
