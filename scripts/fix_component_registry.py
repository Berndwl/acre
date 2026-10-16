import re

with open('src/acre/reference_app/component_registry.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Add supported_ui_actions to UniversalComponentSchema if not present
if 'supported_ui_actions: List[str]' not in content:
    content = content.replace(
        'allowed_children: List[str] = field(default_factory=list)',
        'supported_ui_actions: List[str] = field(default_factory=list)\n    allowed_children: List[str] = field(default_factory=list)'
    )

def repl(m):
    actions_block = m.group(1)
    found = re.findall(r'ActionMode\.([A-Z_]+)', actions_block)
    standard_modes = []
    ui_actions = []
    for a in found:
        if a in ['VIEW', 'EDIT', 'PREVIEW', 'COMMIT', 'DELETE', 'DRAFT', 'UNSPECIFIED']:
            standard_modes.append(f'ActionMode.{a}')
        else:
            ui_actions.append(a.lower())
    if not standard_modes:
        standard_modes = ['ActionMode.VIEW']
    std_str = ', '.join(standard_modes)
    ui_str = ', '.join([f'"{u}"' for u in ui_actions])
    return f'supported_actions=[{std_str}],\n            supported_ui_actions=[{ui_str}]'

content = re.sub(r'supported_actions=\[([^\]]+)\]', repl, content)

with open('src/acre/reference_app/component_registry.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('Updated component_registry.py successfully!')
