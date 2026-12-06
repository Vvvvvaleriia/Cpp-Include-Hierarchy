import math
from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainter, QPen, QPolygonF, QWheelEvent
from PySide6.QtWidgets import QWidget
from typing import TypedDict
from analysis import Node, Edge
from collections.abc import Callable

class GraphData(TypedDict):
    nodes: list[Node]
    edges: list[Edge]

class GraphView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.graph = None
        self.node_by_key = {}
        self.scale_factor = 1.0
        self.content_size = QSize(1, 1)

        self.font: QFont = QFont("Segoe UI")
        self.font.setPixelSize(14)
        self.title_font = QFont("Segoe UI")
        self.title_font.setPixelSize(14)
        self.title_font.setBold(True)
        self.label_font = QFont("Segoe UI")
        self.label_font.setPixelSize(12)

        self.line_h = 18
        self.padding = 8
        self.gap_x = 40
        self.gap_y = 70
        self.margin = 20
        self.side_space = 80

        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(self.backgroundRole(), Qt.GlobalColor.white)
        self.setPalette(palette)

    def show_graph(self, graph: GraphData):
        self.graph = graph
        self.node_by_key = {node.key: node for node in graph["nodes"]}
        self.content_size = self.layout_graph(graph)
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

    def label(self, node: Node):
        return "<" + node.name + ">" if node.external else node.name
    
    def measure(self, node: Node):
        text_width = QFontMetricsF(self.title_font).horizontalAdvance(self.label(node))
        normal_metrics = QFontMetricsF(self.font)

        for directive in node.directives:
            text_width = max(text_width, normal_metrics.horizontalAdvance(directive))

        node.w = text_width + self.padding * 2
        node.h = (len(node.directives) + 1) * self.line_h + self.padding * 2

    def layout_graph(self, graph: GraphData):
        for node in graph["nodes"]:
            self.measure(node)

        nodes_by_level: dict[int, list[Node]]  = {}

        for node in graph["nodes"]:
            nodes_by_level.setdefault(node.level, []).append(node)

        rows = [nodes_by_level[level] for level in sorted(nodes_by_level, reverse=True)]

        cycle_keys = set()

        for edge in graph["edges"]:
            if edge.cycle:
                cycle_keys.add(edge.source)
                cycle_keys.add(edge.target)

        for row in rows:
            row.sort(key=lambda node: node.key in cycle_keys)

        row_widths = [
            sum(node.w for node in row) + (len(row) - 1) * self.gap_x
            for row in rows
        ]

        max_row_width = max(row_widths, default=0)

        y = self.margin

        for row, row_width in zip(rows, row_widths):
            x = self.margin + (max_row_width - row_width) / 2
            row_height = max(node.h for node in row)

            for node in row:
                node.x = x
                node.y = y
                node.row_bottom = y + row_height
                x += node.w + self.gap_x

            y += row_height + self.gap_y

        self.assign_ports(graph)

        return QSize(
            int(max_row_width + self.margin * 2 + self.side_space),
            int(y - self.gap_y + self.margin),
        )
    
    def assign_ports(self, graph: GraphData):
        top_ports: dict[str, list[Edge]] = {}
        bottom_ports: dict[str, list[Edge]] = {}

        for edge in graph["edges"]:
            includer = self.node_by_key[edge.source]
            included = self.node_by_key[edge.target]

            edge.side_route = (
                includer is included or includer.y + includer.h >= included.y
            )

            if edge.side_route:
                continue

            top_ports.setdefault(edge.target, []).append(edge)
            bottom_ports.setdefault(edge.source, []).append(edge)

        def spread(ports: dict[str, list[Edge]], other_key_of: Callable[[Edge], str], field_name):
            def other_center_x(edge):
                other = self.node_by_key[other_key_of(edge)]
                return other.x + other.w / 2

            for key, edges in ports.items():
                node = self.node_by_key[key]
                edges.sort(key=other_center_x)

                for i, edge in enumerate(edges):
                    x = node.x + node.w * (i + 1) / (len(edges) + 1)
                    setattr(edge, field_name, x)

                    if field_name == "start_x":
                        edge.label_index = i

        spread(top_ports, lambda edge: edge.source, "start_x")
        spread(bottom_ports, lambda edge: edge.target, "end_x")

    def route_up(self, edge, includer, included):
        start_x = edge.start_x
        end_x = edge.end_x
        start_y = included.y
        end_y = includer.y + includer.h

        low_y = included.y - self.gap_y * 0.3
        high_y = includer.row_bottom + self.gap_y * 0.3
        channel_x = self.find_channel(start_x, end_x, includer, included)

        points = [
            (start_x, start_y),
            (start_x, low_y),
            (channel_x, low_y),
            (channel_x, high_y),
            (end_x, high_y),
            (end_x, end_y),
        ]

        label_pos = (start_x + 4, (start_y + low_y) / 2 - edge.label_index * 16)
        
        return points, label_pos
    
    def find_channel(self, start_x, end_x, includer, included):
        blockers = [
            node for node in self.graph["nodes"]
            if node is not includer
            and node is not included
            and includer.y < node.y < included.y
        ]

        def is_free(x):
            return all(x < n.x - 6 or x > n.x + n.w + 6 for n in blockers)

        if is_free(start_x):
            return start_x

        candidates = [end_x]

        for n in blockers:
            candidates.append(n.x - self.gap_x / 2)
            candidates.append(n.x + n.w + self.gap_x / 2)

        free = [x for x in candidates if is_free(x)]

        if not free:
            return start_x

        return min(free, key=lambda x: abs(x - start_x) + abs(x - end_x))
    
    def side_route(self, includer: Node, included: Node):
        top = min(includer.y, included.y)
        bottom = max(includer.y + includer.h, included.y + included.h)

        out_x = 0
        for node in self.graph["nodes"]:
            if node.y < bottom and node.y + node.h > top:
                out_x = max(out_x, node.x + node.w)

        out_x += 14

        start_x = included.x + included.w
        start_y = included.y + included.h / 2
        end_x = includer.x + includer.w
        end_y = includer.y + includer.h / 2

        points = [(start_x, start_y), (out_x, start_y), (out_x, end_y), (end_x, end_y)]
        label_pos = (out_x + 4, (start_y + end_y) / 2)
        return points, label_pos
    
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
        painter.setPen(QPen(QColor("#555555")))
        painter.setBrush(QBrush(self.node_color(node)))
        painter.drawRect(QRectF(node.x, node.y, node.w, node.h))

        painter.setPen(QPen(Qt.GlobalColor.black))
        text_x = node.x + self.padding

        painter.setFont(self.title_font)
        self.draw_text_line(painter, self.label(node), text_x, node.y + self.padding)

        painter.setFont(self.font)

        for i, directive in enumerate(node.directives):
            line_y = node.y + self.padding + self.line_h * (i + 1)
            self.draw_text_line(painter, directive, text_x, line_y)

    def draw_text_line(self, painter: QPainter, text, x, y):
        rect = QRectF(x, y, 1000, self.line_h)
        painter.drawText(rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)

    def draw_arrow(self, painter: QPainter, edge: Edge):
        includer = self.node_by_key[edge.source]
        included = self.node_by_key[edge.target]

        if includer is included:
            return

        if edge.side_route:
            points, label_pos = self.side_route(includer, included)
        else:
            points, label_pos = self.route_up(edge, includer, included)

        color = QColor("#dd3333") if edge.cycle else QColor("#888888")
        pen = QPen(color, 1.5)

        if edge.cycle:
            pen.setStyle(Qt.PenStyle.DashLine)

        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPolyline(QPolygonF([QPointF(x, y) for x, y in points]))

        self.draw_arrow_head(painter, points[-2], points[-1], color)
        self.draw_label(painter, "#include", label_pos[0], label_pos[1])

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

    def draw_label(self, painter: QPainter, text, x, y):
        painter.setFont(self.label_font)
        width = QFontMetricsF(self.label_font).horizontalAdvance(text)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QBrush(Qt.GlobalColor.white))  
        painter.drawRect(QRectF(x - 2, y - 8, width + 4, 16))

        painter.setPen(QPen(QColor("#2a5bd7")))
        painter.drawText(QRectF(x, y - 8, width + 4, 16), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)