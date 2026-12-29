"""Command line for the 3D Character Studio: `python -m pvse.studio3d.cli ...`."""

import json
from typing import Any, Optional

import typer

from .service import Studio3DService

app = typer.Typer(help="3D Character Studio: build, animate and render 3D characters.", no_args_is_help=True)
project_app = typer.Typer(help="Manage 3D projects.", no_args_is_help=True)
character_app = typer.Typer(help="Manage characters in a project.", no_args_is_help=True)
anim_app = typer.Typer(help="Manage animation clips.", no_args_is_help=True)
app.add_typer(project_app, name="project")
app.add_typer(character_app, name="character")
app.add_typer(anim_app, name="anim")


def _service() -> Studio3DService:
    return Studio3DService()


def _fail(message: str, code: int = 1) -> None:
    typer.echo(f"Error: {message}", err=True)
    raise typer.Exit(code)


@project_app.command("new")
def project_new(name: str = typer.Argument(..., help="Project name.")) -> None:
    """Create a project."""
    try:
        project = _service().create_project(name)
    except Exception as exc:
        _fail(str(exc))
    typer.echo(f"{project['id']}  {project['name']}")


@project_app.command("list")
def project_list() -> None:
    """List projects."""
    for project in _service().list_projects():
        typer.echo(f"{project['id']}  {project['name']}")


@character_app.command("new")
def character_new(
    project: str = typer.Argument(..., help="Project id or name."),
    name: str = typer.Argument(..., help="Character name."),
    template: str = typer.Option("human", "--template", help="Template: human."),
    height: float = typer.Option(1.8, "--height", help="Height in scene units (metres)."),
) -> None:
    """Create a character from a template."""
    try:
        char = _service().create_character(project, name, template=template, height=height)
    except Exception as exc:
        _fail(str(exc))
    typer.echo(f"{char['id']}  parts={len(char['parts'])} bones={len(char['skeleton'])} height={char['height']}")


@character_app.command("parts")
def character_parts(
    project: str = typer.Argument(..., help="Project id or name."),
    name: str = typer.Argument(..., help="Character id or name."),
) -> None:
    """List the parts of a character."""
    try:
        char = _service().get_character(project, name)
    except Exception as exc:
        _fail(str(exc))
    for part in char["parts"]:
        typer.echo(f"{part['id']:<12} {part['primitive']:<10} bone={part['bone']:<14} material={part.get('material', '')}")


@character_app.command("export")
def character_export(
    project: str = typer.Argument(..., help="Project id or name."),
    name: str = typer.Argument(..., help="Character id or name."),
    out: Optional[str] = typer.Option(None, "--out", help="Output .gltf path."),
) -> None:
    """Export a character as glTF 2.0 (.gltf + .bin)."""
    try:
        result = _service().export_gltf(project, name, out=out)
    except Exception as exc:
        _fail(str(exc))
    typer.echo(result["path"])


@anim_app.command("new")
def anim_new(
    project: str = typer.Argument(..., help="Project id or name."),
    character: str = typer.Argument(..., help="Character id or name."),
    name: str = typer.Argument(..., help="Animation name."),
    preset: str = typer.Option("idle", "--preset", help="idle|walk|run|wave|jump|nod|turn|dance"),
    duration: Optional[float] = typer.Option(None, "--duration", help="Seconds."),
    fps: int = typer.Option(24, "--fps", help="Frames per second."),
) -> None:
    """Create an animation clip from a preset."""
    try:
        anim = _service().create_animation(project, character, name, preset=preset, duration=duration, fps=fps)
    except Exception as exc:
        _fail(str(exc))
    typer.echo(f"{anim['id']}  preset={anim.get('preset')} duration={anim['duration']} fps={anim['fps']}")


@app.command("render")
def render_cmd(
    project: str = typer.Argument(..., help="Project id or name."),
    character: str = typer.Argument(..., help="Character id or name."),
    anim: str = typer.Option("-", "--anim", help="Animation id/name, or '-' for a static hold."),
    profile: str = typer.Option("preview", "--profile", help="draft|preview|hd"),
    view: str = typer.Option("three_quarter", "--view", help="front|three_quarter|side|back"),
    duration: Optional[float] = typer.Option(None, "--duration", help="Seconds."),
) -> None:
    """Render an animation to an MP4."""
    service = _service()
    try:
        if profile not in ("draft", "preview", "hd"):
            raise ValueError(f"Unknown profile: {profile}")
        record = service.render(project, character, animation=None if anim == "-" else anim,
                                camera=view, profile=profile, duration=duration)
        if record.get("status") != "completed":
            raise RuntimeError(record.get("error") or "render failed")
    except Exception as exc:
        _fail(str(exc))
    typer.echo(f"{record['video_path']}  frames={record.get('frames')} fps={record.get('fps')} seconds={record.get('seconds')}")


@app.command("still")
def still_cmd(
    project: str = typer.Argument(..., help="Project id or name."),
    character: str = typer.Argument(..., help="Character id or name."),
    view: str = typer.Option("three_quarter", "--view", help="front|three_quarter|side|back"),
    pose: str = typer.Option("rest", "--pose", help="Pose name (rest, arms_out, wave, sit)."),
    out: str = typer.Option("still.png", "--out", help="Output PNG path."),
) -> None:
    """Render a single PNG still."""
    try:
        record = _service().render_still(project, character, view=view, pose=pose, out=out)
    except Exception as exc:
        _fail(str(exc))
    typer.echo(record["still_path"])


@app.command("show")
def show_cmd(
    project: str = typer.Argument(..., help="Project id or name."),
    as_json: bool = typer.Option(False, "--json", help="Print raw JSON."),
) -> None:
    """Show a project summary."""
    try:
        service = _service()
        pid = service.get_project(project)["id"]
        summary: dict[str, Any] = {
            "project": service.get_project(project),
            "characters": [
                {"id": c["id"], "name": c["name"], "parts": len(c.get("parts", []))}
                for c in service.list_characters(pid)
            ],
            "animations": [
                {"id": a["id"], "name": a.get("name"), "preset": a.get("preset")}
                for a in service.list_animations(pid)
            ],
            "renders": [
                {"id": r["id"], "status": r.get("status"), "video_path": r.get("video_path")}
                for r in service.list_renders(pid)
            ],
        }
    except Exception as exc:
        _fail(str(exc))
    if as_json:
        typer.echo(json.dumps(summary, indent=2))
    else:
        typer.echo(f"project {summary['project']['id']}  {summary['project']['name']}")
        for c in summary["characters"]:
            typer.echo(f"  character {c['id']}  {c['name']}  parts={c['parts']}")
        for a in summary["animations"]:
            typer.echo(f"  animation {a['id']}  preset={a['preset']}")
        for r in summary["renders"]:
            typer.echo(f"  render {r['id']}  {r['status']}  {r['video_path'] or ''}")


def main(argv: Optional[list[str]] = None) -> int:
    try:
        result = app(args=argv, standalone_mode=False)
    except typer.Exit as exc:
        return int(exc.exit_code or 0)
    except SystemExit as exc:
        return int(exc.code or 0)
    return int(result) if isinstance(result, int) else 0


if __name__ == "__main__":
    raise SystemExit(main())
