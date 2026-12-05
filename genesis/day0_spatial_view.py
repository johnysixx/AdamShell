"""Read-only spatial monitor for canonical Day0 objects."""

from dataclasses import dataclass
from math import isfinite

from core.entity.components import SpatialVector3


@dataclass(frozen=True, slots=True)
class SpatialObject:
    key: tuple[str, str, int]
    name: str
    kind: str
    layer: str
    position: SpatialVector3 | None
    details: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class SpatialSnapshot:
    tick: int
    objects: tuple[SpatialObject, ...]

    @property
    def layers(self):
        return tuple(sorted({
            item.layer for item in self.objects
        }))

    def in_layer(self, layer):
        return tuple(
            item for item in self.objects
            if item.layer == layer
        )


def capture_position(value):
    if value is None:
        return None

    if not isinstance(value, SpatialVector3):
        raise TypeError("SpatialVector3 required.")

    if not all(isfinite(n) for n in (
        value.x, value.y, value.z
    )):
        raise ValueError("Non-finite position.")

    return SpatialVector3(
        value.x, value.y, value.z
    )


def display(value):
    return (
        "Nedefinovano"
        if value is None
        else str(value)
    )


def capture_space(scene):
    universe = scene.universe
    objects = []
    seen = set()

    def add(source, name, kind, layer, details):

        if id(source) in seen:
            return

        seen.add(id(source))

        objects.append(SpatialObject(
            key=(kind, str(name), id(source)),
            name=str(name),
            kind=kind,
            layer=(
                str(layer)
                if layer is not None
                else "unknown"
            ),
            position=capture_position(
                source.position
            ),
            details=tuple(
                (label, display(value))
                for label, value in details
            ),
        ))

    cats_layer = getattr(
        universe, "cats_layer", None
    )

    if cats_layer is not None:

        for cat in cats_layer.cats:

            add(
                cat,
                cat.name,
                "cat",
                cat.current_layer,
                (
                    ("Stav", cat.state),
                    ("Identita", cat.canonical_identity),
                    ("Barva", cat.color),
                    ("Pohlavi", cat.sex),
                    ("Energie ideje", cat.idea_energy),
                    ("Hlad", cat.needs.hunger),
                    ("Zizen", cat.needs.thirst),
                    ("Unava", cat.needs.fatigue),
                    ("Zamer", cat.suggested_intent),
                    ("Cil", cat.navigation_target),
                ),
            )

    for box in universe.quantum_boxes:

        add(
            box,
            box.id,
            "box",
            box.current_layer,
            (
                ("Stav", box.state),
                ("Trida", box.box_class),
                ("Vek", box.age_ticks),
            ),
        )

    for creature in universe.cronenbergs:

        add(
            creature,
            creature.id,
            "cronenberg",
            creature.location,
            (
                ("Stav", creature.state),
                ("Velikost", creature.size),
                ("Energie", creature.energy),
                ("Vek", creature.age),
            ),
        )

    return SpatialSnapshot(
        tick=universe.universe_tick,
        objects=tuple(objects),
    )


def project(position, plane):
    if not isinstance(position, SpatialVector3):
        raise TypeError("SpatialVector3 required.")

    if plane == "XY":
        return position.x, position.y

    if plane == "XZ":
        return position.x, position.z

    if plane == "YZ":
        return position.y, position.z

    raise ValueError("Unsupported projection.")


def screen_position(
    position, plane, width, height, scale
):
    if not isfinite(scale) or scale <= 0:
        raise ValueError("Invalid scale.")

    x, y = project(position, plane)

    return (
        width / 2 + x * scale,
        height / 2 - y * scale,
    )


