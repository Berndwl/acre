# Deterministic Mermaid Compiler Specification (v7.0-GA)

## 1. Overview

The `MermaidCompiler` (`src/acre/advanced_ui/mermaid_compiler.py`) deterministically converts a `CanonicalDiagramModel` AST into standard, strictly-validated Mermaid.js DSL without any generative LLM inference.

---

## 2. Emission Specifications by Diagram Paradigm

### 2.1 Flowcharts (`flowchart TD` / `flowchart LR`)
- **Shapes by Kind**:
  - `NodeKind.START` / `NodeKind.END` / `shape="rounded"`: `id(["label"])`
  - `NodeKind.DECISION` / `shape="diamond"`: `id{"label"}`
  - `NodeKind.DATABASE` / `shape="cylinder"`: `id[("label")]`
  - `NodeKind.SUBROUTINE` / `shape="subroutine"`: `id[["label"]]`
  - `NodeKind.PROCESS` (default): `id["label"]`
- **Edges by Kind & Style**:
  - Direct: `-->`
  - Conditional True: `-->|Yes|` (or custom condition)
  - Conditional False: `-->|No|`
  - Dotted: `-. label .->` or `-.->`
  - Thick: `== label ==>` or `==>`
  - Bidirectional: `<-->|label|>`

### 2.2 Sequence Diagrams (`sequenceDiagram`)
- Directives: `autonumber` enabled by default.
- Participants:
  - `NodeKind.ACTOR`: `actor id as "label"`
  - `NodeKind.PARTICIPANT`: `participant id as "label"`
- Messages:
  - Synchronous: `source->>target: label`
  - Asynchronous: `source-)target: label`
  - Reply: `source-->>target: label`
  - Activations: `activate target`, `deactivate source`

### 2.3 State Diagrams (`stateDiagram-v2`)
- Initial state: `[*] --> first_state`
- Transitions: `source --> target: event_label`
- Terminal state: `last_state --> [*]`

### 2.4 Entity-Relationship Diagrams (`erDiagram`)
- Entities:
  ```mermaid
  ENTITY_NAME {
      type field_name PK
      type other_field FK
  }
  ```
- Cardinalities:
  - 1:1: `||--||`
  - 1:N: `||--o{`
  - N:M: `}o--o{`

### 2.5 Gantt Charts (`gantt`)
- Directives: `dateFormat YYYY-MM-DD`, `title <title>`
- Sections and Tasks:
  ```mermaid
  section Section Title
      Task Label :status, id, start_date, duration
  ```

---

## 3. String Sanitization Matrix

| Input Character | Sanitized Output | Purpose |
|-----------------|------------------|---------|
| `"`             | `#quot;`         | Prevents Mermaid string literal syntax breakage |
| `<script>`      | ` ` (stripped)   | Prevents script injection & XSS |
| `\|`            | `&#124;`         | Prevents delimiter collision in edge labels |
| `\r\n`, `\n`    | ` ` (space)      | Prevents unintended statement termination |
