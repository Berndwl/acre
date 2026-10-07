# Deprecation policy

A v1 element that must eventually disappear is first marked deprecated, documents its replacement, and remains supported for a defined transition period. Removal occurs only in v2.

Historical `/compile`, `/reason`, `/solve`, `/world`, laboratory, and benchmark routes were never frozen as Public API v1. They are absent by default and may be enabled under the separate `/research` application with `ACRE_ENABLE_RESEARCH_API=true`.
