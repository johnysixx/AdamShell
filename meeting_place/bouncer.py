from core.entity.social_entity import SocialMixin
from universe.logger import UniverseLogger
from cats.cat_meow_bar_access_state import (
    CatMeowBarAccessState,
)
from .bar_objects import BarOrigin, BouncerPrincipleAttributes, CatEntryPolicy
from .bouncer_state import BouncerState
from .cat_meow_event_state import (
    BouncerCatAllowedEvent,
    BouncerCatInvitedGuestAuthorizedEvent,
    BouncerCatInvitedGuestDeniedResult,
    BouncerCatMeowEvent,
    BouncerCatMeowRecognitionEvent,
    BouncerMeowInvitationRegistryRegisteredEvent,
)

class Bouncer(SocialMixin):

    @property
    def state(self):
        return self._state

    @state.setter
    def state(self, state):
        if not isinstance(
            state,
            BouncerState,
        ):
            raise TypeError(
                "Bouncer state must use "
                "BouncerState."
            )

        self._state = state

    def __init__(self, blacklist):
        self.name = 'bouncer'
        self.type = 'bar_guard'
        self.state = BouncerState.STANDING_OUTSIDE_BAR
        self.origin = BarOrigin(layer='meeting_place', event='bouncer appeared at the bar entrance')
        self.principle_attributes = BouncerPrincipleAttributes(principle='masculine_principle', domain=['boundary', 'protection', 'threshold', 'entry_control'])
        self.position = 'outside_bar'
        self.knows_inside_events = False
        self.allowed_guests = ['god', 'serpent', 'pazuzu', 'classical_probe_debug_entity', 'lilith', 'pazuzu_masculine_principle']
        self.blacklist = blacklist
        self.cat_policy = CatEntryPolicy(cats_are_always_allowed=True, pet_cats_on_entry=True)
        self.cat_meow_history = []
        self.meow_invitation_system = None
        self.cat_invited_guest_history = []
        UniverseLogger.boot('BOUNCER CREATED')
        UniverseLogger.boot('BOUNCER STANDS OUTSIDE THE BAR')

    def can_enter(self, entity):
        entity_name = self._get_entity_name(entity)
        if self._is_cat(entity):
            recognition_event = (
                self.receive_cat_meow(
                    entity
                )
            )

            self.pet_cat(
                entity
            )

            allow_event = (
                BouncerCatAllowedEvent(
                    cat=entity_name,
                    meow_recognized=(
                        recognition_event
                        .recognized
                    ),
                )
            )

            self.cat_meow_history.append(
                allow_event
            )

            UniverseLogger.event(
                f'BOUNCER ALLOWS CAT: '
                f'{entity_name}'
            )

            return True
        if self.blacklist.is_banned(entity_name):
            UniverseLogger.event(f'BOUNCER DENIES ENTRY: {entity_name}')
            return False
        if entity_name in self.allowed_guests:
            UniverseLogger.event(f'BOUNCER ALLOWS ENTRY: {entity_name}')
            return True
        UniverseLogger.event(f'BOUNCER DENIES ENTRY: {entity_name}')
        return False

    def eject(self, entity):
        accounted = getattr(
            self,
            "_accounted_eject",
            None,
        )

        if callable(accounted):
            result = accounted(entity)

            if result is not None:
                return result

        return self._eject_unaccounted(entity)

    def _eject_unaccounted(self, entity):
        entity_name = self._get_entity_name(entity)
        if entity_name is None:
            return False
        entity.state = 'ejected'
        entity.position = None
        UniverseLogger.event(f'BOUNCER EJECTS: {entity_name}')
        return True

    def register_meow_invitation_system(
        self,
        invitation_system,
    ):
        self.meow_invitation_system = (
            invitation_system
        )

        return (
            BouncerMeowInvitationRegistryRegisteredEvent()
        )

    def _deny_cat_invited_guest(
        self,
        human,
        inviting_cat,
        reason,
    ):
        return (
            BouncerCatInvitedGuestDeniedResult(
                human=human,
                inviting_cat=inviting_cat,
                reason=reason,
            )
        )

    def can_enter_with_cat(
        self,
        human,
        escorting_cat,
    ):
        human_name = self._get_entity_name(
            human
        )

        cat_name = self._get_entity_name(
            escorting_cat
        )

        claim = self._entity_value(
            human,
            "meow_bar_invitation",
        )

        if claim is None:
            return self._deny_cat_invited_guest(
                human=human_name,
                inviting_cat=cat_name,
                reason="no_MEOW_invitation",
            )

        if not isinstance(
            claim,
            CatMeowBarAccessState,
        ):
            raise TypeError(
                "MEOW bar invitation state must be "
                "CatMeowBarAccessState."
            )

        if claim.source != "cat_MEOW_invitation":
            return self._deny_cat_invited_guest(
                human=human_name,
                inviting_cat=cat_name,
                reason="invalid_MEOW_source",
            )

        if self.meow_invitation_system is None:
            return self._deny_cat_invited_guest(
                human=human_name,
                inviting_cat=cat_name,
                reason="MEOW_registry_unavailable",
            )

        invitation_id = claim.invitation_id

        invitation = (
            self.meow_invitation_system
            .invitation(
                invitation_id
            )
        )

        if invitation is None:
            return self._deny_cat_invited_guest(
                human=human_name,
                inviting_cat=cat_name,
                reason="unknown_MEOW_invitation",
            )

        if invitation.human != human_name:
            return self._deny_cat_invited_guest(
                human=human_name,
                inviting_cat=cat_name,
                reason="MEOW_wrong_human",
            )

        if invitation.cat != cat_name:
            return self._deny_cat_invited_guest(
                human=human_name,
                inviting_cat=cat_name,
                reason="MEOW_wrong_cat",
            )

        if claim.inviting_cat != cat_name:
            return self._deny_cat_invited_guest(
                human=human_name,
                inviting_cat=cat_name,
                reason="MEOW_claim_cat_mismatch",
            )

        if not invitation.understood:
            return self._deny_cat_invited_guest(
                human=human_name,
                inviting_cat=cat_name,
                reason="MEOW_not_understood",
            )

        if invitation.used:
            return self._deny_cat_invited_guest(
                human=human_name,
                inviting_cat=cat_name,
                reason="MEOW_already_used",
            )

        if (
            invitation.escort_required
            and escorting_cat is None
        ):
            return self._deny_cat_invited_guest(
                human=human_name,
                inviting_cat=cat_name,
                reason="inviting_cat_not_present",
            )

        event = (
            BouncerCatInvitedGuestAuthorizedEvent(
                human=human_name,
                inviting_cat=cat_name,
                invitation_id=invitation_id,
            )
        )

        self.cat_invited_guest_history.append(
            event
        )

        UniverseLogger.event(
            f"BOUNCER ALLOWS CAT INVITED GUEST: "
            f"{human_name} WITH CAT {cat_name}"
        )

        return event

    def _entity_value(self, entity, key, default=None):
        return getattr(entity, key, default)

    def receive_cat_meow(
        self,
        cat
    ):
        cat_name = self._get_entity_name(
            cat
        )

        knows_meow = (
            self._cat_knows_meow(
                cat
            )
        )

        meow_event = (
            BouncerCatMeowEvent(
                cat=cat_name,
                recognized=knows_meow,
            )
        )

        self.cat_meow_history.append(
            meow_event
        )

        UniverseLogger.event(
            f'CAT MEOWS AT BOUNCER: '
            f'{cat_name}'
        )

        recognition_event = (
            BouncerCatMeowRecognitionEvent(
                cat=cat_name,
                recognized=knows_meow,
            )
        )

        self.cat_meow_history.append(
            recognition_event
        )

        if knows_meow:
            UniverseLogger.event(
                f'BOUNCER RECOGNIZES MEOW: '
                f'{cat_name}'
            )

        else:
            UniverseLogger.event(
                f'BOUNCER HEARS ORDINARY '
                f'CAT SOUND: {cat_name}'
            )

        return recognition_event

    def _cat_knows_meow(self, cat):
        learning = getattr(cat, 'learning', None)
        if learning is None:
            return False
        meow_knowledge = getattr(
            learning,
            'meow_knowledge',
            None,
        )
        return bool(
            meow_knowledge is not None
            and meow_knowledge.learned
            and meow_knowledge.can_speak
        )

    def pet_cat(self, cat, affinity_gain=0.1):
        event = super().pet_cat(cat, affinity_gain=affinity_gain)
        UniverseLogger.event(f"BOUNCER PETS CAT: {getattr(cat, 'name', None)}")
        return event

    def _get_entity_name(self, entity):
        return (
            getattr(entity, 'world_key', None)
            or getattr(entity, 'name', None)
        )

    def _is_cat(self, entity):
        return getattr(entity, 'type', None) == 'cat'
