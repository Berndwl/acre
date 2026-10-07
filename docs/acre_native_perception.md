# Native perception

ACRE separates two perception paths:

1. **Structured Win32 perception** reads windows, control ids, roles, labels, current text, enabled state, and bounds. This is the preferred path when controls are exposed.
2. **Visual perception** captures an allowed window and sends only that image to a configured local vision model. Pixels are observations, never policy or authorization.

Structured and visual results remain distinct evidence sources. Model-produced visual descriptions are `MODEL_PROPOSAL`; they do not become `VERIFIED_CURRENT_RESULT` until checked against the application or another authoritative observation.

The controlled smoke run validated structured perception. A real Gemma 4 12B vision probe identified the empty Street, City and Postcode fields, Priority checkbox, Save button, and the ready status. It incorrectly reported the unchecked checkbox as checked and omitted the non-interactive safety notice. This is one probe, not a visual benchmark verdict, and it demonstrates why pixels/model output cannot self-verify state.
