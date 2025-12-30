# Deploy Script for Windows (PowerShell)
$ErrorActionPreference = "Stop"

Write-Host "🚀 SchoolPick Web Deployment Starting..." -ForegroundColor Green

# Configuration
$EC2_USER = "ubuntu"
$EC2_HOST = "3.35.3.225"
$EC2_KEY = ".\godingpick_ec2_key.pem"
$FRONTEND_DIR = "frontend-teacher"
$BACKEND_DIR = "backend-teacher"
$EC2_FRONTEND_DEST = "/home/ubuntu/frontend-dist"

# Check if Key Exists
if (-not (Test-Path $EC2_KEY)) {
    Write-Error "key file not found: $EC2_KEY"
    exit 1
}

# 1. Frontend Build
Write-Host "📦 Building Frontend..." -ForegroundColor Cyan
Push-Location $FRONTEND_DIR
$env:NEXT_PUBLIC_API_URL = "http://web.godingpick.com:8000"
npm run build
if ($LASTEXITCODE -ne 0) { Write-Error "Frontend build failed"; exit 1 }
Pop-Location

# 2. Transfer Frontend
Write-Host "📤 Transferring Frontend Files..." -ForegroundColor Cyan
# Using scp with -r for recursive copy
scp -i $EC2_KEY -r "$FRONTEND_DIR\out" "${EC2_USER}@${EC2_HOST}:${EC2_FRONTEND_DEST}"
if ($LASTEXITCODE -ne 0) { Write-Error "Frontend transfer failed"; exit 1 }

# 3. Compress and Transfer Backend
Write-Host "📤 Compressing and Transferring Backend Files..." -ForegroundColor Cyan
$BackendArchive = "backend-teacher.tar.gz"

# Create tar archive (excluding unnecessary files)
tar -czf $BackendArchive --exclude="node_modules" --exclude="venv" --exclude="__pycache__" --exclude=".git" --exclude="*.pyc" -C $BACKEND_DIR .
if ($LASTEXITCODE -ne 0) { Write-Error "Backend compression failed"; exit 1 }

# Transfer archive
scp -i $EC2_KEY $BackendArchive "${EC2_USER}@${EC2_HOST}:/tmp/"
if ($LASTEXITCODE -ne 0) { Write-Error "Backend transfer failed"; exit 1 }

# Remove local archive
Remove-Item $BackendArchive

# 4. Remote Deployment Commands
Write-Host "🔄 Deploying and Restarting Backend on EC2..." -ForegroundColor Cyan
$RemoteCommands = @"
    # Backup existing backend
    if [ -d ~/backend-teacher ]; then
        cp -r ~/backend-teacher ~/backend-teacher.backup.`date +%Y%m%d_%H%M%S`
    fi

    # Unpack new code
    cd ~
    rm -rf backend-teacher
    mkdir backend-teacher
    tar -xzf /tmp/backend-teacher.tar.gz -C backend-teacher

    # Setup environment
    cd backend-teacher
    if [ ! -d venv ]; then
        python3 -m venv venv
    fi
    source venv/bin/activate
    pip install -q --upgrade pip
    pip install -q -r requirements.txt

    # Restart Service
    sudo systemctl daemon-reload
    sudo systemctl restart backend-teacher
    sudo systemctl enable backend-teacher

    # Health Check
    sleep 3
    sudo systemctl status backend-teacher --no-pager | head -10
    sleep 2
    curl -s http://localhost:8000/health || echo "⚠️ Backend not responding"

    # Reload Nginx (just in case)
    sudo nginx -t && sudo systemctl reload nginx
"@

ssh -i $EC2_KEY "${EC2_USER}@${EC2_HOST}" $RemoteCommands

Write-Host "✅ Deployment Complete!" -ForegroundColor Green
Write-Host "🌐 Check: http://web.godingpick.com" -ForegroundColor Green