class SpatialView:

    def __init__(self, notebook):

        import tkinter as tk
        from tkinter import ttk

        self.frame = ttk.Frame(
            notebook, padding=10
        )

        notebook.add(
            self.frame, text="Prostor"
        )

        self.frame.columnconfigure(0, weight=1)
        self.frame.rowconfigure(1, weight=1)

        self.snapshot = SpatialSnapshot(0, ())
        self.visible = ()
        self.selected = None
        self.scale = 55.0

        self.layer = tk.StringVar(
            master=self.frame,
            value="quantum_layer",
        )

        self.plane = tk.StringVar(
            master=self.frame,
            value="XY",
        )

        self.summary = tk.StringVar(
            master=self.frame
        )

        self.inspector = tk.StringVar(
            master=self.frame,
            value="Vyber objekt.",
        )

        toolbar = ttk.Frame(self.frame)

        toolbar.grid(
            row=0, column=0, columnspan=2,
            sticky="ew", pady=(0, 10),
        )

        ttk.Label(
            toolbar, text="Vrstva:"
        ).pack(side="left")

        self.layer_box = ttk.Combobox(
            toolbar,
            textvariable=self.layer,
            state="readonly",
            width=24,
        )

        self.layer_box.pack(
            side="left", padx=8
        )

        self.layer_box.bind(
            "<<ComboboxSelected>>",
            self._layer_changed,
        )

        self.plane_box = ttk.Combobox(
            toolbar,
            textvariable=self.plane,
            values=("XY", "XZ", "YZ"),
            state="readonly",
            width=5,
        )

        self.plane_box.pack(
            side="left", padx=8
        )

        self.plane_box.bind(
            "<<ComboboxSelected>>",
            lambda event: self.draw(),
        )

        for label, factor in (
            ("Zoom +", 1.25),
            ("Zoom -", 0.8),
        ):
            ttk.Button(
                toolbar,
                text=label,
                command=lambda f=factor: self.zoom(f),
            ).pack(side="left", padx=3)

        ttk.Button(
            toolbar,
            text="Vychozi meritko",
            command=self.reset_zoom,
        ).pack(side="left", padx=3)

        self.canvas = tk.Canvas(
            self.frame,
            background="#141827",
            highlightthickness=1,
            highlightbackground="#393e55",
            width=640,
            height=440,
        )

        self.canvas.grid(
            row=1, column=0, sticky="nsew"
        )

        self.canvas.bind(
            "<Configure>",
            lambda event: self.draw(),
        )

        self.canvas.bind(
            "<Button-1>", self._canvas_clicked
        )

        side = ttk.Frame(
            self.frame, padding=(10, 0, 0, 0)
        )

        side.grid(
            row=1, column=1, sticky="ns"
        )

        ttk.Label(
            side,
            text="OBJEKTY VRSTVY",
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w")

        self.object_list = tk.Listbox(
            side,
            background="#191d2b",
            foreground="#e7eaf5",
            selectbackground="#4b3b76",
            selectforeground="#ffffff",
            width=32,
            height=10,
            exportselection=False,
        )

        self.object_list.pack(
            fill="x", pady=8
        )

        self.object_list.bind(
            "<<ListboxSelect>>",
            self._list_selected,
        )

        ttk.Label(
            side,
            textvariable=self.inspector,
            wraplength=265,
            justify="left",
        ).pack(anchor="nw")

        ttk.Label(
            self.frame,
            textvariable=self.summary,
            style="Muted.TLabel",
        ).grid(
            row=2, column=0, columnspan=2,
            sticky="w", pady=(8, 0),
        )

    def zoom(self, factor):

        self.scale = max(
            0.1, min(5000.0, self.scale * factor)
        )

        self.draw()

    def reset_zoom(self):

        self.scale = 55.0
        self.draw()

    def refresh(self, snapshot):

        if not isinstance(snapshot, SpatialSnapshot):
            raise TypeError("SpatialSnapshot required.")

        self.snapshot = snapshot

        layers = tuple(sorted({
            "quantum_layer",
            "meeting_place",
            "idea_universe",
            *snapshot.layers,
        }))

        self.layer_box.configure(values=layers)

        if self.layer.get() not in layers:
            self.layer.set("quantum_layer")

        self._refresh_list()
        self.draw()

    def _layer_changed(self, event=None):

        self.selected = None
        self._refresh_list()
        self.draw()

    def _refresh_list(self):

        self.visible = self.snapshot.in_layer(
            self.layer.get()
        )

        self.object_list.delete(0, "end")

        for index, item in enumerate(self.visible):

            suffix = (
                " [bez pozice]"
                if item.position is None
                else ""
            )

            self.object_list.insert(
                "end", item.name + suffix
            )

            if item.key == self.selected:
                self.object_list.selection_set(index)

        if not any(
            item.key == self.selected
            for item in self.visible
        ):
            self.selected = None

        self._update_inspector()

    def _list_selected(self, event=None):

        selection = self.object_list.curselection()

        if selection:
            self.select(
                self.visible[selection[0]].key
            )

    def _canvas_clicked(self, event):

        current = self.canvas.find_withtag("current")

        if not current:
            return

        for tag in self.canvas.gettags(current[0]):

            if tag.startswith("object_"):

                index = int(tag.split("_", 1)[1])

                if index < len(self.visible):
                    self.select(
                        self.visible[index].key
                    )

                return

    def select(self, key):

        self.selected = key
        self._refresh_list()
        self.draw()

    def _update_inspector(self):

        item = next((
            item for item in self.visible
            if item.key == self.selected
        ), None)

        if item is None:
            self.inspector.set(
                "Vyber objekt v seznamu nebo na mape."
            )
            return

        p = item.position

        coordinates = (
            "Poloha nedefinovana"
            if p is None
            else (
                f"X: {p.x:.6f}\n"
                f"Y: {p.y:.6f}\n"
                f"Z: {p.z:.6f}"
            )
        )

        details = "\n".join(
            f"{name}: {value}"
            for name, value in item.details
        )

        self.inspector.set(
            f"{item.name}\n"
            f"Typ: {item.kind}\n"
            f"Vrstva: {item.layer}\n\n"
            f"{coordinates}\n\n"
            f"{details}"
        )

    def draw(self):

        canvas = self.canvas
        canvas.delete("all")

        width = max(1, canvas.winfo_width())
        height = max(1, canvas.winfo_height())

        cx, cy = width / 2, height / 2

        scale = self.scale
        plane = self.plane.get()

        grid = scale

        while grid < 24:
            grid *= 10

        while grid > 240:
            grid /= 10

        x = cx % grid

        while x < width:
            canvas.create_line(
                x, 0, x, height, fill="#292f43"
            )
            x += grid

        y = cy % grid

        while y < height:
            canvas.create_line(
                0, y, width, y, fill="#292f43"
            )
            y += grid

        canvas.create_line(
            cx, 0, cx, height, fill="#62687e"
        )

        canvas.create_line(
            0, cy, width, cy, fill="#62687e"
        )

        canvas.create_text(
            cx + 12, 12,
            text=plane[1], fill="#929bb5",
        )

        canvas.create_text(
            width - 12, cy - 12,
            text=plane[0], fill="#929bb5",
        )

        canvas.create_text(
            cx + 12, cy + 12,
            text="0", fill="#929bb5",
        )

        drawn = missing = outside = 0

        for index, item in enumerate(self.visible):

            if item.position is None:
                missing += 1
                continue

            x, y = screen_position(
                item.position,
                plane, width, height, scale,
            )

            if not (
                0 <= x <= width
                and 0 <= y <= height
            ):
                outside += 1
                continue

            tags = (
                "spatial_object",
                f"object_{index}",
            )

            if item.kind == "cat":

                color = (
                    "#eaa455"
                    if item.name.casefold() == "garfield"
                    else "#78add7"
                )

                canvas.create_oval(
                    x-7, y-7, x+7, y+7,
                    fill=color, outline="", tags=tags,
                )

            elif item.kind == "box":

                color = "#ad91ff"

                canvas.create_rectangle(
                    x-6, y-6, x+6, y+6,
                    fill=color, outline="", tags=tags,
                )

            else:

                color = "#70c6a2"

                canvas.create_polygon(
                    x, y-7, x+7, y,
                    x, y+7, x-7, y,
                    fill=color, outline="", tags=tags,
                )

            canvas.create_text(
                x, y-16,
                text=item.name,
                fill=color,
                font=("Segoe UI", 9),
                tags=tags,
            )

            if item.key == self.selected:

                canvas.create_oval(
                    x-13, y-13, x+13, y+13,
                    outline="#ffffff",
                    dash=(3, 3),
                    tags=tags,
                )

            drawn += 1

        self.summary.set(
            f"Publikacni tick: {self.snapshot.tick}"
            f" | Vrstva: {self.layer.get()}"
            f" | Projekce: {plane}"
            f" | Zobrazeno: {drawn}"
            f" | Bez pozice: {missing}"
            f" | Mimo vyrez: {outside}"
            f" | {scale:.2f} px/jednotku"
        )
