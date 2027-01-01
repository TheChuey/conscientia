"""squads doorway: the squads HTTP routes and the one module other components import from this component.

Four routers (server.py mounts all four):

    router          /api/squads-architect/*   squad blueprints, members, per-agent prompts and tools
    folders_router  /api/squads/*             squad folders (library/squads/<id>/squad.json), drafts, rename,
                    /api/conscientia-steps/*       and the Conscientia steps and their code
                    /api/blocks/*             what is inside a part, step or tool; copy, change and delete
    skills_router   /api/skills/*             the skills in library/skills (by section, with TOC.md) and
                    /api/skill-paths/*        the folders each squad last used
    prompt_starter_router /api/prompt-starter/* the builder's Prompt Starter: Lead templates, saved choices
                    and templates, model fill-in, agent-definition check, tool sections

Runs go through /api/orchestration/run/start. Agents run skills with the run_skill tool, never through HTTP.

Public API for other components (orchestration reads squad folders through these):
    squad_architect, squad_manager, DEFINITION_FILE,
    normalize_pipeline(pipeline), derive_linear_pipeline(members), validate_pipeline(...),
    memory_cards, logic_squad_memory (what the memory modules of a squad hold)
    buffer_store, logic_squad_buffer (what the buffers of a squad hold)
    logic_buffer_shapes (turns it into the kind of data the next box takes)
"""

from pathlib import Path

import yaml
from fastapi import APIRouter, HTTPException

from core_engine.interface_core_engine import agent_management
from orchestration.interface_orchestration import SkillsHost, skills_host, squad_registry
from squads import logic_blocks, logic_buffer_shapes, logic_prompt_starter as starter, logic_squad_buffer, logic_squad_memory
from squads.logic_squad_folders import (
    DEFINITION_FILE,
    derive_linear_pipeline,
    normalize_pipeline,
    squad_manager,
    validate_pipeline,
)
from squads.logic_squad_buffer import buffer_store
from squads.logic_squad_memory import memory_cards
from squads.logic_squads import squad_architect
from squads.schemas_squads import (
    AgentPromptRequest,
    ArrowCheckRequest,
    BlockCode,
    BlockCopy,
    BlueprintValidation,
    FolderPickRequest,
    MemberCreateRequest,
    BufferSectionIds,
    BufferSectionsSave,
    MemoryCardIds,
    MemoryCardPin,
    SquadBlueprint,
    SquadDraftSave,
    SquadFolderSave,
    SquadRenameRequest,
    SquadRequest,
    StarterChoiceRequest,
    StarterGenerateRequest,
    StarterTemplateRequest,
    StarterTextRequest,
    ToolAssignmentRequest,
)

__all__ = ["DEFINITION_FILE", "derive_linear_pipeline", "folders_router", "buffer_store", "logic_buffer_shapes", "logic_squad_buffer", "logic_squad_memory", "memory_cards",
           "normalize_pipeline", "prompt_starter_router", "router", "skills_router", "squad_architect", "squad_manager",
           "validate_pipeline"]

router = APIRouter(prefix="/api/squads-architect", tags=["Squads"])
folders_router = APIRouter(tags=["Squad folders"])
skills_router = APIRouter(tags=["Skills"])
prompt_starter_router = APIRouter(prefix="/api/prompt-starter", tags=["Prompt Starter"])


def _invoke(func, *args):
    try:
        return func(*args)
    except HTTPException:
        raise
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        # Any other failure still carries its message to the UI, instead of a bare 500 with no
        # detail (which the squad builder showed as a save that did nothing).
        raise HTTPException(status_code=500, detail=f"{type(exc).__name__}: {exc}") from exc


# === squad blueprints: /api/squads-architect =========================================================

