@echo off
rem 编码说明：GBK(ANSI) + CRLF，不要改成 UTF-8。
setlocal
cd /d "%~dp0"

echo 先同步：公开仓库 + 私有 pro/ 镜像（漏同步会把旧实现打进 exe）...
py -3.12 tools/sync_public.py || goto :fail

echo [1/3] preview smoke: PDF / Word / PPT / scanned PDF must render...
set MEMEX_PREVIEW_SMOKE=1
py -3.12 -m unittest tests.test_preview_smoke || goto :fail
set MEMEX_PREVIEW_SMOKE=


echo [2/3] 打包完整版（含 OCR / PDF / Office 解析）...
py -3.12 gen_version.py || goto :fail
py -3.12 -m PyInstaller --noconfirm --clean second-brain-app.spec || goto :fail

echo [3/3] 打包精简版（只要搜索，体积小）...
py -3.12 -m PyInstaller --noconfirm --clean second-brain-core.spec || goto :fail

echo.
echo 打包完成，产物在 dist 目录。
echo 注意：dist 里只放 exe 和 _internal，别把 brain.db / scope.json 拷进去。
if not "%SB_NO_PAUSE%"=="1" pause
exit /b 0

:fail
echo.
echo [!] 打包失败，看上面的报错。
if not "%SB_NO_PAUSE%"=="1" pause
exit /b 2
