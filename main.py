import os
import sys
import glob

# ── Configurar LD_LIBRARY_PATH para Nix/xcb ANTES de importar PyQt5 ───────────
# Si aún no se ha hecho el re-exec, configuramos las rutas y reiniciamos el
# proceso en el mismo intérprete con el entorno ya correcto.
if not os.environ.get('_LIBS_READY'):
    _dirs = []
    _nix  = '/nix/store'
    if os.path.isdir(_nix):
        for _pat in [
            'libxcb-*','libX11-*','libXext-*','libXrender-*',
            'xcb-util-[0-9]*','xcb-util-wm-*','xcb-util-image-*',
            'xcb-util-keysyms-*','xcb-util-renderutil-*',
            'libxkbcommon-*','glib-[0-9]*','dbus-[0-9]*',
            'fontconfig-*','freetype-*','gcc-*-lib',
        ]:
            for _m in glob.glob(os.path.join(_nix, '*-' + _pat))[:1]:
                _lib = os.path.join(_m, 'lib')
                if os.path.isdir(_lib) and _lib not in _dirs:
                    _dirs.append(_lib)
    for _p in [
        os.path.expanduser('~/.nix-profile/lib'),
        '/nix/var/nix/profiles/default/lib',
        '/run/current-system/sw/lib',
        '/usr/lib/x86_64-linux-gnu',
        '/lib/x86_64-linux-gnu',
    ]:
        if os.path.isdir(_p) and _p not in _dirs:
            _dirs.append(_p)

    _existing = os.environ.get('LD_LIBRARY_PATH', '')
    _extra    = ':'.join(_dirs)
    os.environ['LD_LIBRARY_PATH']        = f'{_extra}:{_existing}' if _existing else _extra
    os.environ['LIBGL_ALWAYS_SOFTWARE']  = '1'
    os.environ['QT_OPENGL']             = 'software'
    os.environ['QT_XCB_GL_INTEGRATION'] = 'none'
    os.environ['_LIBS_READY']           = '1'

    os.execv(sys.executable, [sys.executable] + sys.argv)

# ── Aplicación ─────────────────────────────────────────────────────────────────
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore    import Qt
from ui.main_window  import VentanaPrincipal


def main():
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setApplicationName('Proyecto Compilador Python')

    ventana = VentanaPrincipal()
    ventana.show()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
