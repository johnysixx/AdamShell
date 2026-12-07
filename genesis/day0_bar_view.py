"""Read-only graphical projection of canonical bar geometry."""

from dataclasses import dataclass
from math import cos, sin, pi, sqrt, isfinite


@dataclass(frozen=True, slots=True)
class BarCellSnapshot:

    name: str
    x: float
    y: float
    kind: str

    walkable: bool
    standing: bool
    seating: bool
    door: bool

    connects_to: str | None
    occupied_by: str | None

    immutable: bool
    furniture_allowed: bool
    ring: int | None


@dataclass(frozen=True, slots=True)
class BarViewSnapshot:

    clock: str
    local_tick: int
    pitch: float

    cells: tuple[BarCellSnapshot, ...]

    rows: tuple[tuple[str, str, str], ...]


def display(value):

    if value is None:
        return "Nedefinovano"

    if isinstance(value, bool):
        return "Ano" if value else "Ne"

    if isinstance(value, float):
        return f"{value:.6g}"

    return str(value)


def capture_bar(scene):

    bar = scene.meeting_place

    geometry = bar.bar_geometry

    pitch = float(geometry.hex_width)

    if not isfinite(pitch) or pitch <= 0:
        raise ValueError("Invalid bar geometry pitch.")

    cells = tuple(
        BarCellSnapshot(
            name=str(cell.name),
            x=float(cell.x),
            y=float(cell.y),
            kind=str(cell.kind),
            walkable=cell.walkable,
            standing=cell.standing,
            seating=cell.seating,
            door=cell.door,
            connects_to=(
                None
                if cell.connects_to is None
                else str(cell.connects_to)
            ),
            occupied_by=(
                None
                if cell.occupied_by is None
                else str(cell.occupied_by)
            ),
            immutable=cell.immutable,
            furniture_allowed=cell.furniture_allowed,
            ring=cell.ring,
        )
        for cell in geometry.cells
    )

    if any(
        not isfinite(cell.x)
        or not isfinite(cell.y)
        for cell in cells
    ):
        raise ValueError("Invalid bar cell coordinates.")

    rows = []

    def add(section, label, value):

        rows.append((
            str(section),
            str(label),
            display(value),
        ))

    add("Bar", "Cas", bar.bar_clock.time_text)
    add("Bar", "Lokalni tick", bar.bar_clock.tick_count)
    add("Bar", "Pocet bunek", len(cells))
    add("Bar", "Registrovani hoste", len(bar.entities))

    occupied = tuple(
        cell for cell in cells
        if cell.occupied_by is not None
    )

    add("Bar", "Obsazene bunky", len(occupied))

    bartender = bar.bartender

    add("Obsluha", "Barman", bartender.name)
    add("Obsluha", "Stav barmana", bartender.state)
    add("Obsluha", "Poloha barmana", bartender.current_location)
    add("Obsluha", "Cinnost barmana", bartender.current_task)

    add(
        "Obsluha",
        "Aktivni smena",
        getattr(bartender, "shift_active", None),
    )

    bouncer = bar.bouncer

    add("Obsluha", "Vyhazovac", bouncer.name)
    add("Obsluha", "Stav vyhazovace", bouncer.state)
    add("Obsluha", "Poloha vyhazovace", bouncer.position)

    add(
        "Obsluha",
        "Rozhodci",
        getattr(bouncer, "wager_judge", None),
    )

    # Do not place actors into arbitrary hex cells.
    # Preserve the actual registration and logical location.

    seen = set()

    def add_guest(guest, registered):

        if id(guest) in seen:
            return

        seen.add(id(guest))

        name = str(guest.name)

        section = f"Host: {name}"

        add(section, "Registrace v baru", registered)
        add(section, "Typ", getattr(guest, "type", None))
        add(section, "Vrstva", getattr(guest, "current_layer", None))
        add(section, "Poloha", getattr(guest, "location", None))

        add(
            section,
            "Stav",
            getattr(guest, "state", None),
        )

        state = getattr(
            guest, "bar_state", None
        )

        if state is not None:

            for field in (
                "location",
                "seat",
                "activity",
                "table_with",
                "order",
                "drinks",
                "tab",
                "paid",
            ):

                add(
                    section,
                    "Bar state / " + field,
                    getattr(state, field, None),
                )

        # Matching registry labels are displayed as such.
        # This is not a new identity or occupancy rule.

        matches = tuple(
            cell.name
            for cell in occupied
            if cell.occupied_by == name
        )

        add(
            section,
            "Bunky s odpovidajicim jmenem",
            ", ".join(matches) or None,
        )

    for guest in bar.entities:

        add_guest(guest, True)

    cats_layer = getattr(
        scene.universe,
        "cats_layer",
        None,
    )

    if cats_layer is not None:

        for cat in cats_layer.cats:

            if cat.current_layer == "meeting_place":

                add_guest(
                    cat,
                    any(
                        guest is cat
                        for guest in bar.entities
                    ),
                )

    counter = bar.bar_counter

    add("Vybaveni", "Pult", counter.name)
    add("Vybaveni", "Stav pultu", counter.state)

    for item in (
        counter.bar_cloth,
        counter.milk_bowl,
        bar.bar_menu_sign,
    ):

        add(
            "Vybaveni",
            item.name,
            item.location,
        )

    add(
        "Vybaveni",
        "Miska obsah",
        counter.milk_bowl.contains,
    )

    # No secret dice roll or hidden book contents are exposed.

    vial = bar.dice_vial

    add(
        "Vybaveni",
        "Lahvicka instalovana",
        vial is not None,
    )

    if vial is not None:

        add("Vybaveni", vial.name, vial.location)

    cat_box = getattr(bar, "cat_d20_box", None)

    if cat_box is not None:

        add(
            "Vybaveni",
            cat_box.name,
            cat_box.location,
        )

        add(
            "Vybaveni",
            "Cat D20 box / obsazeni",
            cat_box.occupied_by,
        )

    add("Zazemi", "Nazev", bar.back_room.name)

    add(
        "Zazemi",
        "Svetove dvere zamceny",
        bar.back_room.world_door.locked,
    )

    add(
        "Dv ur".replace(" ", ""),
        "Poloha",
        bar.cronenberg_area.location,
    )

    add(
        "Dvur",
        "Citronovnik",
        bar.cronenberg_area.tree,
    )

    add(
        "Dvur",
        "Viditelne citrony",
        bar.cronenberg_area.lemons_visible,
    )

    add(
        "Dvur",
        "Lavicka",
        bar.cronenberg_area.bench,
    )

    reservoir = bar.lemonade_reservoir

    add("Limonada", "Aktualni litry", reservoir.amount_litres)
    add("Limonada", "Celkova vyroba", reservoir.total_added_litres)
    add("Limonada", "Celkove vydano", reservoir.total_served_litres)

    # Read registries directly, not the interactive menu screen.

    add("Menu", "Pocet polozek", len(bar.drink_menu))

    for name in sorted(bar.drink_menu):

        item = bar.drink_menu[name]

        add(
            "Menu",
            name,
            getattr(item, "category", None),
        )

    add("Nove napoje", "Pocet", len(bar.new_drinks))

    for name in sorted(bar.new_drinks):

        add(
            "Nove napoje",
            name,
            getattr(
                bar.new_drinks[name],
                "category",
                None,
            ),
        )

    wager = getattr(
        scene,
        "serpent_lilith_drink_wager",
        None,
    )

    if wager is None:

        add("Sazka", "Stav", "Dosud nezaznamenana")

    else:

        add("Sazka", "Prijata", wager.accepted)
        add("Sazka", "Rozhodnuta", wager.resolved)

        add(
            "Sazka",
            "Ucastnici",
            ", ".join(wager.participants),
        )

        add("Sazka", "Vitez", wager.winner)

        if wager.decision_method is not None:

            add(
                "Sazka",
                "Rozhodci",
                ", ".join(
                    wager.decision_method.judges
                ),
            )

    add("Udalosti", "Celkem", len(bar.events))

    recent = bar.events[-25:]

    start = len(bar.events) - len(recent) + 1

    for index, event in enumerate(
        recent,
        start=start,
    ):

        name = (
            event
            if isinstance(event, str)
            else getattr(
                event,
                "name",
                type(event).__name__,
            )
        )

        add("Udalosti", index, name)

    return BarViewSnapshot(
        clock=str(bar.bar_clock.time_text),
        local_tick=bar.bar_clock.tick_count,
        pitch=pitch,
        cells=cells,
        rows=tuple(rows),
    )


