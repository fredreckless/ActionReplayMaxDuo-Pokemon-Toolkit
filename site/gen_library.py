"""Technical library: renders the repository's own notes (docs/*.md, lab/README.md and the lab session
write-ups) as wiki pages, so the site carries every finding, address and method in full.

Run before build.py. Writes content/lib-*.md and content/lab-*.md (git-ignored; regenerated each build)."""
import os, re, posixpath

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CONTENT = os.path.join(HERE, "content")
GH = "https://github.com/fredreckless/ActionReplayMaxDuo-Pokemon-Toolkit/blob/main/"
FENCE = "`" * 3
SKIP = {"HANDOVER.md", "OVERNIGHT_PLAN.md"}
# Reading order for the library; anything not listed follows alphabetically.
ORDER = ["README.md", "HOW_IT_WORKS.md", "HARDWARE.md", "REGISTERS.md", "AR_ENGINE.md", "CODES.md", "RUBY_CODES.md", "LIVE_VIEW_PLAN.md", "SIMULATOR_ACCURACY.md", "PROTOCOL.md", "FINDINGS.md", "DUO_RESOURCES.md",
         "MULTIBOOT.md", "MULTIBOOT_CATALOGUE.md", "WIRELESS.md", "WIRELESS_HOST.md", "GAMECUBE_MULTIBOOT.md",
         "CISO_MULTIBOOT_PROGRESS.md", "COLOSSEUM_BONUS_DISC.md", "TRADE.md", "BATTLE.md", "MULTI.md",
         "FOUR_PLAYERS.md", "UNION_ROOM.md", "RECORD_MIXING.md", "RECORD_FORMATS.md", "RECORD_WORKSHOP.md",
         "SB3_FORMAT.md", "PK3_EVENTS.md", "GIFTS.md", "DISTRIBUTOR.md", "EREADER.md", "BLENDER.md", "CONTEST.md",
         "DIRECT_CORNER.md", "UNLOCKING.md", "COMPATIBILITY.md", "CONNECTIVITY_SOURCES.md", "HARDWARE_QUEUE.md",
         "ROADMAP.md", "HISTORY.md"]


# Other notes worth having on the site: (repository path, slug, nav title, section, order, blurb)
EXTRA = [
    ("firmware/README.md", "lib-firmware-builds", "Firmware builds", "Library", 6,
     "How the Reckless firmware is built from Datel's update, stage by stage, and what the tests check."),
    ("tools/reverse-engineering/README.md", "lib-re-helpers", "Reverse-engineering helpers", "Library", 7,
     "The offline disassembly helpers used on Datel's firmware and PC program."),
    ("tools/probes/README.md", "lib-probes", "Probes and analysers", "Library", 5,
     "The tools for studying the DUO itself: register and firmware scanners, a USB capture decoder, and session 32's probes."),
    ("tests/README.md", "lib-tests", "Test suite", "Library", 8, "What the test suite covers and how to run it."),
    ("lab/sessions/session32/README.md", "lab-session32", "Session 32 (planned)", "Lab notebook", 42, ""),
    ("lab/RESULTS.txt", "lab-results", "v4.1 results", "Lab notebook", 2, ""),
    ("lab/lab_runner_log.txt", "lab-log", "Raw lab log", "Lab notebook", 3, ""),
    ("lab/handover_history_to_2026-11-07.md", "lab-handover", "Hand-over history", "Lab notebook", 4, ""),
]


def sanitise(text):
    text = re.sub(r"C:\\\\?Users\\\\?fredr", r"C:\\Users\\<you>", text)
    text = re.sub(r"/(?:home|Users)/fredr\b", "~", text)
    text = re.sub(r"\bMARIUS\b|\bMarius\b", "[trainer]", text)
    return text


def page_slug(rel):
    """Repository path of a note -> wiki slug, or None if it is not rendered."""
    if rel.startswith("docs/") and rel.count("/") == 1 and rel.endswith(".md"):
        name = rel[5:]
        return None if name in SKIP else "lib-" + name[:-3].lower().replace("_", "-")
    if rel == "virtual/README.md":
        return "lib-virtual-duo"
    if rel == "virtual/savegen/README.md":
        return "lib-savegen"
    for path, slug, *_ in EXTRA:
        if rel == path:
            return slug
    if rel == "lab/README.md":
        return "lab-index"
    m = re.fullmatch(r"lab/sessions/([^/]+)/README\.md", rel)
    return "lab-" + m.group(1) if m else None


def fix_links(text, src_rel):
    media = set(os.listdir(os.path.join(HERE, "media")))
    base = posixpath.dirname(src_rel)

    def repl(m):
        label, target = m.group(1), m.group(2).strip()
        if re.match(r"[a-z]+:|#|mailto:", target):
            return m.group(0)
        path, _, frag = target.partition("#")
        rel = posixpath.normpath(posixpath.join(base, path))
        if rel.startswith(".."):
            return m.group(0)
        slug = page_slug(rel)
        if slug:
            return f"]({slug}.html{'#' + frag if frag else ''})"
        if posixpath.basename(rel) in media and rel.startswith("docs/images/"):
            return f"](media/{posixpath.basename(rel)})"
        kind = "tree/main/" if os.path.isdir(os.path.join(ROOT, rel)) else "blob/main/"
        return f"]({GH.replace('blob/main/', kind)}{rel}{'#' + frag if frag else ''})"
    return re.sub(r"\]\(()([^)\s]+)\)", repl, text)


