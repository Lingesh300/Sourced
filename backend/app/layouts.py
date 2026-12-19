"""Layout settings shared by the picker, approved PDF preview and both exports."""
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Layout:
    title: str
    accent: str
    centered: bool
    divider: str
    name_size: int
    spacing: int
    order: tuple[str, ...]


ACADEMIC = ("education", "skills", "experience", "projects", "achievements")
TECHNICAL = ("skills", "projects", "experience", "education", "achievements")
CAREER = ("experience", "skills", "projects", "education", "achievements")

LAYOUTS = {
    "classic": Layout("Classic", "#111111", True, "line", 18, 6, ACADEMIC),
    "harvard": Layout("Harvard", "#461c23", True, "double", 20, 8,
                      ("education", "experience", "projects", "skills", "achievements")),
    "campus": Layout("Campus", "#146355", False, "band", 21, 7,
                     ("education", "projects", "skills", "experience", "achievements")),
    "developer": Layout("Developer", "#234f87", False, "line", 20, 6, TECHNICAL),
    "minimal": Layout("Minimal", "#222222", False, "none", 18, 4, CAREER),
    "graduate": Layout("Graduate", "#513878", True, "band", 19, 6, ACADEMIC),
    "executive": Layout("Executive", "#203044", False, "double", 22, 9, CAREER),
    "research": Layout("Research", "#55422b", True, "line", 20, 8,
                       ("education", "achievements", "projects", "experience", "skills")),
    "modern": Layout("Modern", "#135569", False, "band", 22, 8,
                     ("skills", "experience", "education", "projects", "achievements")),
    "project-first": Layout("Project First", "#284e36", True, "none", 21, 7,
                            ("projects", "skills", "experience", "education", "achievements")),
}


def catalog():
    return [{"key": key, **asdict(layout)} for key, layout in LAYOUTS.items()]
