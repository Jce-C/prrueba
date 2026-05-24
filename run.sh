#!/usr/bin/env bash
set -e

echo ""
echo " ========================================="
echo "  COMPILADOR EDUCATIVO PYTHON"
echo " ========================================="
echo ""

# Buscar Python 3
PYTHON=""
for cmd in python3 python; do
    if command -v "$cmd" &>/dev/null; then
        VER=$("$cmd" --version 2>&1)
        if [[ "$VER" == *"Python 3"* ]]; then
            PYTHON="$cmd"
            break
        fi
    fi
done

if [ -z "$PYTHON" ]; then
    echo " [ERROR] Python 3 no esta instalado."
    echo ""
    echo " Instalalo con:"
    echo "   Ubuntu/Debian : sudo apt install python3 python3-venv python3-pip"
    echo "   macOS         : brew install python"
    echo "   Fedora/RHEL   : sudo dnf install python3"
    echo ""
    exit 1
fi

echo " Python encontrado: $($PYTHON --version)"

# Crear entorno virtual si no existe
if [ ! -d ".venv" ]; then
    echo " Creando entorno virtual por primera vez..."
    $PYTHON -m venv .venv
fi

# Activar entorno virtual
source .venv/bin/activate

# Instalar dependencias si hace falta
if ! python -c "import PyQt5" &>/dev/null; then
    echo " Instalando dependencias (solo la primera vez)..."
    pip install -r requirements.txt --quiet
    echo " Dependencias instaladas correctamente."
fi

echo " Iniciando aplicacion..."
echo ""

# En macOS necesita permisos de pantalla
if [[ "$(uname)" == "Darwin" ]]; then
    python main.py
else
    python main.py
fi
