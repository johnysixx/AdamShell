"""Explicit boundary of the G02 primordial epoch.

The existing nuclear, atomic and germinal-cloud
formation APIs remain available in legacy worlds.

A world with primordial cosmology attached may not
activate these later layers until a future canonical
evolution policy provides their proper authority.

This is an internal single-threaded runtime contract,
not protection against arbitrary Python mutation.
"""


LATER_PUBLICATIONS = frozenset({
    'atomic_time',
    'biochemical_foundations',
    'heavy_element_nucleosynthesis',
    'heavy_elements',
    'isotopes',
    'molecules',
    'planetary_material_layer',
    'planets',
    'radioactive_decay',
    'stars',
    'stellar_nucleosynthesis',
    'stellar_systems',
    'supernova_enrichment',
    'supernovae',
    "atomic_nuclei",
    "atoms",
    "cosmic_clouds",
})


LATER_EVENTS = frozenset({
    'atomic_time_defined',
    'biochemical_foundations_formed',
    'elements_up_to_iron_forged',
    'first_stars_formed',
    'heavy_elements_forged',
    'planetary_materials_materialized',
    'planets_formed',
    'radioactive_decay_patterns_recorded',
    'reference_isotopes_formed',
    'reference_molecules_formed',
    'stellar_systems_formed',
    'supernova_enrichment',
    "light_atomic_nuclei_formed",
    "primordial_isotopes_classified",
    "primordial_neutral_atoms_formed",
    "primordial_free_neutrons_decayed",
    "reference_atoms_formed",
    "germinal_clouds_formed",
})


def require_later_epoch_access(universe, layer):

    if layer not in LATER_PUBLICATIONS:

        raise ValueError(
            "Unknown later physical layer."
        )

    if (
        hasattr(universe, "primordial_cosmology")
        or hasattr(
            universe,
            "primordial_particle_formation",
        )
        or hasattr(
            universe,
            "_g02_automatic_evolution",
        )
        or "primordial_cosmology" in universe.world
    ):

        raise RuntimeError(
            "G02 later physical epoch is not enabled: "
            + layer
        )


def require_clear_primordial_epoch(universe):

    from genesis.nuclear_catalogue import (
        verified_catalogue,
    )

    from genesis.isotope_publication import (
        verified_isotope_population,
    )

    catalogue = verified_catalogue(universe)

    isotope_record = verified_isotope_population(
        universe,
        catalogue,
    )

    from genesis.automatic_recombination import (
        verified_recombination,
    )

    atom_record = verified_recombination(universe)

    from genesis.automatic_neutron_decay import verified_neutron_decay

    decay_record, decay_events = verified_neutron_decay(universe)

    world = universe.world

    if (
        "primordial_charge_balance" in world
        and atom_record is None
    ):

        raise RuntimeError(
            "Unexpected primordial charge balance."
        )

    for key in sorted(LATER_PUBLICATIONS):

        if key == "radioactive_decay" and decay_record is not None:

            continue

        if key == "atoms" and atom_record is not None:

            continue

        if (
            key == "isotopes"
            and isotope_record is not None
        ):

            continue

        if (
            key == "atomic_nuclei"
            and catalogue is not None
        ):

            continue

        if key in world:

            raise RuntimeError(
                "Existing later physical publication "
                "cannot enter the primordial epoch: "
                + key
            )

    history = world.get("cosmic_history")

    if not isinstance(history, list):

        raise RuntimeError(
            "Canonical cosmic history is missing."
        )

    for event in history:

        if any(event is owned for owned in decay_events):

            continue

        if atom_record is not None and event is atom_record.event:

            continue

        if (
            isotope_record is not None
            and event is isotope_record.event
        ):

            continue

        if (
            catalogue is not None
            and event is catalogue.event
        ):

            continue

        if getattr(event, "name", None) in LATER_EVENTS:

            raise RuntimeError(
                "Existing later physical history "
                "cannot enter the primordial epoch."
            )
