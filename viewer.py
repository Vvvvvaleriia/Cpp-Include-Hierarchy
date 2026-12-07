import math
from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPolygonF, QWheelEvent
from PySide6.QtWidgets import QWidget
from models import Node, Edge, GraphData
from layout import GraphLayout

class GraphView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.graph: GraphData | None = None
        self.scale_factor = 1.0
        self.content_size = QSize(1, 1)

        self.font: QFont = QFont("Segoe UI")
        self.font.setPixelSize(14)
        self.title_font = QFont("Segoe UI")
        self.title_font.setPixelSize(14)
        self.title_font.setBold(True)

        self.graph_layout = GraphLayout(self.font, self.title_font)

        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(self.backgroundRole(), Qt.GlobalColor.white)
        self.setPalette(palette)

    def show_graph(self, graph: GraphData):
        self.graph = graph
        self.content_size = self.graph_layout.compute(graph)
        self.apply_scale()

    def set_scale(self, scale):
        self.scale_factor = max(0.2, min(4.0, scale))
        self.apply_scale()

    def fit(self, viewport_size: QSize):
        scale_x = viewport_size.width() / self.content_size.width()
        scale_y = viewport_size.height() / self.content_size.height()
        self.set_scale(min(scale_x, scale_y, 1.0))

    def apply_scale(self):
        self.setFixedSize(
            int(self.content_size.width() * self.scale_factor),
            int(self.content_size.height() * self.scale_factor),
        )
        self.update()

    def wheelEvent(self, event: QWheelEvent):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            factor = 1.1 if event.angleDelta().y() > 0 else 0.9
            self.set_scale(self.scale_factor * factor)
            event.accept()
        else:
            super().wheelEvent(event)
    
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.scale(self.scale_factor, self.scale_factor)
        
        if self.graph is None:
            return
        
        for edge in self.graph["edges"]:
            self.draw_arrow(painter, edge)

        for node in self.graph["nodes"]:
            self.draw_node(painter, node)

    def node_color(self, node: Node):
        name = node.name.lower()

        if node.external:
            return QColor("#e0e0e0")
        if name.endswith(".cpp"):
            return QColor("#c9e4ff")
        if name.endswith(".rc"):
            return QColor("#fff0b3")
        return QColor("#d3f5d3")
    
    def draw_node(self, painter: QPainter, node: Node):
        lay = self.graph_layout

        painter.setPen(QPen(QColor("#555555")))
        painter.setBrush(QBrush(self.node_color(node)))
        painter.drawRect(QRectF(node.x, node.y, node.w, node.h))

        painter.setPen(QPen(Qt.GlobalColor.black))
        text_x = node.x + lay.padding_x

        painter.setFont(self.title_font)
        self.draw_text_line(painter, lay.label(node), text_x, node.y + lay.padding)

        painter.setFont(self.font)
        for i, directive in enumerate(node.directives):
            line_y = node.y + lay.padding + lay.line_h * (i + 1)
            self.draw_text_line(painter, directive, text_x, line_y)

    def draw_text_line(self, painter: QPainter, text, x, y):
        rect = QRectF(x, y, 1000, self.graph_layout.line_h)
        painter.drawText(rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)

    def draw_arrow(self, painter: QPainter, edge: Edge):
        if edge.source == edge.target:
            return
        
        points = self.graph_layout.route(edge)

        color = QColor("#dd3333") if edge.cycle else QColor("#888888")
        pen = QPen(color, 1.5)

        if edge.cycle:
            pen.setStyle(Qt.PenStyle.DashLine)

        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPolyline(QPolygonF([QPointF(x, y) for x, y in points]))

        self.draw_arrow_head(painter, points[-2], points[-1], color)

    def draw_arrow_head(self, painter: QPainter, from_point, to_point, color):
        angle = math.atan2(to_point[1] - from_point[1], to_point[0] - from_point[0])
        head_size = 10
        spread = math.pi / 6

        head = QPolygonF([
            QPointF(to_point[0], to_point[1]),
            QPointF(
                to_point[0] - head_size * math.cos(angle - spread),
                to_point[1] - head_size * math.sin(angle - spread),
            ),
            QPointF(
                to_point[0] - head_size * math.cos(angle + spread),
                to_point[1] - head_size * math.sin(angle + spread),
            ),
        ])
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(color))
        painter.drawPolygon(head)