def fit_geometry(snapshot, width, height):

    if not snapshot.cells:
        return 0.0, 0.0, 1.0

    radius = snapshot.pitch / sqrt(3)

    x0 = min(c.x for c in snapshot.cells) - radius
    x1 = max(c.x for c in snapshot.cells) + radius

    y0 = min(c.y for c in snapshot.cells) - radius
    y1 = max(c.y for c in snapshot.cells) + radius

    scale = min(
        max(1.0, width - 32) / (x1 - x0),
        max(1.0, height - 32) / (y1 - y0),
    )

    ox = width / 2 - (x0 + x1) / 2 * scale
    oy = height / 2 - (y0 + y1) / 2 * scale

    return ox, oy, scale


class BarView:

    COLORS = {
        "table": "#735339",
        "chair": "#544272",
        "bar": "#66519c",
        "entrance": "#266353",
        "back_room_door": "#266353",
        "service_floor": "#303b51",
        "customer_floor": "#465473",
        "standing_place": "#3e405c",
        "seating_place": "#544272",
        "permanent_clearance": "#273d42",
        "open_floor": "#222839",
    }

    def __init__(self, notebook):

        import tkinter as tk
        from tkinter import ttk

        self.frame = ttk.Frame(
            notebook,
            padding=10,
        )

        notebook.add(
            self.frame,
            text="Mapa baru",
        )

        self.frame.columnconfigure(0, weight=3)
        self.frame.columnconfigure(1, weight=2)
        self.frame.rowconfigure(1, weight=1)

        self.snapshot = BarViewSnapshot(
            "", 0, 1000.0, (), ()
        )

        self.selected = None

        self.status = tk.StringVar(
            master=self.frame
        )

        self.cell_info = tk.StringVar(
            master=self.frame,
            value="Vyber hexagonalni bunku.",
        )

        ttk.Label(
            self.frame,
            textvariable=self.status,
            style="Muted.TLabel",
        ).grid(
            row=0,
            column=0,
            columnspan=2,
            sticky="w",
            pady=(0, 8),
        )

        self.canvas = tk.Canvas(
            self.frame,
            background="#141827",
            highlightthickness=1,
            highlightbackground="#514177",
            width=620,
            height=360,
        )

        self.canvas.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=(0, 8),
        )

        self.canvas.bind(
            "<Configure>",
            lambda event: self.draw(),
        )

        self.canvas.bind(
            "<Button-1>",
            self._clicked,
        )

        side = ttk.Frame(self.frame)

        side.grid(
            row=1,
            column=1,
            sticky="nsew",
        )

        side.rowconfigure(0, weight=1)
        side.columnconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            side,
            columns=("group", "field", "value"),
            show="headings",
        )

        for key, title, width in (
            ("group", "Oblast", 120),
            ("field", "Vlastnost", 170),
            ("value", "Skutecny stav", 230),
        ):

            self.tree.heading(
                key, text=title
            )

            self.tree.column(
                key, width=width
            )

        self.tree.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        vertical = ttk.Scrollbar(
            side,
            orient="vertical",
            command=self.tree.yview,
        )

        vertical.grid(
            row=0, column=1, sticky="ns"
        )

        horizontal = ttk.Scrollbar(
            side,
            orient="horizontal",
            command=self.tree.xview,
        )

        horizontal.grid(
            row=1, column=0, sticky="ew"
        )

        self.tree.configure(
            yscrollcommand=vertical.set,
            xscrollcommand=horizontal.set,
        )

        ttk.Label(
            self.frame,
            textvariable=self.cell_info,
            wraplength=800,
            justify="left",
        ).grid(
            row=2,
            column=0,
            columnspan=2,
            sticky="w",
            pady=8,
        )

        ttk.Label(
            self.frame,
            text=(
                "Mapa: skutecne stredy bunek. "
                "Sedadla a logicke polohy hostu jsou "
                "v seznamu. Bez domysleni souradnic."
            ),
            style="Muted.TLabel",
        ).grid(
            row=3,
            column=0,
            columnspan=2,
            sticky="w",
        )

    def refresh(self, snapshot):

        if not isinstance(snapshot, BarViewSnapshot):
            raise TypeError("BarViewSnapshot required.")

        previous = self.snapshot

        self.snapshot = snapshot

        self.status.set(
            f"Cas v baru: {snapshot.clock}"
            f" | Lokalni tick: {snapshot.local_tick}"
            f" | Hexagonalni bunky: {len(snapshot.cells)}"
        )

        if previous.rows != snapshot.rows:

            position = self.tree.yview()

            for row in self.tree.get_children():

                self.tree.delete(row)

            for values in snapshot.rows:

                self.tree.insert(
                    "", "end", values=values
                )

            if position:

                self.tree.yview_moveto(position[0])

        if not any(
            cell.name == self.selected
            for cell in snapshot.cells
        ):

            self.selected = None

        self._describe()

        if (
            previous.cells != snapshot.cells
            or previous.pitch != snapshot.pitch
        ):

            self.draw()

    def _clicked(self, event):

        items = self.canvas.find_overlapping(
            event.x, event.y,
            event.x, event.y,
        )

        for item in reversed(items):

            for tag in self.canvas.gettags(item):

                if tag.startswith("bar_cell_"):

                    index = int(
                        tag.rsplit("_", 1)[1]
                    )

                    if index < len(self.snapshot.cells):

                        self.select(
                            self.snapshot.cells[index].name
                        )

                    return

    def select(self, name):

        if not any(
            cell.name == name
            for cell in self.snapshot.cells
        ):

            raise KeyError(name)

        self.selected = name

        self._describe()

        self.draw()

    def _describe(self):

        cell = next((
            cell for cell in self.snapshot.cells
            if cell.name == self.selected
        ), None)

        if cell is None:

            self.cell_info.set(
                "Vyber hexagonalni bunku."
            )

            return

        self.cell_info.set(
            f"{cell.name} | {cell.kind}"
            f" | X={cell.x:.4f}, Y={cell.y:.4f}"
            f" | Pruchodna: {display(cell.walkable)}"
            f" | Sedadlo: {display(cell.seating)}"
            f" | Dvere: {display(cell.door)}"
            f" | Spojeni: {display(cell.connects_to)}"
            f" | Obsazeni: {display(cell.occupied_by)}"
        )

    def draw(self):

        canvas = self.canvas

        canvas.delete("all")

        width = max(1, canvas.winfo_width())
        height = max(1, canvas.winfo_height())

        ox, oy, scale = fit_geometry(
            self.snapshot, width, height
        )

        radius = (
            self.snapshot.pitch
            / sqrt(3)
            * scale
            * 0.96
        )

        for index, cell in enumerate(
            self.snapshot.cells
        ):

            x = ox + cell.x * scale
            y = oy + cell.y * scale

            points = []

            for corner in range(6):

                angle = (
                    30 + 60 * corner
                ) * pi / 180

                points.extend((
                    x + radius * cos(angle),
                    y + radius * sin(angle),
                ))

            tags = (
                "bar_cell",
                f"bar_cell_{index}",
            )

            canvas.create_polygon(
                *points,
                fill=self.COLORS.get(
                    cell.kind, "#34394e"
                ),
                outline=(
                    "#ffffff"
                    if cell.name == self.selected
                    else "#60647e"
                ),
                width=(
                    3 if cell.name == self.selected else 1
                ),
                tags=tags,
            )

            short = {
                "center_table": "Stul",
                "entrance_door": "Vchod",
                "main_bar": "Bar",
                "back_room_door": "Zazemi",
                "bar_service_floor": "Obsluha",
            }.get(cell.name)

            if short:

                canvas.create_text(
                    x, y,
                    text=short,
                    fill="#ffffff",
                    font=("Segoe UI", 9),
                    tags=tags,
                )

            if cell.occupied_by is not None:

                r = min(7, radius / 3)

                canvas.create_oval(
                    x-r, y-r, x+r, y+r,
                    fill="#eaa455",
                    outline="#ffffff",
                    tags=tags + ("occupied_cell",),
                )

                canvas.create_text(
                    x,
                    y - r - 6,
                    text=cell.occupied_by,
                    fill="#eaa455",
                    font=("Segoe UI", 8),
                    tags=tags,
                )
