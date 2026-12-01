"""Explicit deployment trust metadata and conservative assessment.

This module describes deployment requirements without establishing
the external trust properties that those requirements demand.

Evidence records are unverified metadata. Source identities and
artifact digests do not authenticate the evidence or its origin.

Neither a complete evidence inventory nor a production-target
profile authorizes production deployment.

No external verifier, artifact authentication, freshness checking,
protected key custody, infrastructure validation or production
execution gate is implemented here.

Frozen Python objects are programming invariants, not independent
security-domain boundaries.
"""

import hashlib
import json
import re

from dataclasses import dataclass
from enum import Enum

from .history_receipt_trust_checkpoint_protected_provisioning_witness_deployment_floor_writer_policy_protected_root import (
    ProtectedDeploymentIdentity,
)


__all__ = (
    "DeploymentTrustRequirement",
    "DeploymentTrustProfile",
    "DeploymentTrustEvidenceKind",
    "DeploymentTrustStatus",
    "DeploymentTrustModel",
    "DeploymentTrustEvidence",
    "DeploymentTrustAssessment",
)


class DeploymentTrustRequirement(Enum):
    """Fixed deployment trust requirements."""

    D01 = "D01"  # Independent enrollment provenance.
    D02 = "D02"  # Authenticated authorized client principal.
    D03 = "D03"  # Authenticated transport.
    D04 = "D04"  # Executable and launch provenance.
    D05 = "D05"  # OS isolation and signing key protection.
    D06 = "D06"  # Independent rollback-resistant storage.
    D07 = "D07"  # Physical persistence durability.
    D08 = "D08"  # Remote execution and linearizability.


class DeploymentTrustProfile(Enum):
    """Deployment intent, not security approval."""

    REFERENCE = "reference"
    PRODUCTION_TARGET = "production_target"


class DeploymentTrustEvidenceKind(Enum):
    """Declared evidence categories; none implies verification."""

    DECLARATION = "declaration"
    REFERENCE_REPORT = "reference_report"
    EXTERNAL_REPORT = "external_report"


class DeploymentTrustStatus(Enum):
    """Evidence availability classification, never verification."""

    MISSING = "missing"

    DECLARED_ONLY = "declared_only"

    REFERENCE_REPORT_UNVERIFIED = (
        "reference_report_unverified"
    )

    EXTERNAL_REPORT_UNVERIFIED = (
        "external_report_unverified"
    )


_REQUIREMENTS = tuple(DeploymentTrustRequirement)

_MODEL_DOMAIN = (
    "AdamShell/A44/deployment-trust-model/v1"
)


def _require_digest(value):

    if (
        type(value) is not str
        or re.fullmatch(
            r"[0-9a-f]{64}",
            value,
        ) is None
    ):

        raise ValueError(
            "Expected canonical lowercase SHA256."
        )


def _require_source_id(value):

    if (
        type(value) is not str
        or re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}",
            value,
        ) is None
    ):

        raise ValueError(
            "Expected canonical evidence source identity."
        )


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class DeploymentTrustModel:
    """Immutable deployment identity and trust profile."""

    identity: ProtectedDeploymentIdentity

    profile: DeploymentTrustProfile

    def __post_init__(self):

        if (
            type(self.identity)
            is not ProtectedDeploymentIdentity
        ):

            raise ValueError(
                "Canonical deployment identity required."
            )

        if (
            type(self.profile)
            is not DeploymentTrustProfile
        ):

            raise ValueError(
                "Canonical deployment profile required."
            )

    @property
    def requirements(
        self,
    ) -> tuple[DeploymentTrustRequirement, ...]:

        return _REQUIREMENTS

    def fingerprint(self) -> str:
        """Commit to the exact identity, profile and requirements."""

        identity = self.identity

        # Serialization is restricted to the commitment boundary.
        payload = (
            _MODEL_DOMAIN,
            identity.deployment_id,
            identity.configuration_sha256,
            identity.provisioning_nonce.hex(),
            self.profile.value,
            tuple(
                item.value
                for item in self.requirements
            ),
        )

        encoded = json.dumps(
            payload,
            ensure_ascii=True,
            separators=(",", ":"),
            sort_keys=True,
            allow_nan=False,
        ).encode("ascii")

        return hashlib.sha256(encoded).hexdigest()


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class DeploymentTrustEvidence:
    """Unverified evidence metadata bound to one trust model.

    The artifact digest is a declared reference, not proof that
    the artifact exists or has been authenticated.

    Source identity is metadata, not authenticated identity.
    """

    identity: ProtectedDeploymentIdentity

    model_sha256: str

    requirement: DeploymentTrustRequirement

    kind: DeploymentTrustEvidenceKind

    source_id: str

    artifact_sha256: str

    def __post_init__(self):

        if (
            type(self.identity)
            is not ProtectedDeploymentIdentity
        ):

            raise ValueError(
                "Canonical evidence identity required."
            )

        _require_digest(self.model_sha256)

        _require_digest(self.artifact_sha256)

        _require_source_id(self.source_id)

        if (
            type(self.requirement)
            is not DeploymentTrustRequirement
        ):

            raise ValueError(
                "Canonical requirement required."
            )

        if (
            type(self.kind)
            is not DeploymentTrustEvidenceKind
        ):

            raise ValueError(
                "Canonical evidence kind required."
            )


