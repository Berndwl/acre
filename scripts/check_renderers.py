from acre.reference_app.component_registry import UniversalComponentRegistry

reg = UniversalComponentRegistry()
html = open('src/acre/reference_app/web/app_html.py', encoding='utf-8').read()

missing = []
for c in reg.list_all():
    cid_token = f"'{c.id}'"
    if cid_token not in html:
        missing.append(c.id)

print(f"Total in registry: {len(reg.list_all())}")
print(f"Missing explicit renderer in app_html.py: {len(missing)}")
print("Missing:", missing)
