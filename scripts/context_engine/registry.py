"""
Fleet registry access.

_data/projects.yml is the source of truth for the set of projects the
engine describes. repos.txt (the aggregation input) is a generated surface
regenerated from the registry by `sync`; the crawl reads the registry directly.

The registry also owns the *navigation contract*: the `navigation:` block
carries fleet-wide defaults (depth cap, exclusions, section titles) and each
project may carry a `nav:` block overriding them. `navigator.py` is the only
consumer - it turns those rules plus the corpus folder hierarchy into the
published navigation tree.

Each project's `url` and `branch` end up on a `git clone` command line in
scripts/aggregate.sh, so loading the registry checks them: only
https://github.com/<owner>/<repo> URLs and plain branch names pass, and
anything else fails with the project's name before `sync` writes repos.txt.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .config import KILOCODEIGNORE_PATH, REGISTRY_PATH, REPOS_TXT_PATH


class RegistryError(ValueError):
    """Raised when the registry file is missing or malformed."""


# --- Clone targets -----------------------------------------------------------
#
# repos.txt carries `url#branch` lines to the crawler. A URL is a GitHub HTTPS
# repository URL and nothing else; a branch is letters, digits, `.`, `_`, `/`
# and `-`, never starting with `-`, so neither can reach git as an option.

GITHUB_REPO_URL = re.compile(r"https://github\.com/([A-Za-z0-9._-]+)/([A-Za-z0-9._-]+)")
BRANCH_NAME = re.compile(r"[A-Za-z0-9._/-]+")


def _check_clone_target(name: str, url: str, branch: Optional[str]) -> None:
    match = GITHUB_REPO_URL.fullmatch(url)
    # An owner or repo made of dots alone (`..`, or `...git` once the crawler
    # drops `.git`) would point temp/<repo> and raw_docs/<repo> outside them.
    if not match or any(not part.removesuffix(".git").strip(".")
                        for part in match.groups()):
        raise RegistryError(
            f"project {name!r}: url {url!r} is not https://github.com/<owner>/<repo>")
    if branch is not None and (branch.startswith("-")
                               or not BRANCH_NAME.fullmatch(branch)):
        raise RegistryError(
            f"project {name!r}: branch {branch!r} must use only letters, digits, "
            "'.', '_', '/' and '-', and must not start with '-'")


# --- Navigation contract -----------------------------------------------------
#
# Fleet-wide fallbacks used when `navigation:` omits a key. They are declared
# here (not in the YAML) so a registry that predates the navigation contract
# still builds a sensible sidebar.

DEFAULT_INDEX_NAMES = ("index.md", "README.md", "readme.md", "home.md")
DEFAULT_MAX_DEPTH = 6
DEFAULT_SECTION_TITLES = {
    ".claude": "Claude",
    ".cms": "CMS",
    ".cursor": "Cursor",
    ".devcontainer": "Dev Container",
    ".github": "GitHub",
    ".issues": "Issues",
    ".quests": "Quests",
    "_data": "Data",
    "_includes": "Includes",
    "_layouts": "Layouts",
    "_posts": "Posts",
    "_quests": "Quests",
    "api": "API",
    "docs": "Documentation",
    "faq": "FAQ",
    "src": "Source",
    "ui": "UI",
}


@dataclass
class NavGroup:
    """A curated sidebar section gathering corpus paths that match `patterns`."""

    title: str
    patterns: List[str] = field(default_factory=list)


@dataclass
class NavSpec:
    """Per-project navigation overrides (`nav:` in a registry entry)."""

    title: Optional[str] = None
    order: Optional[int] = None
    max_depth: Optional[int] = None
    exclude: List[str] = field(default_factory=list)
    groups: List[NavGroup] = field(default_factory=list)
    tab: Optional[str] = None


@dataclass
class NavDefaults:
    """Fleet-wide navigation rules (`navigation:` at the top of the registry)."""

    max_depth: int = DEFAULT_MAX_DEPTH
    index_names: List[str] = field(default_factory=lambda: list(DEFAULT_INDEX_NAMES))
    exclude: List[str] = field(default_factory=list)
    publish_hidden: bool = True
    navigate_hidden: bool = False
    section_titles: Dict[str, str] = field(
        default_factory=lambda: dict(DEFAULT_SECTION_TITLES))


@dataclass
class CollectRules:
    """What counts as official documentation (`collect:` in the registry).

    A path is collected when it is a tracked Markdown file, is not excluded,
    or is excluded but matches `include`. Per-project rules extend the
    fleet-wide ones.
    """

    exclude: List[str] = field(default_factory=list)
    include: List[str] = field(default_factory=list)
    hidden_prefix: str = "dot-"


@dataclass
class BrainConfig:
    """Rules for the generated notes (`brain:` in the registry)."""

    concept_min_pages: int = 5
    concept_min_links: int = 3
    concept_max: int = 150
    ai_budget: int = 10
    concept_stop: List[str] = field(default_factory=list)
    concept_aliases: Dict[str, str] = field(default_factory=dict)


# The roles a local model plays (ADR 0005 § 4), by the model server's preset
# name; ai.LOCAL_ROLES holds the same defaults for a build without a registry.
PROCESSING_ROLES = ("chat", "embed", "rerank", "vision")


@dataclass(frozen=True)
class ChunkRules:
    """How pages are cut into sections (`processing.chunk`; chunk.py)."""

    split_at: Tuple[int, ...] = (1, 2, 3)    # heading levels that start a section
    max_chars: int = 2400                    # the hub code index's cap
    min_chars: int = 120                     # shorter sections join the one before


@dataclass
class ProcessingConfig:
    """How the processing plane runs (`processing:` in the registry; ADR 0005 § 5)."""

    roles: Dict[str, str] = field(default_factory=dict)
    chunk: ChunkRules = field(default_factory=ChunkRules)


def _parse_chunk(raw: Any) -> ChunkRules:
    if raw is None:
        return ChunkRules()
    if not isinstance(raw, dict):
        raise RegistryError("`processing.chunk` must be a mapping")
    defaults = ChunkRules()
    split_at = raw.get("split_at", list(defaults.split_at))
    if (not isinstance(split_at, list) or not split_at
            or not all(isinstance(level, int) and not isinstance(level, bool)
                       and 1 <= level <= 6 for level in split_at)):
        raise RegistryError("`processing.chunk.split_at` must list heading levels 1-6")
    sizes = {}
    for key in ("max_chars", "min_chars"):
        value = raw.get(key, getattr(defaults, key))
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            raise RegistryError(f"`processing.chunk.{key}` must be a whole number")
        sizes[key] = value
    if sizes["max_chars"] < 200 or sizes["min_chars"] >= sizes["max_chars"]:
        raise RegistryError("`processing.chunk`: max_chars must be at least 200 "
                            "and larger than min_chars")
    return ChunkRules(split_at=tuple(sorted(set(split_at))), **sizes)


def _parse_processing(raw: Any) -> ProcessingConfig:
    config = ProcessingConfig()
    if raw is None:
        return config
    if not isinstance(raw, dict):
        raise RegistryError("`processing` must be a mapping")
    roles = raw.get("roles") or {}
    if not isinstance(roles, dict):
        raise RegistryError("`processing.roles` must be a mapping")
    for role, model in roles.items():
        if role not in PROCESSING_ROLES:
            raise RegistryError(f"`processing.roles.{role}`: unknown role "
                                f"(known: {', '.join(PROCESSING_ROLES)})")
        if not isinstance(model, str) or not model.strip():
            raise RegistryError(f"`processing.roles.{role}` must name a model")
        config.roles[str(role)] = model.strip()
    config.chunk = _parse_chunk(raw.get("chunk"))
    return config


def _string_list(raw: Any, where: str) -> List[str]:
    if raw is None:
        return []
    if isinstance(raw, str):
        return [raw]
    if not isinstance(raw, list):
        raise RegistryError(f"{where} must be a list")
    return [str(item) for item in raw]


def _parse_collect(raw: Any, where: str) -> CollectRules:
    if raw is None:
        return CollectRules()
    if not isinstance(raw, dict):
        raise RegistryError(f"{where} must be a mapping")
    return CollectRules(
        exclude=_string_list(raw.get("exclude"), f"{where}.exclude"),
        include=_string_list(raw.get("include"), f"{where}.include"),
        hidden_prefix=str(raw.get("hidden_prefix", "dot-")),
    )


def _parse_brain(raw: Any) -> BrainConfig:
    config = BrainConfig()
    if raw is None:
        return config
    if not isinstance(raw, dict):
        raise RegistryError("`brain` must be a mapping")
    for key in ("concept_min_pages", "concept_min_links", "concept_max", "ai_budget"):
        if raw.get(key) is not None:
            if not isinstance(raw[key], int) or raw[key] < 0:
                raise RegistryError(f"`brain.{key}` must be an integer >= 0")
            setattr(config, key, raw[key])
    config.concept_stop = [s.lower() for s in
                           _string_list(raw.get("concept_stop"), "`brain.concept_stop`")]
    aliases = raw.get("concept_aliases") or {}
    if not isinstance(aliases, dict):
        raise RegistryError("`brain.concept_aliases` must be a mapping")
    config.concept_aliases = {str(k).lower(): str(v).lower() for k, v in aliases.items()}
    return config


def _parse_nav_groups(raw: Any, where: str) -> List[NavGroup]:
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise RegistryError(f"{where}: `groups` must be a list")
    groups: List[NavGroup] = []
    for entry in raw:
        if not isinstance(entry, dict) or not entry.get("title"):
            raise RegistryError(f"{where}: each group needs a `title`")
        patterns = entry.get("match") or entry.get("patterns") or []
        if isinstance(patterns, str):
            patterns = [patterns]
        if not isinstance(patterns, list) or not patterns:
            raise RegistryError(
                f"{where}: group {entry['title']!r} needs a non-empty `match` list")
        groups.append(NavGroup(title=str(entry["title"]),
                               patterns=[str(p) for p in patterns]))
    return groups


def _parse_nav_spec(raw: Any, where: str) -> NavSpec:
    if raw is None:
        return NavSpec()
    if not isinstance(raw, dict):
        raise RegistryError(f"{where}: `nav` must be a mapping")
    exclude = raw.get("exclude") or []
    if isinstance(exclude, str):
        exclude = [exclude]
    if not isinstance(exclude, list):
        raise RegistryError(f"{where}: `nav.exclude` must be a list of globs")
    order = raw.get("order")
    max_depth = raw.get("max_depth")
    for key, value in (("order", order), ("max_depth", max_depth)):
        if value is not None and not isinstance(value, int):
            raise RegistryError(f"{where}: `nav.{key}` must be an integer")
    if max_depth is not None and max_depth < 1:
        raise RegistryError(f"{where}: `nav.max_depth` must be >= 1")
    return NavSpec(
        title=str(raw["title"]) if raw.get("title") else None,
        order=order,
        max_depth=max_depth,
        exclude=[str(p) for p in exclude],
        groups=_parse_nav_groups(raw.get("groups"), f"{where}.nav"),
        tab=str(raw["tab"]) if raw.get("tab") else None,
    )


def _parse_nav_defaults(raw: Any) -> NavDefaults:
    defaults = NavDefaults()
    if raw is None:
        return defaults
    if not isinstance(raw, dict):
        raise RegistryError("`navigation` must be a mapping")
    if raw.get("max_depth") is not None:
        if not isinstance(raw["max_depth"], int) or raw["max_depth"] < 1:
            raise RegistryError("`navigation.max_depth` must be an integer >= 1")
        defaults.max_depth = raw["max_depth"]
    if raw.get("index_names") is not None:
        if not isinstance(raw["index_names"], list):
            raise RegistryError("`navigation.index_names` must be a list")
        defaults.index_names = [str(n) for n in raw["index_names"]]
    if raw.get("exclude") is not None:
        if not isinstance(raw["exclude"], list):
            raise RegistryError("`navigation.exclude` must be a list of globs")
        defaults.exclude = [str(p) for p in raw["exclude"]]
    if raw.get("publish_hidden") is not None:
        defaults.publish_hidden = bool(raw["publish_hidden"])
    if raw.get("navigate_hidden") is not None:
        defaults.navigate_hidden = bool(raw["navigate_hidden"])
    if raw.get("section_titles") is not None:
        if not isinstance(raw["section_titles"], dict):
            raise RegistryError("`navigation.section_titles` must be a mapping")
        defaults.section_titles.update(
            {str(k): str(v) for k, v in raw["section_titles"].items()})
    return defaults


@dataclass
class Project:
    name: str
    repo: str
    url: str
    branch: Optional[str] = None
    status: str = "active"
    kind: str = "project"
    description: str = ""
    topics: List[str] = field(default_factory=list)
    aggregate: bool = True
    external: bool = False
    is_self: bool = False              # `self:`: this repository, read from its own checkout
    nav: NavSpec = field(default_factory=NavSpec)
    collect: CollectRules = field(default_factory=CollectRules)

    @property
    def nav_title(self) -> str:
        """Sidebar label for this project (registry override wins)."""
        return self.nav.title or self.name

    @property
    def is_active(self) -> bool:
        return self.status != "archived"

    @property
    def clone_spec(self) -> str:
        """URL line for repos.txt (url#branch when a branch is pinned)."""
        return f"{self.url}#{self.branch}" if self.branch else self.url


@dataclass
class Registry:
    hub: Dict
    projects: List[Project]
    version: int = 1
    navigation: NavDefaults = field(default_factory=NavDefaults)
    collect: CollectRules = field(default_factory=CollectRules)
    brain: BrainConfig = field(default_factory=BrainConfig)
    processing: ProcessingConfig = field(default_factory=ProcessingConfig)

    def nav_ordered(self) -> List[Project]:
        """Active projects in sidebar order (`nav.order`, then registry order)."""
        return [
            project for _, project in sorted(
                ((p.nav.order if p.nav.order is not None else 1000 + i, p)
                 for i, p in enumerate(self.active())),
                key=lambda pair: (pair[0], pair[1].name),
            )
        ]

    def active(self) -> List[Project]:
        return [p for p in self.projects if p.is_active]

    def self_project(self) -> Optional[Project]:
        """The entry for the repository the engine runs from, when it has one."""
        return next((p for p in self.active() if p.is_self), None)

    def get(self, name: str) -> Optional[Project]:
        for project in self.projects:
            if project.name == name:
                return project
        return None


def load_registry(path: Path = REGISTRY_PATH) -> Registry:
    if not path.is_file():
        raise RegistryError(f"registry not found: {path}")
    # Here, not at the top: the MCP server imports ChunkRules through sections.py
    # and runs without PyYAML (PRD NFR3).
    import yaml

    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise RegistryError(f"registry is not valid YAML: {exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("projects"), list):
        raise RegistryError("registry must be a mapping with a `projects` list")

    defaults = data.get("defaults") or {}
    projects: List[Project] = []
    seen = set()
    for raw in data["projects"]:
        if not isinstance(raw, dict):
            raise RegistryError(f"project entry must be a mapping: {raw!r}")
        merged = {**defaults, **raw}
        missing = [key for key in ("name", "repo", "url") if not merged.get(key)]
        if missing:
            raise RegistryError(f"project {raw.get('name', raw)!r} missing fields: {missing}")
        if merged["name"] in seen:
            raise RegistryError(f"duplicate project name: {merged['name']}")
        seen.add(merged["name"])
        url = str(merged["url"]).rstrip("/")
        branch = str(merged["branch"]) if merged.get("branch") else None
        _check_clone_target(str(merged["name"]), url, branch)
        projects.append(Project(
            name=str(merged["name"]),
            repo=str(merged["repo"]),
            url=url,
            branch=branch,
            status=str(merged.get("status", "active")),
            kind=str(merged.get("kind", "project")),
            description=" ".join(str(merged.get("description", "")).split()),
            topics=[str(t) for t in (merged.get("topics") or [])],
            aggregate=bool(merged.get("aggregate", True)),
            external=bool(merged.get("external", False)),
            is_self=bool(merged.get("self", False)),
            nav=_parse_nav_spec(merged.get("nav"), f"project {merged['name']!r}"),
            collect=_parse_collect(merged.get("collect"),
                                   f"project {merged['name']!r}: `collect`"),
        ))

    own = [p.name for p in projects if p.is_self]
    if len(own) > 1:
        raise RegistryError(f"only one project can be `self: true`, not {', '.join(own)}")

    return Registry(hub=data.get("hub") or {}, projects=projects,
                    version=int(data.get("version", 1)),
                    navigation=_parse_nav_defaults(data.get("navigation")),
                    collect=_parse_collect(data.get("collect"), "`collect`"),
                    brain=_parse_brain(data.get("brain")),
                    processing=_parse_processing(data.get("processing")))


def render_repos_txt(registry: Registry) -> str:
    """Render the generated repos.txt content from the registry."""
    lines = [
        "# repos.txt - GENERATED from _data/projects.yml.",
        "# Do not hand-edit: update the registry, then run",
        "#   python3 -m scripts.context_engine sync",
        "# Format: one clone URL per line, optional #branch suffix.",
        "",
    ]
    for project in registry.active():
        if not project.aggregate:
            lines.append(f"# skipped (aggregate: false): {project.clone_spec}")
            continue
        if project.is_self:
            lines.append(f"# read from this checkout, not cloned: {project.clone_spec}")
            continue
        lines.append(project.clone_spec)
    return "\n".join(lines) + "\n"


def _write_if_changed(path: Path, content: str) -> bool:
    old = path.read_text(encoding="utf-8") if path.is_file() else None
    if old == content:
        return False
    path.write_text(content, encoding="utf-8")
    return True


def sync_repos_txt(registry: Registry, path: Path = REPOS_TXT_PATH) -> bool:
    """Regenerate repos.txt; returns True when the file changed."""
    return _write_if_changed(path, render_repos_txt(registry))


#: Machine-readable surfaces derived from the corpus: indexes, manifests,
#: navigation trees and per-repository facts. They restate the copies in
#: machine form, so a code index that skips the copies skips these too.
DERIVED_CORPUS_PATHS = (
    "context/facts/", "context/index/", "context/nav/", "context/sources/", "context/vault/",
    "docs/browse/", "docs/results/", "nav.yml",
)


def render_kilocodeignore(registry: Registry) -> str:
    """Render the generated .kilocodeignore: what a code index should skip.

    `docs/{project}/` is a verbatim copy of a fleet repository. The hub
    (bamr87/bamr87) checks every fleet repository out as a submodule and
    indexes the whole tree, so the copies doubled every hit there (93-97% of a
    copy's lines match its source; a fifth of the hub's index was copies).
    Kilo Code reads a .kilocodeignore in any directory and anchors its
    patterns to that directory, so this file works both inside the hub and in
    a standalone checkout of this repository. An external project's copy is
    the only one in the fleet and stays indexed, as does what this repository
    writes itself: the cards, the reports, the apex and docs/brain/.
    """
    lines = [
        "# .kilocodeignore - GENERATED from _data/projects.yml.",
        "# Do not hand-edit: update the registry, then run",
        "#   python3 -m scripts.context_engine sync",
        "# The code index skips the corpus copies of fleet repositories (each is indexed",
        "# from its own checkout) and the machine-readable surfaces derived from them.",
        "# External projects stay indexed: their copy is the only one in the fleet.",
        "",
        "# Corpus copies of fleet repositories",
    ]
    for project in registry.active():
        if project.aggregate and not project.external:
            lines.append(f"/docs/{project.name}/")
    lines += ["", "# Derived from the corpus"]
    lines += [f"/{path}" for path in DERIVED_CORPUS_PATHS]
    return "\n".join(lines) + "\n"


def sync_kilocodeignore(registry: Registry, path: Path = KILOCODEIGNORE_PATH) -> bool:
    """Regenerate .kilocodeignore; returns True when the file changed."""
    return _write_if_changed(path, render_kilocodeignore(registry))
