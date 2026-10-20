# ACRE Generative UI — Component Registry Maintenance & Zero-Parser Extensibility

## 1. Architectural Principle: Zero-Parser Extensibility

In traditional NLU and generative systems, adding a new UI component requires writing custom intent parsers, regex patterns, translation dictionaries, or modifying downstream prompt templates.

In ACRE Generative UI:
- **Zero Query Regex**: Components never inspect raw user strings or query text.
- **Zero Translation Synonyms**: Supported intents and semantic roles are canonical and language-neutral.
- **Schema-Driven Discovery**: Components are registered declaratively using `UniversalComponentSchema`. The system grounds them purely through the Canonical Semantic Graph (CSG), Gemma Embedding 2 semantic retrieval, and typed prop contracts.

---

## 2. Component Registration Contract

Every component in the library is declared in `src/acre/reference_app/component_registry.py` via `UniversalComponentSchema`:

```python
@dataclass
class UniversalComponentSchema:
    id: str                                  # Canonical schema ID (e.g. "countdown_timer")
    title: str                               # Human-readable title
    family: str                              # One of: information, visualization, forms, productivity, commerce, workflow
    description: str                         # Semantic documentation
    supported_intents: List[str]             # Canonical semantic intents (e.g. ["focus_timer", "pomodoro"])
    supported_actions: List[str]             # Interaction contract actions (e.g. ["start_timer", "pause_timer"])
    props_schema: Dict[str, Any]             # Typed prop contract { prop_name: expected_type }
    default_props: Dict[str, Any]            # Non-empty, valid fallback/preview props
    required_props: List[str]                # Strictly mandatory props
    metadata: Dict[str, Any] = field(default_factory=dict)
```

### Supported Families
1. **`information`**: Stat cards, alerts, user profiles, announcements, system monitors, badges, feeds.
2. **`visualization`**: Bar, line, area, donut, radar, scatter, funnel, gauge, heatmap charts, cohorts.
3. **`forms`**: Text inputs, multi-selects, sliders, rating inputs, color pickers, signatures, wizards.
4. **`productivity`**: Tasks, checklists, calendars, kanban, timers, stopwatches, pomodoro clocks, timesheets.
5. **`commerce`**: Product cards, shopping carts, checkout forms, pricing tiers, receipts, subscriptions.
6. **`workflow`**: Code editors, file trees, audit logs, permissions matrices, feature flags, API keys, webhooks.

---

## 3. Step-by-Step Guide: Adding a 101st Component

To add a new component (e.g. `voice_memo_recorder`):

### Step 1: Declare Schema in `component_registry.py`
```python
UniversalComponentSchema(
    id="voice_memo_recorder",
    title="Voice Memo Recorder",
    family="productivity",
    description="Interactive audio memo recording interface with waveform visualizer and audio controls.",
    supported_intents=["record_audio", "voice_memo", "audio_note"],
    supported_actions=["start_recording", "stop_recording", "play_audio", "delete_recording"],
    props_schema={
        "title": str,
        "duration_seconds": (int, float),
        "waveform_data": list,
        "is_recording": bool,
    },
    default_props={
        "title": "Meeting Voice Memo",
        "duration_seconds": 45,
        "waveform_data": [20, 45, 80, 60, 30, 90, 75, 40],
        "is_recording": False,
    },
    required_props=["title"],
)
```

### Step 2: Add Component Renderer in `app_html.py`
In `mountComponentRenderer(node, container)`:
```javascript
else if (cid === 'voice_memo_recorder') {
  const isRec = !!p.is_recording;
  container.innerHTML = `
    <div class="space-y-3">
      <div class="flex items-center justify-between text-xs">
        <span class="font-bold">${p.title || 'Voice Memo'}</span>
        <span class="font-mono text-slate-500">${p.duration_seconds || 0}s</span>
      </div>
      <div class="flex items-center justify-center gap-2">
        <button onclick="dispatchComponentAction('${node.id}', '${isRec ? 'stop_recording' : 'start_recording'}', {})"
                class="px-4 py-2 rounded-lg ${isRec ? 'bg-rose-600 animate-pulse' : 'bg-indigo-600'} text-white font-semibold text-xs">
          ${isRec ? '⏹ Stop' : '🎤 Record'}
        </button>
      </div>
    </div>
  `;
}
```

### Step 3: Register Action Handler in `interaction_engine.py`
In `dispatch_action(scene_graph, event)`:
```python
elif action_name in ["start_recording", "stop_recording"]:
    props["is_recording"] = (action_name == "start_recording")
    updated_fields["is_recording"] = props["is_recording"]
```

### Step 4: Run Tests
Rebuild the semantic retrieval index whenever a component or its indexed description,
intents, examples or property descriptions change. The builder reads the complete
registry plus the Phase 7 domain extensions; the size is not hard-coded.

```powershell
.\.venv\Scripts\python.exe scripts/precompute_catalog_embeddings.py
.\.venv\Scripts\python.exe scripts/precompute_catalog_embeddings.py --check
.\.venv\Scripts\python.exe -m pytest tests/test_genui_catalog_index.py -q
```

The builder uses the locally cached EmbeddingGemma 2 model, chooses CPU/CUDA
automatically (override with `--device`), and publishes vectors and the manifest
atomically in `catalog_embeddings.npz`. `--check` needs no embedding model.
The runtime validates component coverage, source-document fingerprints, model ID,
dimensions and normalized finite vectors on initialization. A stale index fails
with the rebuild command instead of silently omitting components. Restart a running
server after rebuilding the NPZ; Python autoreload may not watch binary files.

Run `pytest tests/test_genui_multi_instance.py tests/test_genui_component_library.py` to verify:
- 100% schema contract compliance.
- 0 missing default props.
- Unbroken acyclic SceneGraph DAG integrity.
