"""Read-only inspection of existing feline cognitive state."""

from dataclasses import dataclass

from cats.cat_mind_result_state import (
    CatIntentionSelectedEvent,
)


NEEDS = (
    "hunger",
    "thirst",
    "fatigue",
    "safety",
    "social",
    "curiosity",
)

TRAITS = (
    "curiosity",
    "courage",
    "aggression",
    "empathy",
    "patience",
)


@dataclass(frozen=True, slots=True)
class CatMindSnapshot:

    key: int
    name: str

    rows: tuple[tuple[str, str, str], ...]


def display(value):

    if value is None:
        return "Nedefinovano"

    if isinstance(value, bool):
        return "Ano" if value else "Ne"

    if isinstance(value, float):
        return f"{value:.6g}"

    return str(value)


def capture_cat_mind(cat):

    rows = []

    def add(section, label, value):

        rows.append((
            str(section),
            str(label),
            display(value),
        ))

    def intention(section, candidate):

        if candidate is None:

            add(section, "Stav", None)
            return

        add(section, "Typ", candidate.type)
        add(section, "Skore", candidate.score)
        add(section, "Cil", candidate.target)

        add(
            section,
            "Duvody",
            ", ".join(
                str(reason)
                for reason in candidate.reasons
            ),
        )

    mind = cat.mind

    add("Identita", "Jmeno", cat.name)

    add(
        "Identita",
        "Kanonicka identita",
        cat.canonical_identity,
    )

    add("Identita", "Vrstva", cat.current_layer)
    add("Identita", "Poloha", cat.position)
    add("Identita", "Stav", cat.state)
    add("Identita", "Energie ideje", cat.idea_energy)

    for name in NEEDS:

        add(
            "Potreby",
            name,
            getattr(cat.needs, name),
        )

    add(
        "Potreby",
        "Dominantni potreba",
        cat.needs.dominant,
    )

    add(
        "Potreby",
        "Lokalni tick potreb",
        cat.needs.tick,
    )

    if cat.personality is None:

        add("Osobnost", "Stav", None)

    else:

        for name in TRAITS:

            add(
                "Osobnost",
                name,
                getattr(
                    cat.personality.traits,
                    name,
                ),
            )

    if cat.intellect is None:

        add("Intelekt", "Stav", None)

    else:

        for name in (
            "score",
            "normalized",
            "source",
            "distribution",
        ):

            add(
                "Intelekt",
                name,
                getattr(cat.intellect, name),
            )

    if mind is None:

        add("Mysl", "Stav", None)

        return CatMindSnapshot(
            key=id(cat),
            name=str(cat.name),
            rows=tuple(rows),
        )

    add(
        "Mysl",
        "Pocet rozhodnuti",
        mind.decision_count,
    )

    intention(
        "Aktualni zamer",
        mind.current_intention,
    )

    intention(
        "Predchozi zamer",
        mind.previous_intention,
    )

    add(
        "Navigace",
        "Navrhovany zamer tela",
        cat.suggested_intent,
    )

    add(
        "Navigace",
        "Cil",
        cat.navigation_target,
    )

    add(
        "Kandidati",
        "Pocet",
        len(mind.candidates),
    )

    for index, candidate in enumerate(
        mind.candidates,
        start=1,
    ):

        intention(
            f"Kandidat {index}",
            candidate,
        )

    observations = getattr(
        mind,
        "last_observations",
        None,
    )

    if observations is None:

        add(
            "Posledni vnimani",
            "Stav",
            "Dosud nezaznamenano",
        )

    else:

        for name in (
            "current_layer",
            "position",
            "vision_radius",
            "bar_known",
            "bar_visible",
            "bar_distance",
            "cronenberg_danger",
            "interesting_unknown",
            "ozone_detected",
            "cronenberg_scent_recognized",
            "can_create_exploration_pair",
        ):

            add(
                "Posledni vnimani",
                name,
                getattr(observations, name),
            )

        for name in (
            "nearby_cats",
            "visible_cronenbergs",
            "huntable_cronenbergs",
            "visible_boxes",
            "unexplored_boxes",
            "smelled_entities",
        ):

            values = getattr(
                observations,
                name,
            )

            add(
                "Posledni vnimani",
                name,
                ", ".join(
                    str(value)
                    for value in values
                ) or "Zadne",
            )

        add(
            "Posledni vnimani",
            "Pocet pachovych vzpominek",
            len(observations.scent_memories),
        )

        add(
            "Posledni vnimani",
            "Cichove vnimani",
            observations.olfaction.sniffed,
        )

    add(
        "Historie mysli",
        "Pocet pozorovani",
        len(mind.observation_history),
    )

    add(
        "Historie mysli",
        "Pocet udalosti",
        len(mind.history),
    )

    last = (
        mind.history[-1]
        if mind.history
        else None
    )

    add(
        "Posledni udalost mysli",
        "Udalost",
        last.name if last is not None else None,
    )

    if isinstance(last, CatIntentionSelectedEvent):

        add(
            "Posledni rozhodnuti",
            "Vybrany zamer",
            last.intention,
        )

        add(
            "Posledni rozhodnuti",
            "Skore",
            last.score,
        )

        add(
            "Posledni rozhodnuti",
            "Duvody",
            ", ".join(last.reasons),
        )

        add(
            "Posledni rozhodnuti",
            "Kvantovy hod",
            last.quantum_roll,
        )

        add(
            "Posledni rozhodnuti",
            "Kategorie intelektu",
            last.intellect_category,
        )

        for index, candidate in enumerate(
            last.finalists,
            start=1,
        ):

            intention(
                f"Finalista {index}",
                candidate,
            )

    elif last is not None:

        add(
            "Posledni udalost mysli",
            "Duvod",
            getattr(last, "reason", None),
        )

    # Only a bounded tail of existing history.
    # No new cognitive events are produced.

    recent = mind.history[-20:]

    first = (
        len(mind.history) - len(recent) + 1
    )

    for index, event in enumerate(
        recent,
        start=first,
    ):

        add(
            "Historie mysli",
            index,
            (
                f"{event.name} | "
                f"{display(getattr(event, 'intention', None))}"
            ),
        )

    if cat.memory is not None:

        records = tuple(
            cat.memory.records()
        )

        add(
            "Pamet",
            "Pocet zaznamu",
            len(records),
        )

        for index, event in enumerate(
            records[-10:],
            start=max(1, len(records) - 9),
        ):

            add(
                "Pamet",
                index,
                event.event_type,
            )

    else:

        add("Pamet", "Stav", None)

    return CatMindSnapshot(
        key=id(cat),
        name=str(cat.name),
        rows=tuple(rows),
    )


