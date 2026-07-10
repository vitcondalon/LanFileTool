@echo off
echo === Build LanFileTool .exe ===
echo.

echo Building Server...
pyinstaller --onefile --windowed --name "LanFileServer" --distpath "dist_server" server_gui.py

echo.
echo Building Client...
pyinstaller --onefile --windowed --name "LanFileClient" --distpath "dist_client" client_gui.py

echo.
echo Done! File .exe nam trong:
echo   dist_server\LanFileServer.exe
echo   dist_client\LanFileClient.exe
pause
