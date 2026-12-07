import sys
from pathlib import Path
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QApplication, QFileDialog, QMainWindow, QMessageBox, QScrollArea, QLabel
from PySide6.QtGui import QPalette, QColor
from analysis import Analysis
from viewer import GraphView

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Ієрархія #include")
        self.resize(900, 600)

        self.graph_view = GraphView()
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidget(self.graph_view)
        self.setCentralWidget(self.scroll_area)

        viewport = self.scroll_area.viewport()
        viewport.setAutoFillBackground(True)
        palette = viewport.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor("white"))
        viewport.setPalette(palette)
        self.scroll_area.setFrameShape(QScrollArea.Shape.NoFrame) 

        self.status_message = "Файл → Відкрити... — виберіть головний файл або папку проекту"
        self.status_label = QLabel(self.status_message)
        self.statusBar().addPermanentWidget(self.status_label, 1)

        self.create_menu()

    def create_menu(self):
        file_menu = self.menuBar().addMenu("Файл")

        open_file_action = QAction("Відкрити...", self)
        open_file_action.setShortcut(QKeySequence.Open)
        open_file_action.triggered.connect(self.choose_file)
        file_menu.addAction(open_file_action)

        open_folder_action = QAction("Відкрити папку...", self)
        open_folder_action.triggered.connect(self.choose_folder)
        file_menu.addAction(open_folder_action)

        file_menu.addSeparator()

        quit_action = QAction("Вихід", self)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        view_menu = self.menuBar().addMenu("Вигляд")

        fit_action = QAction("Вписати у вікно", self)
        fit_action.triggered.connect(self.fit_to_window)
        view_menu.addAction(fit_action)

        actual_size_action = QAction("100%", self)
        actual_size_action.triggered.connect(lambda: self.graph_view.set_scale(1.0))
        view_menu.addAction(actual_size_action)

    def choose_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Виберіть головний файл проекту",
            "",
            "C++ (*.cpp *.h *.rc)",
        )

        if not file_path:
            return
        
        path = Path(file_path)
        self.open_project(str(path.parent), path.name)

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Виберіть папку проекту")
        
        if not folder:
            return
        
        self.open_project(folder, None)

    def open_project(self, folder, main_file):
        try:
            analysis = Analysis(folder)
            analysis.load()

            if main_file:
                root_names = [analysis.find(main_file)]
            else:
                root_names = analysis.roots()

            graph = analysis.build_graph(root_names)
            self.graph_view.show_graph(graph)
            
            self.status_message = f"{folder}  —  файлів: {len(analysis.files)}"
            self.status_label.setText(self.status_message)

        except Exception as error:
            QMessageBox.critical(self, "Помилка", str(error))

    def fit_to_window(self):
        self.graph_view.fit(self.scroll_area.viewport().size())

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())