def capture_cat_minds(scene):

    layer = getattr(
        scene.universe,
        "cats_layer",
        None,
    )

    if layer is None:
        return ()

    return tuple(
        capture_cat_mind(cat)
        for cat in layer.cats
    )


class CatMindView:

    def __init__(self, notebook):

        import tkinter as tk
        from tkinter import ttk

        self.frame = ttk.Frame(
            notebook,
            padding=10,
        )

        notebook.add(
            self.frame,
            text="Mysl kocky",
        )

        self.frame.columnconfigure(0, weight=1)
        self.frame.rowconfigure(2, weight=1)

        self.snapshots = ()
        self.selected = None

        self.choice = tk.StringVar(
            master=self.frame
        )

        self.status = tk.StringVar(
            master=self.frame
        )

        toolbar = ttk.Frame(self.frame)

        toolbar.grid(
            row=0,
            column=0,
            sticky="ew",
        )

        ttk.Label(
            toolbar,
            text="Vyber kocku:",
        ).pack(side="left")

        self.selector = ttk.Combobox(
            toolbar,
            textvariable=self.choice,
            state="readonly",
            width=35,
        )

        self.selector.pack(
            side="left",
            padx=8,
        )

        self.selector.bind(
            "<<ComboboxSelected>>",
            self._selection_changed,
        )

        ttk.Label(
            self.frame,
            text=(
                "Aktualni stav a posledni zaznamenane "
                "udalosti. Pouze pro cteni."
            ),
            style="Muted.TLabel",
        ).grid(
            row=1,
            column=0,
            sticky="w",
            pady=8,
        )

        content = ttk.Frame(self.frame)

        content.grid(
            row=2,
            column=0,
            sticky="nsew",
        )

        content.columnconfigure(0, weight=1)
        content.rowconfigure(0, weight=1)

        self.tree = ttk.Treeview(
            content,
            columns=("section", "field", "value"),
            show="headings",
        )

        self.tree.heading(
            "section", text="Oblast"
        )

        self.tree.heading(
            "field", text="Vlastnost"
        )

        self.tree.heading(
            "value", text="Skutecny stav"
        )

        self.tree.column(
            "section", width=205
        )

        self.tree.column(
            "field", width=230
        )

        self.tree.column(
            "value", width=550
        )

        self.tree.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        vertical = ttk.Scrollbar(
            content,
            orient="vertical",
            command=self.tree.yview,
        )

        vertical.grid(
            row=0,
            column=1,
            sticky="ns",
        )

        horizontal = ttk.Scrollbar(
            content,
            orient="horizontal",
            command=self.tree.xview,
        )

        horizontal.grid(
            row=1,
            column=0,
            sticky="ew",
        )

        self.tree.configure(
            yscrollcommand=vertical.set,
            xscrollcommand=horizontal.set,
        )

        ttk.Label(
            self.frame,
            textvariable=self.status,
            style="Muted.TLabel",
        ).grid(
            row=3,
            column=0,
            sticky="w",
            pady=8,
        )

    def refresh(self, snapshots):

        self.snapshots = snapshots

        self.selector.configure(
            values=tuple(
                f"{index + 1}. {item.name}"
                for index, item in enumerate(
                    snapshots
                )
            ),
        )

        index = next(
            (
                index
                for index, item in enumerate(
                    snapshots
                )
                if item.key == self.selected
            ),
            None,
        )

        if index is None and snapshots:
            index = 0

        if index is None:

            self.choice.set("")
            self.selected = None

        else:

            self.selector.current(index)

            self.selected = snapshots[index].key

        self._render()

    def _selection_changed(self, event=None):

        index = self.selector.current()

        if 0 <= index < len(self.snapshots):

            self.selected = (
                self.snapshots[index].key
            )

        self._render()

    def _render(self):

        item = next(
            (
                item
                for item in self.snapshots
                if item.key == self.selected
            ),
            None,
        )

        rows = (
            item.rows
            if item is not None
            else ()
        )

        current = tuple(
            tuple(
                self.tree.item(row, "values")
            )
            for row in self.tree.get_children()
        )

        # Do not rebuild an unchanged view.

        if current != rows:

            position = self.tree.yview()

            for row in self.tree.get_children():
                self.tree.delete(row)

            for values in rows:
                self.tree.insert(
                    "", "end", values=values
                )

            if position:
                self.tree.yview_moveto(position[0])

        self.status.set(
            f"Registrovane kocky: {len(self.snapshots)}"
            f" | Vybrana: "
            f"{item.name if item else 'Zadna'}"
            f" | Zaznamy: {len(rows)}"
        )
