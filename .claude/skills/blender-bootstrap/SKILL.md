---
name: blender-bootstrap
description: Start Blender with MCP for a Seia environment on Windows.
---

Check .claude/blender-bootstrap.json and set active_environment to the intended environment ID.
Run scripts/start_blender.ps1 -StatusOnly first. Respect any open Blender session and unsaved changes.
Run scripts/start_blender.ps1 from this skill on demand, then verify the open file in Blender MCP.
Generation runs separately through sensei/scripts/seia.py. Never submit a paid job at startup.
