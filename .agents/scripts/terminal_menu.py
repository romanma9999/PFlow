"""Keyboard frontend. Dialogs yield one screen at a time and never read raw terminal bytes."""
from dataclasses import dataclass
import unicodedata

from prompt_toolkit.application import Application
from prompt_toolkit.filters import Condition
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import ConditionalContainer, HSplit, Layout, Window
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.styles import Style
from prompt_toolkit.widgets import TextArea

from settings_menu import Field, Preferences, Project, Setup, active, display, prefs


@dataclass
class Page:
    title: str
    rows: list
    index: int = 0
    text: str | None = None
    review: bool = False


def clean(text):
    # Repository strings are data, including when rendered in the terminal.
    return "".join(c if c.isprintable() else " " for c in str(text))


def short(text, width):
    result = ""
    for char in clean(text):
        width -= 2 if unicodedata.east_asian_width(char) in "WF" else 1
        if width < 0:
            return result + "…"
        result += char
    return result


def edit(menu, field):
    if field.kind == "readonly":
        yield Page(field.title, [(display(field.value), "", field.detail)])
        return
    value = menu.pending.get(field.key, field.value)
    options = list(field.choices)
    if field.kind == "multi":
        options.extend(x for x in value if x not in options)
    index = options.index(value) if value in options else 0
    while True:
        rows = []
        for choice in options:
            selected = choice in value if field.kind == "multi" else choice == value
            label = display(choice)
            if field.key == "host" and choice:
                label = menu.catalog[choice]["name"]
            if field.key.endswith("_trl"):
                label = f"TRL {choice}   {Project.trls[choice - 1]}"
            rows.append((label, "✓" if selected else "", field.detail))
        if field.kind == "multi":
            rows.extend([("Add discipline", "", ""), ("Done", display(value), "")])
        elif not options or field.kind == "integer" and "auto" in options:
            rows.append(("Enter value", display(value), field.detail))
        if field.reset:
            label = "Remove from proposal" if isinstance(menu, Project) else "Reset to inherited value"
            rows.append((label, "", field.detail))
        if field.key in menu.pending:
            rows.append(("Undo change", display(field.value), "Restore the original value."))
        selected = (yield Page(field.title, rows, index)) if options or len(rows) > 1 else 0
        if selected is None:
            return
        if selected < len(options):
            choice = options[selected]
            if field.kind != "multi":
                menu.change(field, choice)
                return
            index = selected
            value = [v for v in value if v != choice] if choice in value else [*value, choice]
            continue
        action = rows[selected][0]
        if action == "Undo change":
            menu.change(field, field.value)
        elif action.startswith(("Remove", "Reset")):
            menu.change(field, None)
        elif action == "Done":
            menu.change(field, value)
        else:
            initial = "" if value is None or field.kind == "multi" else display(value)
            raw = yield Page(field.title, [(field.title, "", field.detail)], text=initial)
            if raw is None:
                return
            raw = raw.strip()
            if not raw or not raw.isprintable():
                raise ValueError("Enter a nonempty printable value.")
            if field.kind == "multi":
                if raw.casefold() in {x.casefold() for x in options}:
                    raise ValueError("This discipline is already listed.")
                index = len(options)
                options.append(raw)
                value = [*value, raw]
                continue
            if field.kind == "integer":
                if not raw.isdecimal():
                    raise ValueError("Enter a whole number.")
                raw = int(raw)
            elif field.kind == "list":
                raw = [part.strip() for part in raw.split(",")]
            elif field.kind == "add":
                if any(f.key == "deliverables." + raw for f in menu.fields()["Deliverables"]):
                    raise ValueError("That deliverable is already listed.")
                yield from edit(menu, Field("deliverables." + raw, raw, None, detail="Enter obligations."))
                return
            menu.change(field, raw)
        return


