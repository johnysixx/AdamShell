"""Read-only graphical monitor for the shared Day0 scene."""

from dataclasses import dataclass

from genesis.day0_bar_view import (
    BarView,
    capture_bar,
)

from genesis.day0_cat_mind_view import (
    CatMindView,
    capture_cat_minds,
)

from genesis.day0_spatial_view import (
    SpatialView,
    capture_space,
)

from genesis.day0_gui_clock_control import (
    GuiClockControl,
)

from genesis.day0_dashboard_details import (
    DetailNavigator,
    capture_details,
)


@dataclass(frozen=True, slots=True)
class DashboardSnapshot:

    worlds: tuple[tuple[str, str], ...]
    entities: tuple[tuple[str, str], ...]
    fire: tuple[tuple[str, str], ...]
    bar: tuple[tuple[str, str], ...]
    eden: tuple[tuple[str, str], ...]
    history: tuple[tuple[str, str], ...]


def yes_no(value):
    return "Ano" if value else "Ne"


def capture_dashboard(scene):

    universe = scene.universe
    idea = universe.idea_universe
    bar = scene.meeting_place

    fire = scene.fire_story.fire_origin.eternal_fire

    wager = getattr(
        scene,
        "serpent_lilith_drink_wager",
        None,
    )

    conversation = scene.eden_garden_conversation

    worlds = (
        ("Genesis", "Den 0"),
        (
            "Root publication tick",
            str(universe.universe_tick),
        ),
        (
            "Referencni tick",
            str(universe.local_time_schedule.reference_tick)
            if universe.local_time_schedule is not None
            else "Neaktivni",
        ),
        ("Idea tick", str(idea.tick_count)),
        ("Bar tick", str(bar.bar_clock.tick_count)),
        ("Cas v baru", bar.bar_clock.time_text),
        (
            "Fyzikalni vesmir vytvoren",
            yes_no(universe.physical_universe_started),
        ),
        (
            "Knihy v knihovne",
            str(len(scene.library.books)),
        ),
        (
            "Buh v knihovne",
            yes_no(scene.library.god_present),
        ),
    )

    actors = []

    for actor in (
        scene.god,
        scene.lilith,
        scene.serpent,
        scene.fire_guardian,
        scene.garfield,
        scene.cat_d20,
        *idea.entities,
        *bar.entities,
    ):

        if actor is None:
            continue

        if any(previous is actor for previous in actors):
            continue

        actors.append(actor)

    entities = tuple(
        (
            str(actor.name),
            str(getattr(actor, "current_layer", "unknown")),
        )
        for actor in actors
    )

    fire_rows = (
        (
            "Strazce ohne",
            str(scene.fire_guardian.name),
        ),
        ("Stav plamene", str(fire.flame_state)),
        ("Zasoba dreva", str(fire.fuel.wood_sticks)),
        (
            "Hody Serpentovy D20",
            str(scene.serpent_d20.roll_count),
        ),
    )

    bar_rows = [
        (
            "Aktivni smena",
            yes_no(bar.bartender.shift_active),
        ),
        (
            "Hoste",
            str(len(bar.entities)),
        ),
        (
            "Limonada v zasobniku",
            f"{bar.lemonade_reservoir.amount_litres:.2f} l",
        ),
    ]

    if wager is not None:

        bar_rows.extend((
            ("Sazka prijata", yes_no(wager.accepted)),
            ("Sazka rozhodnuta", yes_no(wager.resolved)),
            (
                "Soutezici",
                ", ".join(wager.participants),
            ),
            (
                "Vitez",
                str(wager.winner or "Neurcen"),
            ),
        ))

        if wager.decision_method is not None:

            bar_rows.append((
                "Rozhodci",
                ", ".join(wager.decision_method.judges),
            ))

    if conversation is not None:

        bar_rows.append((
            "Lilith",
            "Objednala cronenbergovou limonadu",
        ))

        eden_rows = (
            ("Nazev", conversation.idea.name),
            ("Podoba", conversation.idea.form),
            ("Autor", conversation.idea.proposed_by),
            ("Stav", conversation.idea.status),
            ("Rozhovor", "Buh, Lilith, Serpent"),
        )

    else:

        eden_rows = (
            ("Idea Edenu", "Dosud nezaznamenana"),
        )

    history = tuple(
        (
            str(index),
            str(getattr(event, "name", event)),
        )
        for index, event in enumerate(
            scene.history,
            start=1,
        )
    )

    return DashboardSnapshot(
        worlds=worlds,
        entities=entities,
        fire=fire_rows,
        bar=tuple(bar_rows),
        eden=eden_rows,
        history=history,
    )


