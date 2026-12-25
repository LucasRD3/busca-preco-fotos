@echo off
chcp 65001 >nul
echo ============================================================
echo   BAIXADOR ULTRA-RAPIDO DE FOTOS POR EAN - 6 REDES (VALOR.QRP)
echo   Atacadao + Superprix + Carrefour + Prezunic + Superbom + Fluminense
echo ============================================================
echo.
python -B -u "%~dp0app\baixar_fotos.py" --qrp "%~dp0VALOR.QRP" --dest "%~dp0." --vtex-workers 14 --cat-workers 8 --dl-workers 40
echo.
echo Concluido! Pressione qualquer tecla para fechar.
pause
