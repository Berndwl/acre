# Interactive Diagram Canvas & Visual Editor Specification (v7.0-GA)

## 1. Architecture

The Interactive Diagram Editor (`diagram_editor` component) provides a dependency-free, native HTML5 & SVG graph editing canvas embedded seamlessly in `src/acre/reference_app/web/app_html.py`.

It enables visual manipulation of `CanonicalDiagramModel` ASTs without requiring a heavyweight React runtime or complex build pipelines.

---

## 2. Interactive Mechanics

### 2.1 Drag-and-Drop Node Positioning
- Each node element maintains an absolute position `(position.x, position.y)`.
- During active dragging, SVG connector paths dynamically recompute in real time using cubic Bézier curves:
  $$\text{Path: } M(x_s, y_s) \to C(cx_1, cy_1, cx_2, cy_2, x_t, y_t)$$
- On `mouseup`, a `move_diagram_node` action is dispatched to the backend, preserving coordinates in the persistent SceneGraph.

### 2.2 Inline Label Editing
- Double-clicking any node triggers an inline edit modal/prompt.
- On confirmation, the updated label is dispatched via `edit_diagram_node`, automatically triggering AST validation and deterministic Mermaid re-compilation.

### 2.3 Visual Node Addition & Deletion
- **Toolbar Actions**:
  - `editorAddNode(nodeId, 'process')`: Spawns a rectangular process step.
  - `editorAddNode(nodeId, 'decision')`: Spawns a diamond decision condition.
  - `editorAddNode(nodeId, 'database')`: Spawns a storage cylinder.
- **Node Removal**: Clicking the delete indicator (×) on any node purges the node and all connected edges.

### 2.4 Dual-View Mode & Export
- Toggle seamlessly between the **Visual Canvas** and the raw **Mermaid DSL**.
- One-click "Export Mermaid" button copies production-ready Mermaid DSL to the system clipboard.
