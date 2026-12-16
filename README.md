# Creative Toolchain Agent

**Clean-room, MIT-licensed creative-process agent.**

A standalone MCP server + lightweight router that implements the routing and safety rules for:

| Domain | Capability | Implementation |
|--------|------------|----------------|
| Combinatorial search | Plan → cost estimate → user confirm → exhaustive evaluate → ranked results | `BruteGeniusEngine` |
| Image editing | Non-destructive layers, preview, export only on request | `PeditEngine` (Pillow) |
| Audio mix / duck | Import → volume / duck → generate ffmpeg → render on confirm | `CallikinoEngine` |
| Video → Premiere | Deterministic sequence → xmeml XML (no LLM-written timelines) | `ShortcutEngine` |
| CAD (Computer-Aided Design) | Parametric feature tree → OpenSCAD / JSON; tolerance optimization via Brute Genius | `CadEngine` |

This repository is an independent clean-room implementation. It does **not** copy code from Freefall, Brute Genius, pedit, callikino, or the-shortcut. It follows the public architectural ideas described in the master prompt (plan-first search, non-destructive image ops, in-memory audio state, deterministic Premiere export) and provides working local engines plus an MCP surface so any host (including Freefall-compatible clients) can call the tools.

## Master system prompt

See [`prompts/system.md`](prompts/system.md). Load it into your planner / decision model.

Key safety rules enforced by the tools:

- `brute_genius_launch` requires `confirmed=True`
- `pedit_export` and `callikino_render` require `confirmed=True`
- Brute plans report cost before any execution
- Image and audio state stay non-destructive until explicit export/render

## Install

```bash
cd creative-toolchain-agent
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
# optional: ffmpeg on PATH for actual audio renders
```

## Run the MCP server

```bash
creative-agent-mcp
# or
python -m creative_agent.server
```

Register the stdio server with any MCP client / Freefall-compatible host that supports external MCP tools.

## Demo router (no LLM)

```bash
creative-agent
# or
python -m creative_agent.agent
```

Type natural-language requests such as:

- “find best EQ settings”
- “edit this image”
- “duck the music under speech”
- “export rough cut to Premiere”
- “optimize CAD tolerance” / “design a parametric bracket”

The demo router only shows the intended tool sequence; production hosts should use an LLM with the system prompt and the live MCP tools.

## Tool summary

### Brute Genius style

- `brute_genius_plan(space, objective, max_cost_usd)` → cost estimate, plan_id
- `brute_genius_launch(plan_id, confirmed=True)` → evaluates all combinations
- `brute_genius_results(plan_id, top_k=10)`
- `brute_genius_status` / `brute_genius_kill`

### Image (pedit style)

- `pedit_project_open(path)`
- `pedit_apply(project_id, operation, params)`
- `pedit_preview(project_id)`
- `pedit_review(project_id)`
- `pedit_export(project_id, out_path, confirmed=True)`

Supported operations include brightness, contrast, color/saturation, sharpness, blur, sharpen, grayscale, autocontrast, flip, rotate, resize.

### Audio (callikino style)

- `callikino_import_asset(path, name, kind)`
- `callikino_set_volume(name, level_db)`
- `callikino_audio_duck(music, speech, duck_db)`
- `callikino_generate_ffmpeg_command(output)`
- `callikino_render(output, confirmed=True)`

### Video → Premiere (the-shortcut style)

- `shortcut_new_sequence` / `shortcut_add_clip` / `shortcut_export_premiere`
- `shortcut_premiere(project_dir, run_dir)` — expects `project_dir/clips.json`

### CAD — Computer-Aided Design (not cars)

- `cad_project_new(name, units='mm', parameters={...})`
- `cad_set_parameter(project_id, name, value)`
- `cad_add_feature(project_id, kind, params)` — box, cylinder, sphere, hole, fillet, …
- `cad_list_features` / `cad_export_openscad` / `cad_export_json`
- `cad_optimize_hint` → feed `suggested_space` into `brute_genius_plan` for tolerance / thickness search

## Integration with Freefall (or similar)

1. Run this package as an MCP server.
2. Point the host’s MCP client at the stdio command:  
   `python -m creative_agent.server`
3. Load `prompts/system.md` as the planner system prompt (or merge with the host’s existing prompt).
4. Route specialized creative intents to these tools; keep native screen/voice for everything else.

Freefall itself is MIT-licensed and lives at https://github.com/walidboulanouar/freefall. This agent is deliberately clean-room so it can be used alongside or independently of any particular host.

## License

MIT — see [LICENSE](LICENSE).

## Limitations (honest)

- Brute scoring uses simple local heuristics; plug in real domain evaluators for production.
- Audio ducking is a static gain approximation, not true sidechain compression.
- Premiere XML is minimal xmeml; complex timelines, effects, and multi-track audio need a fuller compiler.
- No real GUI automation is included; pair with a screen/voice agent for that layer.

Contributions that improve scoring functions, filter graphs, or XML fidelity are welcome under the same MIT license.
