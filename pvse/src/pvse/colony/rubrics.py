"""Binary rubric questions per unit kind, and the critic answer contract."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Question:
    id: str
    text: str


@dataclass(frozen=True)
class Rubric:
    kind: str
    questions: tuple[Question, ...]

    def to_dict(self) -> dict[str, object]:
        return {"kind": self.kind, "questions": [{"id": q.id, "text": q.text} for q in self.questions]}


_RUBRICS: dict[str, Rubric] = {
    "outline": Rubric(
        "outline",
        (
            Question("single_thread", "Every beat belongs to the one idea in the brief."),
            Question("ordered_progress", "Each beat moves the explanation forward and none repeats an earlier beat."),
            Question("concrete_claims", "Each beat names a concrete thing, action or outcome, not filler."),
            Question("hook_first", "The first beat states the idea's most interesting claim or question."),
        ),
    ),
    "title_logline": Rubric(
        "title_logline",
        (
            Question("specific_title", "The title names something specific from the brief, not a generic phrase."),
            Question("logline_uses_brief", "The logline uses the brief's concrete subject or action."),
            Question("logline_fits_title", "The logline explains what the title promises."),
        ),
    ),
    "scene": Rubric(
        "scene",
        (
            Question("matches_beat", "The narration says what the assigned beat says, without adding a different idea."),
            Question("on_screen_narration", "The on-screen text is a short phrase from the narration's idea."),
            Question("concrete", "The narration names a concrete thing, action or outcome from the brief, not filler."),
            Question("fresh", "The narration does not repeat an earlier accepted scene's sentence."),
        ),
    ),
    "scene_hook": Rubric(
        "scene_hook",
        (
            Question("matches_beat", "The narration says what the assigned beat says, without adding a different idea."),
            Question("on_screen_narration", "The on-screen text is a short phrase from the narration's idea."),
            Question("concrete", "The narration names a concrete thing, action or outcome from the brief, not filler."),
            Question("opens_with_hook", "This first scene opens with the idea's most interesting claim or question."),
        ),
    ),
    "background": Rubric(
        "background",
        (
            Question("fits_scene", "The chosen motif suits the mood or subject of this scene's narration."),
            Question("sets_tone", "The chosen motif suits the video's overall look and the first scene."),
        ),
    ),
    "background_after": Rubric(
        "background_after",
        (
            Question("fits_scene", "The chosen motif suits the mood or subject of this scene's narration."),
            Question("distinct_previous", "The chosen motif differs from the previous scene's motif."),
        ),
    ),
    "look": Rubric(
        "look",
        (
            Question("matches_brief", "The look description uses the brief's subject, clothing and setting."),
            Question("visible_facts", "It names visible facts: colours, materials, proportions or clothing, not moods."),
            Question("concise", "It is one or two plain sentences a viewer can picture."),
        ),
    ),
    "stage_captions": Rubric(
        "stage_captions",
        (
            Question("matches_stages", "Each caption describes what happens in its own stage."),
            Question("plain_words", "Captions use plain everyday words a viewer understands at a glance."),
            Question("distinct_captions", "Captions do not repeat each other."),
        ),
    ),
    "plan_review": Rubric(
        "plan_review",
        (
            Question("fits_brief", "The plan's title and choices match the brief's subject and constraints."),
            Question("clear_title", "The title is short, specific and not generic."),
            Question("consistent", "The chosen options agree with each other and with the brief."),
        ),
    ),
}


def rubric_for(kind: str, *, index: int | None = None, has_previous: bool = False) -> Rubric:
    if kind == "scene" and index == 0:
        return _RUBRICS["scene_hook"]
    if kind == "background":
        return _RUBRICS["background_after"] if has_previous else _RUBRICS["background"]
    return _RUBRICS.get(kind, Rubric(kind, ()))