def review(menu):
    report = menu.review()
    draft = isinstance(menu, Project)
    rows = [("Back to settings", "", "Nothing is applied until you confirm.")]
    if isinstance(menu, Setup):
        rows.append(("Environment", report.get("configuration") or report["environment"], ""))
        rows.append(("Profile", report.get("model_profile") or "Shared setup", ""))
        for name, role in report.get("roles", {}).items():
            rows.append((name, role["requested"]["model"], "Confirm model availability in your client."))
    for title, fields in menu.fields().items():
        for field in fields:
            if field.key in menu.pending:
                new = menu.pending[field.key]
                result = display(new) if new is not None else ("Remove" if draft else "Reset")
                if field.key == "host" and new is None:
                    result = "Deselect"
                label = f"{title} {field.title}" if field.title.startswith("--") else field.title
                rows.append((label, f"{display(field.value)} → {result}", field.detail))
    for path in report["changes"]:
        rows.append(("File", path, ""))
    if draft:
        rows.append(("Open decisions", display(report["open_decisions"]) or "None", report["path"]))
        rows.append(("Print draft answers", "", "Return to rinitproject for review. No files will be written."))
    elif report["changes"]:
        rows.append(("Apply changes", "", "Write these files. Existing artifacts stay in place."))
    else:
        rows.append(("Continue" if isinstance(menu, Setup) else "Close", "", "No changes to write."))
    while True:
        selected = yield Page("Review / " + menu.title, rows)
        if not selected:
            return
        if selected == len(rows) - 1:
            return menu.save()


def dialog(menu):
    completed = []
    group, index, home = None, 0, 0
    message = ""
    return_scope = None
    while True:
        groups = menu.fields()
        setup = isinstance(menu, Setup)
        project = isinstance(menu, Project)
        readonly = project and menu.intent == "review"
        if setup:
            group = next(iter(groups))
        banner = menu.title
        if project:
            banner += " / " + menu.intent
            if not group:
                banner += " / " + menu.source["path"]
        if isinstance(menu, Preferences):
            banner += " / " + ("Personal" if menu.scope == active.LOCAL else "Project")
        if menu.pending:
            banner += f"   •   {len(menu.pending)} edited"
        if group:
            if not setup:
                banner += " / " + group
            rows = []
            for field in groups[group]:
                dirty = field.key in menu.pending
                value = menu.pending.get(field.key, field.value)
                text = display(value)
                if dirty and value is None:
                    text = "Remove" if project else "Unset" if setup else "Reset"
                rows.append((("* " if dirty else "") + field.title, text, field.detail))
        else:
            rows = []
            for title, fields in groups.items():
                count = sum(f.key in menu.pending for f in fields)
                summary = f"{count} edited" if count else f"{len(fields)} settings"
                values = ", ".join(f.title + " " + display(menu.pending.get(f.key, f.value)) for f in fields[:3])
                if title == "Deliverables":
                    summary = f"{len(fields) - 1} items" if not count else summary
                rows.append((title, summary + "  ›", values))
        count = len(rows)
        if not group and isinstance(menu, Preferences):
            rows.extend([("Preference scope", menu.scope, "Paths, policies and limits always use rflow.yml."),
                         ("Environment and models", menu.config.get("configuration") or menu.config["environment"]["platform"],
                          "Open setup. Save or discard preference edits first.")])
        if readonly:
            rows.append(("Propose amendment", "", "Unlock draft answers. Existing policy remains unchanged."))
        else:
            rows.append(("Review draft" if project else "Review and continue" if setup else "Review changes",
                         "S", "Review before confirming. Esc goes back."))
        review_row = len(rows) - 1
        if not group or setup:
            rows.append(("Close", "", ""))
        index = min(index, len(rows) - 1)
        choice = yield Page(banner, rows, index, review=not readonly)
        if choice == "review":
            choice = review_row
        if choice is None or choice >= count and rows[choice][0] == "Close":
            if group and not setup:
                group, index = None, home
                continue
            if menu.pending and (yield Page("Unsaved edits", [("Keep editing", "", ""), ("Discard edits", "", "")])) != 1:
                continue
            if setup and return_scope:
                menu, group, index = Preferences(menu.root), None, 0
                menu.scope, return_scope = return_scope, None
                continue
            return message or None
        index = choice
        try:
            if choice < count:
                if not group:
                    group, home, index = list(groups)[choice], choice, 0
                elif readonly:
                    field = groups[group][choice]
                    yield Page(field.title, [(display(field.value), "", "Choose Propose amendment to edit.")])
                else:
                    yield from edit(menu, groups[group][choice])
                continue
            action = rows[choice][0]
            if action == "Propose amendment":
                menu.intent = "amend"
            elif action in ("Preference scope", "Environment and models"):
                if menu.pending:
                    raise ValueError("Review and save or undo edits before switching.")
                if action == "Preference scope":
                    scope = yield Page("Preference scope", [("Personal", active.LOCAL, "Ignored checkout preferences."),
                                                             ("Project", prefs.PROJECT, "Shared project defaults.")],
                                       int(menu.scope == prefs.PROJECT))
                    if scope is not None:
                        menu.scope = (active.LOCAL, prefs.PROJECT)[scope]
                else:
                    return_scope = menu.scope
                    menu, index = Setup(menu.root), 0
            else:
                result = yield from review(menu)
                if result is None:
                    continue
                if project:
                    return result
                completed.extend(result["changes"])
                message = "Saved " + ", ".join(dict.fromkeys(completed)) if completed else "No changes applied."
                if not setup:
                    return message
                menu, group, index = Preferences(menu.root), None, 0
                menu.scope, return_scope = return_scope or active.LOCAL, None
        except (ValueError, OSError) as exc:
            yield Page("Cannot apply", [("Back to settings", "", str(exc))])