def open_dashboard(
    scene,
    *,
    preview=False,
    session=None,
):

    if session is not None:

        if preview or session.scene is not scene:

            raise RuntimeError(
                "Invalid live dashboard binding."
            )

    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()

    root.title("AdamShell - Universe Monitor")
    root.geometry("1440x900")
    root.minsize(1000, 700)

    background = "#10121c"
    panel = "#191d2b"
    foreground = "#e7eaf5"
    accent = "#ad91ff"
    muted = "#929bb5"

    root.configure(background=background)

    try:
        root.state("zoomed")
    except tk.TclError:
        pass

    style = ttk.Style(root)
    style.theme_use("clam")

    style.configure(
        "TFrame",
        background=background,
    )

    style.configure(
        "TLabel",
        background=background,
        foreground=foreground,
        font=("Segoe UI", 10),
    )

    style.configure(
        "Title.TLabel",
        foreground=accent,
        font=("Segoe UI", 23, "bold"),
    )

    style.configure(
        "Muted.TLabel",
        foreground=muted,
        font=("Segoe UI", 10),
    )

    style.configure(
        "TLabelframe",
        background=background,
        bordercolor="#393e55",
        relief="solid",
    )

    style.configure(
        "TLabelframe.Label",
        background=background,
        foreground=accent,
        font=("Segoe UI", 12, "bold"),
    )

    style.configure(
        "Treeview",
        background=panel,
        fieldbackground=panel,
        foreground=foreground,
        rowheight=27,
        borderwidth=0,
        font=("Segoe UI", 10),
    )

    style.configure(
        "Treeview.Heading",
        background="#272c40",
        foreground=foreground,
        font=("Segoe UI", 10, "bold"),
    )

    style.map(
        "Treeview",
        background=[("selected", "#4b3b76")],
        foreground=[("selected", "#ffffff")],
    )

    style.configure(
        "TButton",
        background="#30294a",
        foreground=foreground,
        font=("Segoe UI", 10),
        padding=8,
    )

    style.map(
        "TButton",
        background=[("active", "#514177")],
    )

    body = ttk.Frame(root, padding=16)
    body.pack(fill="both", expand=True)

    body.columnconfigure(0, weight=1)
    body.rowconfigure(2, weight=1)

    header = ttk.Frame(body)
    header.grid(row=0, column=0, sticky="ew")

    ttk.Label(
        header,
        text="ADAMSHELL  /  UNIVERSE MONITOR",
        style="Title.TLabel",
    ).pack(side="left")

    ttk.Button(
        header,
        text="Obnovit stav",
        command=lambda: refresh_requested(),
    ).pack(side="right")

    controller = None

    buttons = {}

    speed = None
    speed_box = None

    toolbar = ttk.Frame(body)

    toolbar.grid(
        row=1,
        column=0,
        sticky="ew",
        pady=(4, 12),
    )

    if preview:

        subtitle = (
            "GUI.07 | DEN 0 | "
            "TESTOVACI NAHLED | READ ONLY"
        )

    elif session is not None:

        subtitle = (
            "GUI.07 | DEN 0 | "
            "ZIVY BEH | RIZENI CASU"
        )

    else:

        subtitle = (
            "GUI.07 | DEN 0 | READ ONLY"
        )

    ttk.Label(
        toolbar,
        text=subtitle,
        style="Muted.TLabel",
    ).pack(anchor="w")

    if session is not None:

        controls = ttk.Frame(toolbar)

        controls.pack(
            fill="x",
            pady=(8, 0),
        )

        commands = (
            (
                "Start",
                lambda: controller.start(),
            ),
            (
                "Pauza",
                lambda: controller.pause(),
            ),
            (
                "Krok +1",
                lambda: controller.batch(1),
            ),
            (
                "Krok +100",
                lambda: controller.batch(100),
            ),
            (
                "Krok +1000",
                lambda: controller.batch(1000),
            ),
        )

        for name, command in commands:

            button = ttk.Button(
                controls,
                text=name,
                command=command,
            )

            button.pack(
                side="left",
                padx=(0, 6),
            )

            buttons[name] = button

        ttk.Label(
            controls,
            text="Cilova rychlost:",
        ).pack(
            side="left",
            padx=(12, 4),
        )

        speed = tk.StringVar(
            value="100",
        )

        speed_box = ttk.Combobox(
            controls,
            textvariable=speed,
            values=("1", "10", "100", "1000"),
            width=7,
            state="readonly",
        )

        speed_box.pack(
            side="left",
        )

        speed_box.bind(
            "<<ComboboxSelected>>",
            lambda event: controller.set_rate(
                int(speed.get())
            ),
        )

        ttk.Label(
            controls,
            text="referencnich ticku/s",
        ).pack(
            side="left",
            padx=6,
        )

    style.configure(
        "TNotebook",
        background=background,
        borderwidth=0,
    )

    style.configure(
        "TNotebook.Tab",
        background=panel,
        foreground=muted,
        font=("Segoe UI", 10, "bold"),
        padding=(9, 8),
    )

    style.map(
        "TNotebook.Tab",
        background=[
            ("selected", "#4b3b76"),
            ("active", "#30294a"),
        ],
        foreground=[
            ("selected", "#ffffff"),
        ],
    )

    notebook = ttk.Notebook(body)

    notebook.grid(
        row=2,
        column=0,
        sticky="nsew",
    )

    dashboard = ttk.Frame(notebook)

    notebook.add(
        dashboard,
        text="Prehled",
    )

    for column in range(3):
        dashboard.columnconfigure(
            column,
            weight=1,
            uniform="dashboard",
        )

    dashboard.rowconfigure(0, weight=1)
    dashboard.rowconfigure(1, weight=1)

    tables = {}

    def create_panel(
        key,
        title,
        row,
        column,
        headings=("Vlastnost", "Hodnota"),
    ):

        frame = ttk.LabelFrame(
            dashboard,
            text=title,
            padding=8,
        )

        frame.grid(
            row=row,
            column=column,
            sticky="nsew",
            padx=5,
            pady=6,
        )

        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        tree = ttk.Treeview(
            frame,
            columns=("key", "value"),
            show="headings",
            selectmode="browse",
        )

        tree.heading("key", text=headings[0])
        tree.heading("value", text=headings[1])

        tree.column("key", width=145, minwidth=60)
        tree.column("value", width=200, minwidth=100)

        tree.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        scroll = ttk.Scrollbar(
            frame,
            orient="vertical",
            command=tree.yview,
        )

        scroll.grid(
            row=0,
            column=1,
            sticky="ns",
        )

        tree.configure(
            yscrollcommand=scroll.set,
        )

        horizontal = ttk.Scrollbar(
            frame,
            orient="horizontal",
            command=tree.xview,
        )

        horizontal.grid(
            row=1,
            column=0,
            sticky="ew",
        )

        tree.configure(
            xscrollcommand=horizontal.set,
        )

        tables[key] = tree

    create_panel(
        "worlds",
        "VESMIRY A CAS",
        0,
        0,
    )

    create_panel(
        "entities",
        "ENTITY A POLOHA",
        0,
        1,
        ("Entita", "Aktualni svet"),
    )

    create_panel(
        "fire",
        "VECNY OHEN A D20",
        0,
        2,
    )

    create_panel(
        "bar",
        "BAR A SAZKA",
        1,
        0,
    )

    create_panel(
        "eden",
        "EDEN",
        1,
        1,
    )

    create_panel(
        "history",
        "HISTORIE UDALOSTI",
        1,
        2,
        ("Poradi", "Udalost"),
    )

    initial_overview = capture_dashboard(scene)

    navigator = DetailNavigator(
        notebook,
        capture_details(
            scene,
            initial_overview,
        ),
    )

    spatial_view = SpatialView(notebook)

    mind_view = CatMindView(notebook)

    bar_view = BarView(notebook)

    law = ttk.LabelFrame(
        body,
        text="KANONICKY ZAKON STVORENI - NAVRH IMPLEMENTACE",
        padding=12,
    )

    law.grid(
        row=3,
        column=0,
        sticky="ew",
        pady=(10, 4),
    )

    ttk.Label(
        law,
        text=(
            "IDEA   >   VEDOMY ZAMER   >   "
            "AKT STVORENI   >   NOVA IDEOVA SKUTECNOST"
        ),
        font=("Segoe UI", 15, "bold"),
        foreground=accent,
    ).pack(anchor="center")

    ttk.Label(
        law,
        text=(
            "Samotna myslenka svet nemeni. "
            "Zmena nastava az vedomym uskutecnenim."
        ),
    ).pack(pady=5)

    status = tk.StringVar(
        value="Monitor pripraven.",
    )

    ttk.Label(
        body,
        textvariable=status,
        style="Muted.TLabel",
    ).grid(
        row=4,
        column=0,
        sticky="w",
        pady=(4, 0),
    )

    def refresh():

        snapshot = capture_dashboard(scene)

        details = capture_details(
            scene,
            snapshot,
        )

        for key, tree in tables.items():

            for item in tree.get_children():
                tree.delete(item)

            for row in getattr(snapshot, key):
                tree.insert("", "end", values=row)

        navigator.refresh(details)

        spatial_view.refresh(
            capture_space(scene)
        )

        mind_view.refresh(
            capture_cat_minds(scene)
        )

        bar_view.refresh(
            capture_bar(scene)
        )

        history = tables["history"].get_children()

        if history:
            tables["history"].see(history[-1])

        render_status()

    def render_status():

        if controller is None:

            status.set(
                "Stav nacten z objektu simulace. "
                "Zadne casove ani stavove zmeny."
            )

            return

        mode = controller.mode

        paused = mode == "paused"

        for name in (
            "Start",
            "Krok +1",
            "Krok +100",
            "Krok +1000",
        ):

            buttons[name].state(
                ["!disabled"]
                if paused
                else ["disabled"]
            )

        buttons["Pauza"].state(
            ["!disabled"]
            if controller.active
            else ["disabled"]
        )

        speed_box.configure(
            state=(
                "readonly"
                if paused
                else "disabled"
            ),
        )

        if controller.failure is not None:

            status.set(
                "SIMULACE ZASTAVENA: "
                + controller.failure
                + " | Posledni vykresleny stav "
                  "nemusi byt aktualni."
            )

            return

        state_text = {
            "paused": "Pozastaveno",
            "running": "Bezi",
            "batch": (
                "Davka / zbyva "
                + str(controller.remaining)
            ),
            "closed": "Ukonceno",
        }[mode]

        status.set(
            "Zivy Day0 | Referencni tick: "
            + str(session.reference_tick)
            + " | "
            + state_text
            + " | Cil: "
            + str(controller.rate)
            + " ticku/s"
        )

    def refresh_requested():

        if controller is None:

            refresh()

        else:

            controller.refresh_now()

    if session is not None:

        controller = GuiClockControl(
            session=session,
            scheduler=root,
            on_update=refresh,
            on_state=render_status,
        )

        def close_window():

            controller.close()

            root.destroy()

        def destroyed(event):

            if event.widget is root:

                controller.close()

        root.protocol(
            "WM_DELETE_WINDOW",
            close_window,
        )

        root.bind(
            "<Destroy>",
            destroyed,
            add="+",
        )

    refresh_requested()

    root.mainloop()


