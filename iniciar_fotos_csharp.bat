@echo off
setlocal

:: Quitar la barra inclinada final de la ruta del script
set "BASE_DIR=%~dp0"
if "%BASE_DIR:~-1%"=="\" set "BASE_DIR=%BASE_DIR:~0,-1%"

:: Determinar el directorio del proyecto CSharp
if exist "%BASE_DIR%\Fotos_CSharp.csproj" (
    set "CS_DIR=%BASE_DIR%"
) else if exist "%BASE_DIR%\CSharp\Fotos_CSharp.csproj" (
    set "CS_DIR=%BASE_DIR%\CSharp"
) else (
    set "CS_DIR=%BASE_DIR%"
)

cd /d "%CS_DIR%"

:: Si existe el ejecutable compilado, abrirlo directamente
if exist "%CS_DIR%\bin\Debug\net8.0-windows\Fotos.exe" (
    start "" "%CS_DIR%\bin\Debug\net8.0-windows\Fotos.exe" %*
    goto :fin
)

:: Si no esta compilado, compilar y ejecutar
echo Iniciando Fotos C#...
dotnet run --project "%CS_DIR%\Fotos_CSharp.csproj" -- %*
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Ocurrio un error al iniciar la aplicacion.
    pause
)

:fin
endlocal
