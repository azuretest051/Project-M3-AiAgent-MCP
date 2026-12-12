# Stitch design sync

This frontend is ready to align with [Google Stitch](https://stitch.withgoogle.com) designs.

## How to sync

1. Create or open a Stitch project for **Groww Pulse**.
2. Connect the **Stitch MCP** in Cursor (or export HTML/screenshots).
3. Place screen HTML under `.stitch/designs/` (e.g. `dashboard.html`) and screenshots as `.png`.
4. Ask the agent: *“Sync frontend to Stitch project `<projectId>` using the react-components skill.”*

Until Stitch MCP is connected, the live UI in `src/` is the source of truth (Fraunces + Manrope, leaf/mist tokens).