def main():

    import argparse
    import sys
    from pathlib import Path

    parser = argparse.ArgumentParser(
        description="AdamShell Day0 Universe Monitor",
    )

    mode = parser.add_mutually_exclusive_group(
        required=True,
    )

    mode.add_argument(
        "--preview",
        action="store_true",
    )

    mode.add_argument(
        "--live",
        action="store_true",
    )

    args = parser.parse_args()

    if args.live:

        from genesis.day0_live_session import (
            create_day0_live_session,
        )

        import tempfile

        from contextlib import (
            redirect_stdout,
            redirect_stderr,
        )

        log_directory = Path(
            tempfile.mkdtemp(
                prefix="AdamShell_Live_"
            )
        )

        log_path = (
            log_directory / "runtime.txt"
        )

        print(
            "ADAMSHELL LIVE LOG:",
            log_path,
            flush=True,
        )

        with log_path.open(
            "w",
            encoding="utf-8",
            buffering=1,
        ) as stream:

            with (
                redirect_stdout(stream),
                redirect_stderr(stream),
            ):

                session = (
                    create_day0_live_session()
                )

                open_dashboard(
                    session.scene,
                    session=session,
                )

        print(
            "ADAMSHELL LIVE CLOSED."
        )

        return

    tests_path = (
        Path(__file__).resolve().parents[1]
        / "tests"
    )

    sys.path.insert(
        0,
        str(tests_path),
    )

    try:

        from test_g00_eden_garden_idea import scene

        story = scene.__wrapped__()

        story.continue_to_eden_garden_idea()

    finally:

        sys.path.remove(str(tests_path))

    open_dashboard(
        story,
        preview=True,
    )


if __name__ == "__main__":
    main()