def application(menu, **io):
    flow = dialog(menu)
    page = next(flow)
    keys = KeyBindings()
    editing = Condition(lambda: page.text is not None)
    editor = TextArea(height=1, multiline=False, prompt="  › ", style="class:input")

    def lines():
        width = max(12, app.output.get_size().columns - 8)
        left = min(36, width // 2)
        parts = []
        for i, (label, value, _) in enumerate(page.rows):
            selected = i == page.index
            if selected:
                parts.append(("[SetCursorPosition]", ""))
            name = short(label, left - 1 if value else width - 1)
            text = ("  › " if selected else "    ") + name
            if value:
                text += " " * (left - len(name) + 1) + short(value, width - left - 2)
            parts.append(("class:selected" if selected else "", text.ljust(width + 5)))
            if i < len(page.rows) - 1:
                parts.append(("", "\n"))
        return parts

    def detail():
        label, value, hint = page.rows[page.index]
        body = "   ".join(str(s) for s in (label, value, hint) if s)
        return "  " + clean(body)

    def controls():
        if editing():
            return "  Enter  accept    Esc  cancel    Ctrl-U  clear"
        return "  ↑ ↓  move    Enter  select    Esc  back" + ("    S  review" if page.review else "")

    def bar(content, style, height=1):
        return Window(FormattedTextControl(content), height=height, style="class:" + style, wrap_lines=True)

    body = Window(FormattedTextControl(lines, focusable=True, show_cursor=False))
    layout = Layout(HSplit([bar(lambda: "  RFLOW   /   " + clean(page.title), "header"),
                            body, ConditionalContainer(editor, filter=editing),
                            bar(detail, "detail", 3), bar(controls, "controls")]), focused_element=body)

    def advance(answer):
        nonlocal page
        try:
            page = flow.send(answer)
        except StopIteration as done:
            app.exit(result=done.value)
            return
        if editing():
            editor.text = page.text
            editor.buffer.cursor_position = len(editor.text)
            layout.focus(editor)
        else:
            layout.focus(body)

    @keys.add("enter", eager=True)
    def enter(event):
        advance(editor.text if editing() else page.index)

    @keys.add("escape")
    def back(event):
        advance(None)

    @keys.add("c-c")
    @keys.add("c-d")
    def quit_menu(event):
        event.app.exit(result="Closed. Discarded pending edits. Previously confirmed changes are retained.")

    @keys.add("s", filter=~editing)
    @keys.add("S", filter=~editing)
    def preview(event):
        if page.review:
            advance("review")

    @keys.add("c-u", filter=editing)
    def clear(event):
        editor.text = ""

    @keys.add("up", filter=~editing)
    @keys.add("down", filter=~editing)
    @keys.add("home", filter=~editing)
    @keys.add("end", filter=~editing)
    @keys.add("pageup", filter=~editing)
    @keys.add("pagedown", filter=~editing)
    def move(event):
        last = len(page.rows) - 1
        key = event.key_sequence[-1].key.value
        step = {"up": -1, "down": 1, "pageup": -8, "pagedown": 8}.get(key, 0)
        page.index = {"home": 0, "end": last}.get(key, min(last, max(0, page.index + step)))

    style = Style.from_dict({"header": "bg:#184456 #ffffff bold", "selected": "bg:#88dfcf #082b38 bold",
                             "detail": "bg:#20303e #dae7ea", "controls": "bg:#184456 #ffffff",
                             "input": "bg:#153f49 #ffffff"})
    app = Application(layout=layout, key_bindings=keys, style=style, full_screen=True, **io)
    app.ttimeoutlen = 0.1
    return app


def run(menu):
    return application(menu).run()
