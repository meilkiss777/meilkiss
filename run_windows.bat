@echo off
chcp 65001 >nul
title 셀러 AI 비서
cd /d "%~dp0"
echo ============================================================
echo   셀러 AI 비서를 시작합니다. 이 창을 닫으면 서버가 꺼집니다.
echo ============================================================
where python >nul 2>nul
if not errorlevel 1 goto use_python
where py >nul 2>nul
if not errorlevel 1 goto use_py
echo.
echo [오류] 파이썬(Python 3)을 찾을 수 없습니다.
echo  1) https://www.python.org/downloads/ 에서 설치
echo  2) 설치 화면에서 "Add Python to PATH" 를 반드시 체크
echo  3) 설치 후 이 파일을 다시 실행
echo.
pause
exit /b 1

:use_python
python server.py
goto done

:use_py
py server.py
goto done

:done
echo.
echo 서버가 종료되었습니다.
pause
