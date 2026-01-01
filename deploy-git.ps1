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
$NGINX_CONF = "nginx-web.godingpick.com.conf"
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
    }
    
    # 3. Copy Nginx Config if exists locally (This file is often local-only or critical dev config)
    # We check ORIGINAL_DIR for the nginx config because it might not be in the cloned repo
    if (Test-Path "$ORIGINAL_DIR\$NGINX_CONF") {
         Copy-Item "$ORIGINAL_DIR\$NGINX_CONF" "$TEMP_DIR\$NGINX_CONF"
    }

    Set-Location $TEMP_DIR
    $KeyPath = ".\$EC2_KEY_NAME"

    # 4. Frontend Build
    Write-Host "📦 Installing Frontend Dependencies..." -ForegroundColor Cyan
    Set-Location "frontend-teacher"
    if (Test-Path "package-lock.json") { npm ci } else { npm install }
    
    Write-Host "📦 Building Frontend..." -ForegroundColor Cyan
    $env:NEXT_PUBLIC_API_URL = "http://web.godingpick.com:8000"
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "Frontend build failed" }
    Set-Location ..

    # 5. Transfer Files
    Write-Host "📤 Transferring Frontend Files..." -ForegroundColor Cyan
    $EC2_FRONTEND_DEST = "/home/ubuntu/frontend-dist"
    scp -i $KeyPath -r "frontend-teacher\out" "${EC2_USER}@${EC2_HOST}:${EC2_FRONTEND_DEST}"
    if ($LASTEXITCODE -ne 0) { throw "Frontend transfer failed" }

    Write-Host "📤 Processing Backend..." -ForegroundColor Cyan
    $BACKEND_DIR = "backend-teacher"
    $BackendArchive = "backend-teacher.tar.gz"
    tar -czf $BackendArchive --exclude="node_modules" --exclude="venv" --exclude="__pycache__" --exclude=".git" --exclude="*.pyc" -C $BACKEND_DIR .
    scp -i $KeyPath $BackendArchive "${EC2_USER}@${EC2_HOST}:/tmp/"
    
    # Transfer Service File
    if (Test-Path "backend-teacher.service") {
        scp -i $KeyPath "backend-teacher.service" "${EC2_USER}@${EC2_HOST}:/tmp/"
    }

    # Transfer Nginx Config
    if (Test-Path $NGINX_CONF) {
        Write-Host "📤 Transferring Nginx Config..." -ForegroundColor Cyan
        scp -i $KeyPath $NGINX_CONF "${EC2_USER}@${EC2_HOST}:/tmp/nginx.conf"
    }

    # 6. Remote Deployment Script
    Write-Host "🔄 Preparing Remote Execution Script..." -ForegroundColor Cyan
$RemoteScriptContent = @"
#!/bin/bash
set -e

echo "🔧 Checking System Environment..."
if [ ! -f /swapfile ]; then
    sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
    echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
fi

# Install Dependencies
sudo apt-get update && sudo apt-get install -y build-essential python3-dev

# Setup Systemd Phase 1
if [ -f /tmp/backend-teacher.service ]; then
    sudo mv /tmp/backend-teacher.service /etc/systemd/system/backend-teacher.service
fi

# Setup Nginx
if [ -f /tmp/nginx.conf ]; then
    echo "Configuring Nginx..."
    sudo mv /tmp/nginx.conf /etc/nginx/sites-available/web.godingpick.com.conf
    sudo ln -sf /etc/nginx/sites-available/web.godingpick.com.conf /etc/nginx/sites-enabled/
    sudo nginx -t
    sudo systemctl reload nginx
fi

# Backend Deployment
echo "Unpacking new code..."
cd ~
rm -rf backend-teacher && mkdir backend-teacher
tar -xzf /tmp/backend-teacher.tar.gz -C backend-teacher

echo "Setting up backend..."
cd backend-teacher
if [ ! -d venv ]; then python3 -m venv venv; fi
source venv/bin/activate

pip install -q --upgrade pip setuptools wheel
echo "Installing requirements..."
pip install --prefer-binary -r requirements.txt

echo "Restarting service..."
sudo systemctl daemon-reload
sudo systemctl restart backend-teacher
sudo systemctl enable backend-teacher

echo "Health check..."
sleep 5
sudo systemctl status backend-teacher --no-pager | head -10
curl -s http://localhost:8000/health || echo "⚠️ Backend not responding"

echo "Done!"
"@
    [IO.File]::WriteAllText("$PWD\remote_deploy.sh", $RemoteScriptContent.Replace("`r`n", "`n"))

    Write-Host "📤 Uploading Deployment Script..." -ForegroundColor Cyan
    scp -i $KeyPath "remote_deploy.sh" "${EC2_USER}@${EC2_HOST}:/tmp/remote_deploy.sh"
    
    Write-Host "▶️ Executing Remote Deployment Script..." -ForegroundColor Cyan
    ssh -i $KeyPath "${EC2_USER}@${EC2_HOST}" "chmod +x /tmp/remote_deploy.sh && /tmp/remote_deploy.sh"

    Write-Host "✅ Deployment Complete!" -ForegroundColor Green

} catch {
    Write-Error "Deployment Failed: $_"
} finally {
    Set-Location $ORIGINAL_DIR
    if (Test-Path $TEMP_DIR) { Remove-Item $TEMP_DIR -Recurse -Force }
}
