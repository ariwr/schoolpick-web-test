@echo off
chcp 65001 > nul

echo ========================================
echo 백엔드 서버 시작 (Batch Mode)
echo ========================================
echo.

REM 가상환경 확인
if exist "venv\Scripts\python.exe" (
    echo [OK] 가상환경 발견: venv
) else (
    echo [WARN] 가상환경이 없습니다. 새로 생성합니다...
    python -m venv venv
    echo [OK] 가상환경 생성 완료!
)

REM 가상환경 활성화
call venv\Scripts\activate.bat

echo.
echo [INFO] 패키지 확인 및 설치 중...
pip install -r requirements.txt

echo.
echo [START] 서버를 시작합니다...
echo [ADDR] http://localhost:8000
echo.

python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
pause
