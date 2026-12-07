from PySide6.QtCore import QSize
from PySide6.QtGui import  QFont, QFontMetricsF
from models import Edge, GraphData, Node
from collections.abc import Callable

class GraphLayout:
    def __init__(self, font: QFont, title_font: QFont):
        self.font = font
        self.title_font = title_font

        self.line_h = 18
        self.padding = 8
        self.padding_x = 20
        self.gap_x = 70
        self.gap_y = 100
        self.margin = 30
        self.side_space = 120

        self.graph: GraphData | None = None
        self.node_by_key: dict[str, Node] = {}

    def label(self, node: Node):
        return "<" + node.name + ">" if node.external else node.name
    
    def measure(self, node: Node):
        text_width = QFontMetricsF(self.title_font).horizontalAdvance(self.label(node))
        normal_metrics = QFontMetricsF(self.font)

        for directive in node.directives:
            text_width = max(text_width, normal_metrics.horizontalAdvance(directive))

        node.w = text_width + self.padding_x * 2
        node.h = (len(node.directives) + 1) * self.line_h + self.padding * 2

    def compute(self, graph: GraphData) -> QSize:
        self.graph = graph
        self.node_by_key = {node.key: node for node in graph["nodes"]}

        for node in graph["nodes"]:
            self.measure(node)

        nodes_by_level: dict[int, list[Node]] = {}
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

        def spread(ports: dict[str, list[Edge]], other_key_of: Callable[[Edge], str], field_name: str):
            def other_center_x(edge):
                other = self.node_by_key[other_key_of(edge)]
                return other.x + other.w / 2

            for key, edges in ports.items():
                node = self.node_by_key[key]
                edges.sort(key=other_center_x)

                for i, edge in enumerate(edges):
                    x = node.x + node.w * (i + 1) / (len(edges) + 1)
                    setattr(edge, field_name, x)

                    if field_name == "end_x":
                        edge.end_index = i

        spread(top_ports, lambda edge: edge.source, "start_x")
        spread(bottom_ports, lambda edge: edge.target, "end_x")

    def route(self, edge: Edge) -> list[tuple[float, float]]:
        includer = self.node_by_key[edge.source]
        included = self.node_by_key[edge.target]

        if edge.side_route:
            return self.side_route(includer, included)
        
        return self.route_up(edge, includer, included)
    
    def route_up(self, edge: Edge, includer: Node, included: Node):
        start_x = edge.start_x
        end_x = edge.end_x
        start_y = included.y
        end_y = includer.y + includer.h

        if abs(start_x - end_x) < 15:
            return [(start_x, start_y), (start_x, end_y)]

        high_y = includer.row_bottom + self.gap_y * 0.3 + edge.end_index * 5
        channel_x = self.find_channel(start_x, end_x, includer, included)

        if channel_x == start_x:
            return [
                (start_x, start_y),
                (start_x, high_y),
                (end_x, high_y),
                (end_x, end_y),
            ]

        low_y = included.y - self.gap_y * 0.3
        channel_x += edge.end_index * 6
        return [
            (start_x, start_y),
            (start_x, low_y),
            (channel_x, low_y),
            (channel_x, high_y),
            (end_x, high_y),
            (end_x, end_y),
        ]
    
    def find_channel(self, start_x, end_x, includer: Node, included: Node):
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

        return [(start_x, start_y), (out_x, start_y), (out_x, end_y), (end_x, end_y)]