@router.get("/overview")
def get_squads_overview():
    try:
        return squad_architect.overview()
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/agents/{agent_id}")
def get_squad_agent(agent_id: str):
    try:
        node = squad_architect.describe_agent(agent_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if node is None:
        raise HTTPException(status_code=404, detail="Agent not found.")
    return node


@router.put("/agents/{agent_id}/prompt")
def set_agent_prompt(agent_id: str, req: AgentPromptRequest):
    try:
        return squad_architect.set_agent_prompt(agent_id, req.prompt)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/blueprints/{squad_id}")
def get_squad_blueprint(squad_id: str):
    blueprint = squad_architect.get_blueprint(squad_id)
    if blueprint is None:
        raise HTTPException(status_code=404, detail="Squad not found.")
    return blueprint


@router.post("/blueprints/validate", response_model=BlueprintValidation)
def validate_squad_blueprint(blueprint: SquadBlueprint):
    return squad_architect.validate(blueprint)


@router.post("/blueprints")
def save_squad_blueprint(blueprint: SquadBlueprint):
    try:
        return squad_architect.save_blueprint(blueprint)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/members", status_code=201)
def create_squad_member(request: MemberCreateRequest):
    try:
        return squad_architect.create_member(
            request.kind, request.agent_id, request.name, request.description, folder=request.folder or None
        )
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/tools/attach")
def attach_agent_tool(request: ToolAssignmentRequest):
    try:
        return squad_architect.attach_tool(request.agent_id, request.tool)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/tools/detach")
def detach_agent_tool(request: ToolAssignmentRequest):
    try:
        return squad_architect.detach_tool(request.agent_id, request.tool)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# === squad folders: /api/squads, /api/conscientia-steps ===================================================

@folders_router.get("/api/squads")
def api_list_squads():
    return {"squads": _invoke(squad_architect.list_folders)}


@folders_router.get("/api/squads/{squad_id}")
def api_get_squad(squad_id: str):
    return _invoke(squad_architect.folder_detail, squad_id)


@folders_router.post("/api/squads/create")
def api_create_squad(req: SquadRequest):
    return _invoke(squad_architect.create_folder, req.name, req.description)


@folders_router.put("/api/squads/{squad_id}")
def api_save_squad(squad_id: str, req: SquadFolderSave):
    """Save a squad. A part whose prompt was changed is first replaced with the user's own copy of it."""
    return _invoke(logic_blocks.save_squad, squad_id, req)


@folders_router.put("/api/squads/{squad_id}/draft")
def api_save_squad_draft(squad_id: str, req: SquadDraftSave):
    """Keep the builder's unsaved work; it is restored when the squad is opened again."""
    return _invoke(squad_manager.write_draft, squad_id, req.data, req.base)


@folders_router.delete("/api/squads/{squad_id}/draft")
def api_delete_squad_draft(squad_id: str):
    return {"deleted": _invoke(squad_manager.delete_draft, squad_id)}


@folders_router.get("/api/squads/{squad_id}/memory")
def api_memory_cards(squad_id: str):
    """What each memory module of a squad holds, newest first."""
    return {"modules": _invoke(memory_cards.cards, squad_id)}


@folders_router.post("/api/squads/{squad_id}/memory/delete")
def api_delete_memory_cards(squad_id: str, req: MemoryCardIds):
    return {"deleted": _invoke(memory_cards.delete, squad_id, req.card_ids)}


@folders_router.patch("/api/squads/{squad_id}/memory/{card_id}")
def api_pin_memory_card(squad_id: str, card_id: str, req: MemoryCardPin):
    return _invoke(memory_cards.pin, squad_id, card_id, req.pinned)


@folders_router.get("/api/squads/{squad_id}/buffers")
def api_buffers(squad_id: str):
    """The sections each buffer of a squad holds, with how each one starts."""
    return {"buffers": _invoke(buffer_store.overview, squad_id)}


@folders_router.get("/api/squads/{squad_id}/buffers/{section_id}")
def api_buffer_section(squad_id: str, section_id: str):
    """One section with its whole text."""
    return _invoke(buffer_store.section, squad_id, section_id)


@folders_router.post("/api/squads/{squad_id}/buffers/save")
def api_save_buffer_sections(squad_id: str, req: BufferSectionsSave):
    """Save sections for later runs, or stop saving them."""
    return {"changed": _invoke(buffer_store.save, squad_id, req.section_ids, req.saved)}


@folders_router.post("/api/squads/{squad_id}/buffers/delete")
def api_delete_buffer_sections(squad_id: str, req: BufferSectionIds):
    return {"deleted": _invoke(buffer_store.delete, squad_id, req.section_ids)}


@folders_router.get("/api/conscientia-steps")
def api_list_conscientia_steps():
    """The Conscientia steps a Lead squad can use, as the builder shows them."""
    return {"steps": _invoke(squad_architect.list_steps)}


@folders_router.get("/api/conscientia-steps/{step_id}/code")
def api_conscientia_step_code(step_id: str):
    """The Python a Conscientia step runs (shown read-only in the Squad folders inspector)."""
    return _invoke(squad_architect.step_code, step_id)


@folders_router.get("/api/blocks/{kind}/{block_id}")
def api_look_inside(kind: str, block_id: str):
    """What a part, step or tool is made of: its stages, the code of each, and who uses it."""
    return _invoke(logic_blocks.look_inside, kind, block_id)


@folders_router.post("/api/blocks/part/{part_id}/copy", status_code=201)
def api_copy_part(part_id: str, req: BlockCopy):
    return _invoke(logic_blocks.copy_part, part_id, req.name)


@folders_router.put("/api/blocks/{kind}/{block_id}")
def api_save_block_code(kind: str, block_id: str, req: BlockCode):
    return _invoke(logic_blocks.save_code, kind, block_id, req.file, req.code)


@folders_router.delete("/api/blocks/{kind}/{block_id}")
def api_delete_block(kind: str, block_id: str):
    return _invoke(logic_blocks.delete_block, kind, block_id)


@folders_router.post("/api/squads/check-arrows")
def api_check_arrows(req: ArrowCheckRequest):
    """What each arrow carries and whether the handoff works, for a pipeline that is not saved yet."""
    return _invoke(squad_architect.check_arrows, req)


@folders_router.post("/api/squads/pick-folder")
def api_pick_folder(req: FolderPickRequest):
    """The folder window of this computer; ``folder`` is '' when the user closed it."""
    folder, message = SkillsHost.pick_folder("Which folder should this box use?", req.initial)
    return {"folder": folder or "", "message": "" if folder else message}


@folders_router.post("/api/squads/rename")
def api_rename_squad(req: SquadRenameRequest):
    return _invoke(squad_manager.rename_squad, req.name, req.new_name)


@folders_router.post("/api/squads/delete")
def api_delete_squad(req: SquadRequest):
    return _invoke(squad_architect.delete_folder, req.name)


# === skills: /api/skills, /api/skill-paths ===========================================================

@skills_router.get("/api/skills")
def api_list_skills():
    """The sections (folders under scripts-skills/), each with its skills, and TOC.md (brought up to date)."""
    return {"sections": skills_host.catalog(), "root": "library/skills", "toc": skills_host.toc()}


@skills_router.get("/api/skills/{name}")
def api_get_skill(name: str):
    """One skill: its .md, its commands and the "# Skill" block an agent with it gets."""
    return _invoke(skills_host.detail, name)


@skills_router.get("/api/skills/{name}/code")
def api_skill_code(name: str):
    """The skill's .md, tests/cases.json and scripts, shown read-only ("View skill")."""
    return _invoke(skills_host.code, name)


@skills_router.get("/api/skill-paths/{squad_id}")
def api_skill_paths(squad_id: str):
    """The output folder and assets path the squad's last run used (the windows offer them again), with
    the assets folder's files."""
    if squad_registry.get_squad(squad_id) is None:
        raise HTTPException(status_code=404, detail=f"There is no squad '{squad_id}'.")
    last = skills_host.last_paths(SkillsHost.squad_key(squad_id))
    exists = bool(last["assets"]) and Path(last["assets"]).is_dir()
    return {"squad_id": squad_id, **last, "assets_exists": exists,
            "files": SkillsHost.asset_files(last["assets"]) if exists else []}


# === Prompt Starter: /api/prompt-starter ==============================================================

def _starter(func, *args):
    """_invoke, with a malformed YAML definition also reported as a 400."""
    try:
        return _invoke(func, *args)
    except (TypeError, yaml.YAMLError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@prompt_starter_router.get("/defaults")
def starter_defaults():
    return {
        "agent": _starter(agent_management.render_prompt_starter_definition),
        "subagent": _starter(squad_registry.default_subagent_template),
        **_starter(starter.lead_templates),  # "lead" and "lead_subagent"
    }


@prompt_starter_router.post("/parse-agent")
def starter_parse_agent(request: StarterTextRequest):
    return _starter(starter.parse_prompt_starter_agent, request.content)


@prompt_starter_router.get("/choices")
def starter_choices():
    return {"choices": _starter(starter.get_choices)}


@prompt_starter_router.post("/choices")
def starter_add_choice(request: StarterChoiceRequest):
    return {"choices": _starter(starter.add_choice, request.variable, request.value)}


@prompt_starter_router.post("/choices/delete")
def starter_delete_choice(request: StarterChoiceRequest):
    return {"choices": _starter(starter.remove_choice, request.variable, request.value)}


@prompt_starter_router.post("/generate")
def starter_generate(request: StarterGenerateRequest):
    return {"text": _starter(starter.generate_text, request.model, request.prompt)}


@prompt_starter_router.get("/templates")
def starter_templates():
    return {"templates": _starter(starter.get_templates)}


@prompt_starter_router.post("/templates")
def starter_save_template(request: StarterTemplateRequest):
    return {"templates": _starter(starter.save_template, request.name, request.body)}


@prompt_starter_router.delete("/templates/{name}")
def starter_delete_template(name: str):
    return {"templates": _starter(starter.delete_template, name)}


@prompt_starter_router.get("/tools-section")
def starter_tools_section(names: str = ""):
    """The '## Available Tools' section a save writes into an agent's prompt for these tools."""
    return {"content": _starter(starter.tools_section, [name for name in names.split(",") if name.strip()])}


@prompt_starter_router.get("/tools/{name}/instructions")
def starter_tool_instructions(name: str):
    return {"content": _starter(starter.tool_instructions, name)}
