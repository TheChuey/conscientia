# file_manager/ — the workspace file manager

| File | What it holds |
| --- | --- |
| `interface_file_manager.py` | The doorway: `/api/file-manager/*` (roots, list, tree, read, write, create, delete, move) and the elFinder connector `/api/elfinder/connector`; the public API is `file_backend`. A request may name a `folder` of its own in place of the selected root, only from this computer; the builder's File Manager widget does. |
| `schemas_file_manager.py` | The request models. |
| `logic_file_manager.py` | `FileBackendService` (`file_backend`): the selected root (from `file_manager_roots` in `path_change/paths.json`, else `workspace/`), safe path resolution, and every file operation. The agents' file tools and the Lead's Save-to-file step use it. `using_folder` points them to another folder while one box of a squad runs. |
| `workspace/` | The workspace (a data folder): the File Manager's default root and where agents' file tools save by default. It holds `project.json`, the project settings behind `GET/POST /api/project` and the `project_status` tool. Its path is `editor_files.PROJECT_ROOT`, set in `editor/logic_editor.py` because this component imports `editor`. |
