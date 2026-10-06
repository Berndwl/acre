"""
ACRE-RW: Real-World Repository Adapter.
Provides uniform access to code files, test suites, and git history without environment coupling.
"""

from __future__ import annotations
import os
import subprocess
from typing import Dict, List, Any, Optional
from dataclasses import dataclass

from src.acre.realworld.repository.graph import RepositoryGraph, GraphNode, NodeType


@dataclass
class GitCommitInfo:
    hash: str
    author: str
    message: str
    timestamp: float
    changed_files: List[str]


class RepositoryAdapter:
    """
    Uniform adapter for inspecting repository code and version control.
    """

    def __init__(self, root_dir: str):
        self.root_dir = os.path.abspath(root_dir)
        self._graph: Optional[RepositoryGraph] = None

    @property
    def graph(self) -> RepositoryGraph:
        if self._graph is None:
            self._graph = RepositoryGraph.build_from_directory(self.root_dir)
        return self._graph

    def read_file(self, rel_path: str, max_lines: int = 500) -> Optional[str]:
        p = os.path.join(self.root_dir, rel_path)
        if not os.path.exists(p):
            return None
        try:
            with open(p, "r", encoding="utf-8", errors="ignore") as f:
                lines = [f.readline() for _ in range(max_lines)]
            return "".join(lines)
        except Exception:
            return None

    def list_files(self, extension: Optional[str] = None) -> List[str]:
        matched = []
        for root, _, files in os.walk(self.root_dir):
            for f in files:
                if extension is None or f.endswith(extension):
                    rel = os.path.relpath(os.path.join(root, f), self.root_dir).replace("\\", "/")
                    if not any(part.startswith(".") for part in rel.split("/")):
                        matched.append(rel)
        return matched

    def get_recent_commits(self, n: int = 5) -> List[GitCommitInfo]:
        """Reads recent git history if repository is git-tracked."""
        try:
            cmd = ["git", "log", f"-n{n}", "--pretty=format:%H%x09%an%x09%at%x09%s"]
            res = subprocess.run(cmd, cwd=self.root_dir, capture_output=True, text=True, timeout=5)
            if res.returncode != 0:
                return []
            commits = []
            for line in res.stdout.splitlines():
                parts = line.strip().split("\t")
                if len(parts) >= 4:
                    h, author, ts, msg = parts[0], parts[1], parts[2], parts[3]
                    # Get changed files
                    f_res = subprocess.run(["git", "diff-tree", "--no-commit-id", "--name-only", "-r", h],
                                           cwd=self.root_dir, capture_output=True, text=True, timeout=5)
                    c_files = [cf.strip() for cf in f_res.stdout.splitlines() if cf.strip()]
                    commits.append(GitCommitInfo(
                        hash=h,
                        author=author,
                        message=msg,
                        timestamp=float(ts),
                        changed_files=c_files,
                    ))
            return commits
        except Exception:
            return []

    def get_diff_against(self, base_revision: str = "HEAD~1") -> str:
        try:
            res = subprocess.run(["git", "diff", base_revision], cwd=self.root_dir, capture_output=True, text=True, timeout=5)
            return res.stdout if res.returncode == 0 else ""
        except Exception:
            return ""

    def search_symbol(self, symbol_name: str) -> List[GraphNode]:
        """Locates nodes matching symbol_name in repository graph."""
        res = []
        sym_lower = symbol_name.lower()
        for node in self.graph.nodes.values():
            if node.name.lower() == sym_lower:
                res.append(node)
        return res
