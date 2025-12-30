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

    # 3. Frontend Build (Need to install dependencies first)
    Write-Host "📦 Installing Frontend Dependencies (This may take a while)..." -ForegroundColor Cyan
    Set-Location "frontend-teacher"
    # Use 'npm ci' for clean install if package-lock exists, else npm install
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
    # Note: Using absolute path for key in scp command within temp dir context
    $KeyPath = ".\$EC2_KEY_NAME"
    scp -i $KeyPath -r "frontend-teacher\out" "${EC2_USER}@${EC2_HOST}:${EC2_FRONTEND_DEST}"
    if ($LASTEXITCODE -ne 0) { throw "Frontend transfer failed" }

    # 5. Compress and Transfer Backend
    Write-Host "📤 Processing Backend..." -ForegroundColor Cyan
    $BACKEND_DIR = "backend-teacher"
    $BackendArchive = "backend-teacher.tar.gz"

    # Create tar archive
    tar -czf $BackendArchive --exclude="node_modules" --exclude="venv" --exclude="__pycache__" --exclude=".git" --exclude="*.pyc" -C $BACKEND_DIR .
    if ($LASTEXITCODE -ne 0) { throw "Backend compression failed" }

    # Transfer archive
    scp -i $KeyPath $BackendArchive "${EC2_USER}@${EC2_HOST}:/tmp/"
    if ($LASTEXITCODE -ne 0) { throw "Backend transfer failed" }

    # 6. Remote Deployment
    Write-Host "🔄 Deploying and Restarting Backend on EC2..." -ForegroundColor Cyan
    $RemoteCommands = @"
        if [ -d ~/backend-teacher ]; then
            cp -r ~/backend-teacher ~/backend-teacher.backup.`date +%Y%m%d_%H%M%S`
        fi

        cd ~
        rm -rf backend-teacher
        mkdir backend-teacher
        tar -xzf /tmp/backend-teacher.tar.gz -C backend-teacher

        cd backend-teacher
        if [ ! -d venv ]; then
            python3 -m venv venv
        fi
        source venv/bin/activate
        pip install -q --upgrade pip
        pip install -q -r requirements.txt

        sudo systemctl daemon-reload
        sudo systemctl restart backend-teacher
        sudo systemctl enable backend-teacher

        sleep 3
        sudo systemctl status backend-teacher --no-pager | head -10
        sleep 2
        curl -s http://localhost:8000/health || echo "⚠️ Backend not responding"

        sudo nginx -t && sudo systemctl reload nginx
"@

    ssh -i $KeyPath "${EC2_USER}@${EC2_HOST}" $RemoteCommands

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
