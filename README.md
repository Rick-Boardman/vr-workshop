# Workshop

Private experimental toolkit for local, in-session game changes. Hosts own their
art direction, prompts, permissions, budgets, world, assets and save history.
No hosted endpoint, credentials, generated models or game data ship here.

## Development

Use Node 26, Python 3.12 with Pillow, NumPy, SciPy and scikit-image.
Run `npm ci --ignore-scripts` and `npm run build`. Tests use disposable
inputs and require no AI account. Live rendering uses Blender 5.3 and the
ComfyUI container with the FLUX Schnell FP8 checkpoint. The fixed worker
uses Podman and a loopback WebSocket. Do not expose it as a public service.

## Host contract

Install the tagged package with the pinned Halo, Arcade and Three.js peers.
Include its `python` directory on the trusted server's import path. Create
`rb_workshop.Workshop` with a schema-aware generation callback, private
scratch and model directories, Blender path, container, XYZ bound pairs,
visual standard and movement trial rules. Supply a fresh private job folder
for each direct `create_rig` call. `rb_workshop.generation.develop` creates
one automatically. It takes named plan, controller, check_rig, draw and
check_source briefs, stage API text, source excerpts, place labels and an
operation scope. Feed the staged evidence to `inspect_image`. A failed
criterion blocks approval regardless of total score.

Use `./models` to create a model library with a host URL function and optional
legacy adapter. Use `./worker` only in a dedicated worker with a trusted
QuickJS factory, drawing API, motion source, scene adapter, bounds, test
positions and visibility predicate. `./runtime` owns trial and live worker
lifetimes. Pass its trial function, model library and near test position
to `previewStudio` from `./preview`. Dispose live ticks and close previews
on exit. Guest programs stay inside QuickJS.

Use `./drafts` to archive attempts, record the best non-regressing candidate,
derive repair input, and replay creation slots for preview and replacement.
The host caps attempts and provider sessions and decides when to persist.
Rig generation assumes paired walking supports and compatible side and
front studies. Inspect silhouettes and motion before accepting a draft.
