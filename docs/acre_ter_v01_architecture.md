# ACRE-TER v0.1 Architecture

The minimal change adds generic temporal evidence metadata and current applicability checks. Historical records retain provenance and support counts. Current availability can block an action until an adapter-provided current observation confirms it. State preconditions use the current observed inventory when available. Availability/state failures no longer automatically erase durable capability skills.

No supplier-specific, warehouse-specific or Minecraft-specific temporal branch was added to the ACRE core.