def tidy(text):
    """GitHub is relaxed about blank lines before lists and tables; python-markdown is not."""
    out, fence = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fence = not fence
        elif not fence and out and out[-1].strip() and re.match(r"\s{0,3}([-*+]|\d+\.)\s|\|", line) \
                and not re.match(r"\s{0,3}([-*+]|\d+\.)\s|\||\s{2,}\S", out[-1]):
            out.append("")
        out.append(line)
    return "\n".join(out) + "\n"


def summary(body):
    for para in re.split(r"\n\s*\n", body):
        p = para.strip()
        if p and not p.startswith(("#", "|", "```", "-", "*", ">", "<")):
            p = re.sub(r"[`*_]|\[([^\]]*)\]\([^)]*\)", lambda m: m.group(1) or "", re.sub(r"\s+", " ", p))
            return (p[:180] + "…") if len(p) > 180 else p
    return ""


def emit(src_rel, slug, section, order, fallback_title):
    raw = sanitise(open(os.path.join(ROOT, src_rel), encoding="utf-8", errors="replace").read())
    if src_rel.endswith(".txt"):
        raw = ("# " + fallback_title + "\n\nThe file exactly as the tools wrote it.\n\n" + FENCE + "text\n"
               + raw.replace(FENCE, "~~~") + "\n" + FENCE + "\n")
    m = re.match(r"\s*#\s+(.+)\n", raw)
    title = m.group(1).strip() if m else fallback_title
    body = raw[m.end():] if m else raw
    body = tidy(fix_links(body, src_rel))
    title = re.sub(r"[`*]", "", title).replace(":", " –")
    src = f'<p class="libsrc">Rendered from {{{{gh:{src_rel}|{src_rel}}}}} in the repository.</p>\n\n'
    meta = (f"---\ntitle: {title}\nsection: {section}\norder: {order}\nsummary: {summary(body).replace(':', ' –')}\n"
            f"nav: {fallback_title}\n---\n")
    open(os.path.join(CONTENT, slug + ".md"), "w", encoding="utf-8").write(meta + src + body)
    return title, summary(body)


def main():
    docs = [f for f in os.listdir(os.path.join(ROOT, "docs")) if f.endswith(".md") and f not in SKIP]
    docs.sort(key=lambda f: (ORDER.index(f) if f in ORDER else 999, f))
    rows = []
    for i, f in enumerate(docs):
        nice = "Repository README" if f == "README.md" else f[:-3].replace("_", " ").title().replace("Duo", "DUO") \
            .replace("Sb3", "SB3").replace("Pk3", "PK3").replace("Ciso", "CISO").replace("Ereader", "e-Reader")
        slug = page_slug("docs/" + f)
        title, summ = emit("docs/" + f, slug, "Library", 10 + i, nice)
        rows.append(f"| [{nice}]({slug}.html) | {summ} |")
    emit("virtual/README.md", "lib-virtual-duo", "Library", 4, "Virtual DUO (design)")
    emit("virtual/savegen/README.md", "lib-savegen", "Library", 5, "Save generator")
    rows.insert(1, "| [Virtual DUO (design)](lib-virtual-duo.html) | The emulated DUO: its C core, the mGBA hooks and the rehearsals against real games. |")
    rows.insert(2, "| [Save generator](lib-savegen.html) | Making a fresh save and test states from a ROM alone, written by the game's own code. |")
    for path, slug, nav, section, order, blurb in EXTRA:
        if os.path.exists(os.path.join(ROOT, path)):
            emit(path, slug, section, order, nav)
            if section == "Library":
                rows.insert(3, f"| [{nav}]({slug}.html) | {blurb} |")
    lib = ("---\ntitle: Technical library\nsection: Library\norder: 1\nnav: About the library\n"
           "summary: Every technical note in the repository, rendered in full – hardware, protocols, addresses, formats and methods.\n---\n"
           "The toolkit's working notes, exactly as they live in the repository's `docs/` folder, rendered here "
           "so they are searchable and linkable. They are the primary record: when a feature page and a note "
           "disagree, the note (and the lab session it cites) wins. For the short version, start with "
           "[Findings, addresses and methods](findings.html).\n\n| Note | What it covers |\n|---|---|\n" + "\n".join(rows) + "\n")
    open(os.path.join(CONTENT, "lib-index.md"), "w", encoding="utf-8").write(lib)

    emit("lab/README.md", "lab-index", "Lab notebook", 1, "About the lab")
    sess = [d for d in os.listdir(os.path.join(ROOT, "lab", "sessions"))
            if os.path.exists(os.path.join(ROOT, "lab", "sessions", d, "README.md"))]
    key = lambda d: (int(re.search(r"\d+", d).group()), d)
    for d in sorted(sess, key=key):
        n = re.search(r"\d+\w*", d).group()
        emit(f"lab/sessions/{d}/README.md", "lab-" + d, "Lab notebook", 10 + key(d)[0], f"Session {n}")
    print(f"library: {len(docs)} notes, {len(sess)} lab sessions")


if __name__ == "__main__":
    main()
