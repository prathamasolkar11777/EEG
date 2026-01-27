
import sys
import os
sys.path.append(os.path.abspath(os.getcwd()))

try:
    from PyQt6.QtWidgets import QApplication
    import pyqtgraph
    import gui_qt
    print("PyQt imports successful.")
except ImportError as e:
    print(f"Import failed: {e}")
    exit(1)
