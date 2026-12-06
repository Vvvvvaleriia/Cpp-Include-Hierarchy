import re
from dataclasses import dataclass, field
from pathlib import Path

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
    label_index: int = 0

class Analysis:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.files = {}
        self.includes = {}

    def load(self):
        for path in self.folder.iterdir():
            if path.is_file() and path.suffix.lower() in (".cpp", ".h", ".rc"):
                self.files[path.name.lower()] = path.name
        
        for file_name in self.files.values():
            self.includes[file_name] = self.parse(file_name)

    def parse(self, file_name: str) -> list[dict[str, str]]:
        file_bytes = (self.folder / file_name).read_bytes()
        
        if file_bytes.startswith((b"\xff\xfe", b"\xfe\xff")):
            source_code = file_bytes.decode("utf-16")
        else:
            try:
                source_code = file_bytes.decode("utf-8-sig")
            except UnicodeDecodeError:
                source_code = file_bytes.decode("cp1251")

        source_code = re.sub(r"/\*.*?\*/", "", source_code, flags=re.DOTALL)
        source_code = re.sub(r"//.*$", "", source_code, flags=re.MULTILINE)

        include_pattern = re.compile(r'^\s*#\s*include\s*[<"]([^>"]+)[>"]', re.MULTILINE)
        
        includes = []

        for match in include_pattern.finditer(source_code):
            includes.append({
                "name": match.group(1),
                "directive": match.group(0).strip(),
            })

        return includes
    
    def find(self, include_name):
        short_name = re.split(r"[\\/]", include_name)[-1]
        return self.files.get(short_name.lower())
    
    def roots(self):
        included_files = set()

        for include_list in self.includes.values():
            for include in include_list:
                project_file = self.find(include["name"])

                if project_file:
                    included_files.add(project_file)

        all_files = list(self.files.values())
        root_files = [f for f in all_files if f not in included_files]
        
        return root_files if root_files else all_files
    
    def build_graph(self, root_names=None):
        if root_names is None:
            root_names = self.roots()

        nodes = {}
        edges = []
        edge_keys = set()

        def add_node(key, name, external):
            if key not in nodes:
                nodes[key] = Node(key=key, name=name, external=external)
            return nodes[key]
        
        def collect(file_name):
            if file_name in nodes:
                return
            
            node: Node = add_node(file_name, file_name, False)

            for include in self.includes[file_name]:
                node.directives.append(include["directive"])

                project_file = self.find(include["name"])

                if project_file:
                    target_key = project_file
                    collect(project_file)
                else:
                    target_key = "external:" + include["name"].lower()
                    add_node(target_key, include["name"], True)

                edge_key = file_name + "->" + target_key

                if edge_key not in edge_keys:
                    edge_keys.add(edge_key)
                    edges.append(Edge(source=file_name, target=target_key))

        for root_name in root_names:
            collect(root_name)
        self.assign_levels(nodes, edges)

        return {"nodes": list(nodes.values()), "edges": edges}
    
    def assign_levels(self, nodes: dict[str, Node], edges: list[Edge]):
        outgoing: dict[str, list[Edge]] = {}

        for edge in edges:
            outgoing.setdefault(edge.source, []).append(edge)

        state = {}

        def visit(key):
            node = nodes[key]

            if state.get(key) == "done":
                return node.level
            
            state[key] = "visiting"

            level = 0

            for edge in outgoing.get(key, []):
                if state.get(edge.target) == "visiting":
                    edge.cycle = True
                    continue

                level = max(level, visit(edge.target) + 1)

            node.level = level
            state[key] = "done"
            return level
        
        for key in nodes:
            visit(key)