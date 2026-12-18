from dataclasses import fields

from universe.physical_record_state import CosmicHistoryEvent
from universe.particle_objects import (
    CompositeParticle,
    ElementaryParticle,
    ParticleField,
    ParticleInteraction,
)
from universe.particle_state import (
    ParticleFormationState,
)
from universe.particles_process_state import (
    ParticlesProcessState,
)
from universe.physical_formation_result_state import (
    ParticleFormationResult,
)


class Particles:

    def __init__(self, universe):
        self.universe = universe
        self.name = "particles"
        self.type = "particle_layer"
        self.state = ParticlesProcessState.READY

        self.elementary_particles = {}
        self.composite_particles = {}
        self.fields = {}
        self.interactions = {}

        self.particle_state = ParticleFormationState()
        self.result = None
        self._formation_in_progress = False

        self.public_state = self._build_public_state()

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, state):
        if not isinstance(
            state,
            ParticlesProcessState,
        ):
            raise TypeError(
                "Particles process state must use "
                "ParticlesProcessState."
            )

        self._state = state

    def _build_public_state(self):
        return {
            "name": self.name,
            "type": self.type,
            "state": self.state.value,
            "elementary_particles": {
                name: particle.to_dict()
                for name, particle
                in self.elementary_particles.items()
            },
            "composite_particles": {
                name: particle.to_dict()
                for name, particle
                in self.composite_particles.items()
            },
            "fields": {
                name: field.to_dict()
                for name, field in self.fields.items()
            },
            "interactions": {
                name: interaction.to_dict()
                for name, interaction
                in self.interactions.items()
            },
            "particle_state": (
                self.particle_state.to_dict()
            ),
        }

    def _refresh_public_state(self):
        self.public_state = self._build_public_state()

    def _require_cosmology_access(self):

        universe = self.universe

        if (
            hasattr(universe, "primordial_cosmology")
            or hasattr(
                universe,
                "primordial_particle_formation",
            )
        ):

            from universe.primordial_particle_formation import (
                require_particle_formation_access,
            )

            require_particle_formation_access(self)

    def form_particles(self):
        self._require_cosmology_access()

        if self._formation_in_progress:

            raise RuntimeError(
                "Particle formation already in progress."
            )

        if self.result is not None:

            if (
                self.state is not ParticlesProcessState.FORMED
                or self.universe.world.get("particles")
                is not self.public_state
            ):

                raise RuntimeError(
                    "Completed particle publication is not current."
                )

            return self.result

        return (
            self.universe
            .quantum_error_boundary.execute(
                operation=(
                    self._form_particles_atomic
                ),
                source_component="particles",
                source_operation="form_particles",
            )
        )

    def _form_particles_atomic(self):
        """Rollback one formation attempt before error publication."""

        self._require_cosmology_access()

        if self._formation_in_progress:

            raise RuntimeError(
                "Particle formation already in progress."
            )

        if self.state is not ParticlesProcessState.READY:

            raise RuntimeError(
                "Particle formation is not ready."
            )

        universe = self.universe

        world = universe.world

        previous_world = world.copy()

        previous_history = world.get(
            "cosmic_history"
        )

        had_history = "cosmic_history" in world

        if had_history and not isinstance(
            previous_history,
            list,
        ):

            raise TypeError(
                "Cosmic history must use a list."
            )

        history_events = (
            tuple(previous_history)
            if had_history
            else ()
        )

        if (
            had_history
            and universe.big_bang is not None
            and previous_history is universe.big_bang.phases
        ):

            raise RuntimeError(
                "Origin and cosmic history must be separate."
            )

        registry_names = (
            "elementary_particles",
            "composite_particles",
            "fields",
            "interactions",
        )

        previous_registries = tuple(
            (
                name,
                getattr(self, name),
                dict(getattr(self, name)),
            )
            for name in registry_names
        )

        previous_formation = self.particle_state

        previous_values = tuple(
            (
                field.name,
                getattr(previous_formation, field.name),
            )
            for field in fields(previous_formation)
        )

        previous_state = self.state

        previous_result = self.result

        previous_public = self.public_state

        owner = getattr(
            universe,
            "primordial_particle_formation",
            None,
        )

        previous_record = (
            owner.record
            if owner is not None
            else None
        )

        self._formation_in_progress = True

        try:

            result = self._form_particles_unprotected()

            if (
                not isinstance(
                    result,
                    ParticleFormationResult,
                )
                or result is not self.result
                or self.state is not ParticlesProcessState.FORMED
                or result.state is not self.state
                or result.particle_state is not previous_formation
                or self.particle_state is not previous_formation
                or universe.world is not world
                or world.get("particles") is not self.public_state
            ):

                raise RuntimeError(
                    "Incomplete particle formation publication."
                )

            for name, registry, _ in previous_registries:

                current = getattr(self, name)

                recorded = getattr(result, name)

                if (
                    current is not registry
                    or set(current) != set(recorded)
                    or any(
                        recorded[key] is not value
                        for key, value in current.items()
                    )
                ):

                    raise RuntimeError(
                        "Particle registry ownership changed."
                    )

            if (
                len(self.elementary_particles) != 18
                or set(self.composite_particles)
                != {"proton", "neutron"}
                or not all(
                    getattr(self.particle_state, field.name) is True
                    for field in fields(self.particle_state)
                )
            ):

                raise RuntimeError(
                    "Incomplete particle formation."
                )

            history = world.get("cosmic_history")

            if (
                not isinstance(history, list)
                or (
                    had_history
                    and history is not previous_history
                )
                or len(history) != len(history_events) + 1
                or any(
                    history[index] is not event
                    for index, event in enumerate(history_events)
                )
                or not isinstance(history[-1], CosmicHistoryEvent)
                or history[-1].name != "particles_formed"
            ):

                raise RuntimeError(
                    "Incomplete particle history publication."
                )

            self._require_cosmology_access()

            if owner is not None:

                owner._publish_formation_record(
                    self,
                    result,
                    history[-1],
                )

                record = owner.record

                if (
                    record is None
                    or record.result is not result
                    or record.event is not history[-1]
                    or record.conditions is not owner._active_conditions
                    or universe.world is not world
                    or world.get("particles") is not self.public_state
                    or world.get("cosmic_history") is not history
                ):

                    raise RuntimeError(
                        "Incomplete canonical particle record."
                    )

            return result

        except BaseException:

            if owner is not None:

                owner._record = previous_record

            for name, registry, contents in previous_registries:

                registry.clear()

                registry.update(contents)

                setattr(self, name, registry)

            for name, value in previous_values:

                setattr(
                    previous_formation,
                    name,
                    value,
                )

            self.particle_state = previous_formation

            self.state = previous_state

            self.result = previous_result

            self.public_state = previous_public

            if had_history:

                previous_history[:] = history_events

            universe.world = world

            world.clear()

            world.update(previous_world)

            raise

        finally:

            self._formation_in_progress = False

    def _form_particles_unprotected(self):
        self._require_cosmology_access()
        self.state = ParticlesProcessState.FORMED

        self.form_quarks()
        self.form_leptons()
        self.form_bosons()
        self.form_fields()
        self.form_nucleons()
        self.define_interactions()

        (
            self.particle_state
            .elementary_particles_formed
        ) = True
        (
            self.particle_state
            .particle_relationships_defined
        ) = True

        self.record_history()
        self.write_to_world()

        print("ELEMENTARY PARTICLES FORMED")
        print("QUARKS AVAILABLE")
        print("LEPTONS AND NEUTRINOS AVAILABLE")
        print("GAUGE BOSONS AVAILABLE")
        print("HIGGS FIELD AND HIGGS BOSON AVAILABLE")
        print("PROTONS AND NEUTRONS FORMED")
        print("PARTICLE RELATIONSHIPS DEFINED")

        self.result = ParticleFormationResult(
            state=self.state,
            elementary_particles=(
                self.elementary_particles
            ),
            composite_particles=(
                self.composite_particles
            ),
            fields=self.fields,
            interactions=self.interactions,
            particle_state=self.particle_state,
        )

        return self.result

    def form_quarks(self):
        self._require_cosmology_access()
        self.add_elementary_particle("up_quark", "quark", "+2/3", "light_quark")
        self.add_elementary_particle("down_quark", "quark", "-1/3", "light_quark")
        self.add_elementary_particle("charm_quark", "quark", "+2/3", "heavy_quark")
        self.add_elementary_particle("strange_quark", "quark", "-1/3", "heavy_quark")
        self.add_elementary_particle("top_quark", "quark", "+2/3", "heavy_quark")
        self.add_elementary_particle("bottom_quark", "quark", "-1/3", "heavy_quark")

        self.particle_state.quarks_available = True

    def form_leptons(self):
        self._require_cosmology_access()
        self.add_elementary_particle("electron", "lepton", "-1", "charged_lepton")
        self.add_elementary_particle("muon", "lepton", "-1", "charged_lepton")
        self.add_elementary_particle("tau", "lepton", "-1", "charged_lepton")

        self.add_elementary_particle("electron_neutrino", "lepton", "0", "neutrino")
        self.add_elementary_particle("muon_neutrino", "lepton", "0", "neutrino")
        self.add_elementary_particle("tau_neutrino", "lepton", "0", "neutrino")

        self.particle_state.leptons_available = True
        self.particle_state.neutrinos_available = True

    def form_bosons(self):
        self._require_cosmology_access()
        self.add_elementary_particle("photon", "gauge_boson", "0", "electromagnetic_force_carrier")
        self.add_elementary_particle("gluon", "gauge_boson", "0", "strong_force_carrier")
        self.add_elementary_particle("w_boson_minus", "gauge_boson", "-1", "weak_force_carrier")
        self.add_elementary_particle("w_boson_plus", "gauge_boson", "+1", "weak_force_carrier")
        self.add_elementary_particle("z_boson", "gauge_boson", "0", "weak_force_carrier")
        self.add_elementary_particle("higgs_boson", "scalar_boson", "0", "higgs_field_excitation")

        self.particle_state.gauge_bosons_available = True
        self.particle_state.higgs_available = True

    def form_fields(self):
        self._require_cosmology_access()
        self.fields["higgs_field"] = ParticleField(
            name="higgs_field",
            type="field",
            state="active",
            role="mass_mechanism",
            related_particle="higgs_boson",
        )

        self.fields["gravity_field"] = ParticleField(
            name="gravity_field",
            type="symbolic_field",
            state="active",
            role="spacetime_curvature",
            note=(
                "graviton is not modeled as confirmed "
                "particle here"
            ),
        )

    def add_elementary_particle(self, name, particle_family, electric_charge, role):
        self._require_cosmology_access()
        self.elementary_particles[name] = ElementaryParticle(
            name=name,
            type="elementary_particle",
            family=particle_family,
            electric_charge=electric_charge,
            role=role,
            state="available",
            origin="early_universe_particle_formation",
        )

    def form_nucleons(self):
        self._require_cosmology_access()
        self.composite_particles["proton"] = CompositeParticle(
            name="proton",
            type="composite_particle",
            family="baryon",
            state="formed",
            composition=(
                "up_quark",
                "up_quark",
                "down_quark",
            ),
            electric_charge="+1",
            future_use=(
                "atomic_nuclei",
                "elements",
            ),
        )

        self.composite_particles["neutron"] = CompositeParticle(
            name="neutron",
            type="composite_particle",
            family="baryon",
            state="formed",
            composition=(
                "up_quark",
                "down_quark",
                "down_quark",
            ),
            electric_charge="0",
            future_use=(
                "atomic_nuclei",
                "isotopes",
            ),
        )

        self.particle_state.protons_formed = True
        self.particle_state.neutrons_formed = True
        self.particle_state.nucleons_formed = True

    def define_interactions(self):
        self._require_cosmology_access()
        self.interactions["strong_interaction"] = (
            ParticleInteraction(
                name="strong_interaction",
                mediator="gluon",
                acts_on=("quarks",),
                effect=(
                    "binds quarks into protons and neutrons"
                ),
            )
        )

        self.interactions[
            "electromagnetic_interaction"
        ] = ParticleInteraction(
            name="electromagnetic_interaction",
            mediator="photon",
            acts_on=("charged_particles",),
            effect="relates charged particles and light",
        )

        self.interactions["weak_interaction"] = (
            ParticleInteraction(
                name="weak_interaction",
                mediators=(
                    "w_boson_minus",
                    "w_boson_plus",
                    "z_boson",
                ),
                acts_on=(
                    "quarks",
                    "leptons",
                    "neutrinos",
                ),
                effect=(
                    "allows particle transformation and "
                    "beta decay"
                ),
            )
        )

        self.interactions["higgs_mechanism"] = (
            ParticleInteraction(
                name="higgs_mechanism",
                field="higgs_field",
                particle="higgs_boson",
                acts_on=("massive_particles",),
                effect="allows particles to acquire mass",
            )
        )

        self.interactions["beta_decay_pattern"] = (
            ParticleInteraction(
                name="beta_decay_pattern",
                example=(
                    "neutron -> proton + electron + "
                    "electron_antineutrino"
                ),
                interaction="weak_interaction",
            )
        )

    def record_history(self):
        self._require_cosmology_access()
        history = self.universe.world.setdefault("cosmic_history", [])

        history.append(
            CosmicHistoryEvent(
                name="particles_formed",
                description=(
                    "Elementary particles, force carriers, the Higgs mechanism, and composite nucleons form after the origin process."
                ),
            )
        )

    def write_to_world(self):
        self._require_cosmology_access()
        self._refresh_public_state()
        self.universe.world["particles"] = self.public_state
