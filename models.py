from dataclasses import dataclass, field
from typing import TypedDict

@dataclass
class Node:
    key: str
    name: str
    external: bool
    level: int = -1
    directives: list[str] = field(default_factory=list)

    x: float = 0
    y: float = 0
    w: float = 0
    h: float = 0
    row_bottom: float = 0

@dataclass
class Edge:
    source: str
    target: str

    cycle: bool = False
    side_route: bool = False

    start_x: float = 0
    end_x: float = 0
    end_index: int = 0

class GraphData(TypedDict):
    nodes: list[Node]
    edges: list[Edge]