@dataclass(
    frozen=True,
    slots=True,
    kw_only=True,
)
class DeploymentTrustAssessment:
    """Immutable conservative classification of evidence metadata.

    Every evidence record must belong to the same deployment
    identity and exact trust model fingerprint.

    All requirements remain unresolved because this reference
    model has no trusted external verifier.
    """

    model: DeploymentTrustModel

    evidence: tuple[DeploymentTrustEvidence, ...]

    def __post_init__(self):

        if (
            type(self.model)
            is not DeploymentTrustModel
        ):

            raise ValueError(
                "Canonical trust model required."
            )

        if type(self.evidence) is not tuple:

            raise ValueError(
                "Immutable evidence tuple required."
            )

        if any(
            type(item) is not DeploymentTrustEvidence
            for item in self.evidence
        ):

            raise ValueError(
                "Canonical evidence objects required."
            )

        fingerprint = self.model.fingerprint()

        seen = set()

        for item in self.evidence:

            if item.identity != self.model.identity:

                raise ValueError(
                    "Foreign deployment evidence."
                )

            if item.model_sha256 != fingerprint:

                raise ValueError(
                    "Foreign trust model evidence."
                )

            category = (
                item.requirement,
                item.kind,
            )

            if category in seen:

                raise ValueError(
                    "Duplicate evidence category."
                )

            seen.add(category)

        ordered = tuple(sorted(
            self.evidence,
            key=lambda item: (
                item.requirement.value,
                item.kind.value,
            ),
        ))

        object.__setattr__(
            self,
            "evidence",
            ordered,
        )

    def status_for(
        self,
        requirement: DeploymentTrustRequirement,
    ) -> DeploymentTrustStatus:
        """Classify supplied metadata, not verified security."""

        if (
            type(requirement)
            is not DeploymentTrustRequirement
        ):

            raise ValueError(
                "Canonical requirement required."
            )

        kinds = frozenset(
            item.kind
            for item in self.evidence
            if item.requirement is requirement
        )

        if (
            DeploymentTrustEvidenceKind.EXTERNAL_REPORT
            in kinds
        ):

            return (
                DeploymentTrustStatus
                .EXTERNAL_REPORT_UNVERIFIED
            )

        if (
            DeploymentTrustEvidenceKind.REFERENCE_REPORT
            in kinds
        ):

            return (
                DeploymentTrustStatus
                .REFERENCE_REPORT_UNVERIFIED
            )

        if (
            DeploymentTrustEvidenceKind.DECLARATION
            in kinds
        ):

            return DeploymentTrustStatus.DECLARED_ONLY

        return DeploymentTrustStatus.MISSING

    @property
    def unresolved_requirements(
        self,
    ) -> tuple[DeploymentTrustRequirement, ...]:
        """Evidence metadata cannot close external requirements."""

        return self.model.requirements

    @property
    def production_approved(self) -> bool:
        """Production approval is outside this model's capability."""

        return False

    def require_production_ready(self) -> None:
        """Fail closed: no trusted external verifier exists."""

        raise PermissionError(
            "External deployment trust is not established."
        )
