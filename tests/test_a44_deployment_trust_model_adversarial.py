"""Adversarial deployment trust metadata contracts.

These tests exercise canonical object construction and classification
of unverified evidence.

They do not simulate independent infrastructure verification,
arbitrary trusted Python code execution, or a security-domain
boundary.

All identities and report digests are synthetic.
"""

import random

from dataclasses import fields, replace
from enum import Enum
from types import SimpleNamespace

import pytest

from core.existence.history_receipt_trust_checkpoint_protected_provisioning_witness_deployment_floor_writer_policy_protected_root import (
    ProtectedDeploymentIdentity,
)

from core.existence.history_receipt_trust_deployment_model import (
    DeploymentTrustRequirement as R,
    DeploymentTrustProfile as P,
    DeploymentTrustEvidenceKind as K,
    DeploymentTrustStatus as S,
    DeploymentTrustModel as Model,
    DeploymentTrustEvidence as Evidence,
    DeploymentTrustAssessment as Assessment,
)


REQUIREMENTS = tuple(R)

PROFILES = tuple(P)

KINDS = tuple(K)

IMPOSTOR_TYPES = (
    "mapping",
    "duck",
    "subclass",
)


class ForeignIdentity(ProtectedDeploymentIdentity):
    pass


class ForeignModel(Model):
    pass


class ForeignEvidence(Evidence):
    pass


class ForeignTuple(tuple):
    pass


class FakeEnum(Enum):

    REQUIREMENT = "D01"
    PROFILE = "reference"
    EVIDENCE_KIND = "external_report"


def identity(**changes):

    values = {
        "deployment_id": "deployment-a",
        "configuration_sha256": "a" * 64,
        "provisioning_nonce": b"A" * 32,
    }

    values.update(changes)

    return ProtectedDeploymentIdentity(**values)


def model(profile=P.REFERENCE, deployment=None):

    return Model(
        identity=(
            identity()
            if deployment is None
            else deployment
        ),
        profile=profile,
    )


def evidence(
    trust_model=None,
    requirement=R.D01,
    kind=K.DECLARATION,
    **changes,
):

    if trust_model is None:
        trust_model = model()

    values = {
        "identity": trust_model.identity,
        "model_sha256": trust_model.fingerprint(),
        "requirement": requirement,
        "kind": kind,
        "source_id": "synthetic-adversarial-report",
        "artifact_sha256": "b" * 64,
    }

    values.update(changes)

    return Evidence(**values)


def assess(items=(), trust_model=None):

    return Assessment(
        model=(
            model()
            if trust_model is None
            else trust_model
        ),
        evidence=items,
    )


def as_impostor(value, kind, subclass):

    values = {
        field.name: getattr(value, field.name)
        for field in fields(value)
    }

    if kind == "mapping":
        return values

    if kind == "duck":
        return SimpleNamespace(**values)

    if kind == "subclass":
        return subclass(**values)

    raise AssertionError("Unexpected test fixture kind.")


def complete_evidence(trust_model):

    return tuple(
        evidence(
            trust_model,
            requirement,
            kind,
        )
        for requirement in REQUIREMENTS
        for kind in KINDS
    )


def assert_never_approved(assessment):

    assert assessment.production_approved is False

    assert (
        assessment.unresolved_requirements
        == REQUIREMENTS
    )

    with pytest.raises(
        PermissionError,
        match="External deployment trust is not established",
    ):

        assessment.require_production_ready()


@pytest.mark.parametrize(
    "kind",
    IMPOSTOR_TYPES,
)
def test_01_model_rejects_noncanonical_identity(kind):

    foreign = as_impostor(
        identity(),
        kind,
        ForeignIdentity,
    )

    with pytest.raises(
        ValueError,
        match="Canonical deployment identity required",
    ):

        Model(
            identity=foreign,
            profile=P.REFERENCE,
        )


@pytest.mark.parametrize(
    "kind",
    IMPOSTOR_TYPES,
)
def test_02_evidence_rejects_noncanonical_identity(kind):

    original = evidence()

    foreign = as_impostor(
        original.identity,
        kind,
        ForeignIdentity,
    )

    with pytest.raises(
        ValueError,
        match="Canonical evidence identity required",
    ):

        replace(
            original,
            identity=foreign,
        )


@pytest.mark.parametrize(
    "kind",
    IMPOSTOR_TYPES,
)
def test_03_assessment_rejects_noncanonical_model(kind):

    foreign = as_impostor(
        model(),
        kind,
        ForeignModel,
    )

    with pytest.raises(
        ValueError,
        match="Canonical trust model required",
    ):

        Assessment(
            model=foreign,
            evidence=(),
        )


@pytest.mark.parametrize(
    "kind",
    IMPOSTOR_TYPES,
)
def test_04_assessment_rejects_noncanonical_evidence(kind):

    foreign = as_impostor(
        evidence(),
        kind,
        ForeignEvidence,
    )

    with pytest.raises(
        ValueError,
        match="Canonical evidence objects required",
    ):

        assess((foreign,))


def test_05_tuple_subclass_is_not_canonical_tuple():

    collection = ForeignTuple((evidence(),))

    assert isinstance(collection, tuple)
    assert type(collection) is not tuple

    with pytest.raises(
        ValueError,
        match="Immutable evidence tuple required",
    ):

        assess(collection)


@pytest.mark.parametrize(
    "field,value",
    (
        ("deployment_id", "deployment-b"),
        ("configuration_sha256", "c" * 64),
        ("provisioning_nonce", b"B" * 32),
    ),
    ids=(
        "deployment_id",
        "configuration_digest",
        "provisioning_nonce",
    ),
)
def test_06_identity_binding_cannot_be_replaced(field, value):

    trusted_model = model()

    original = evidence(trusted_model)

    foreign_identity = replace(
        trusted_model.identity,
        **{field: value},
    )

    foreign = replace(
        original,
        identity=foreign_identity,
    )

    assert (
        foreign.model_sha256
        == trusted_model.fingerprint()
    )

    assert foreign.identity != trusted_model.identity

    with pytest.raises(
        ValueError,
        match="Foreign deployment evidence",
    ):

        assess(
            (foreign,),
            trusted_model,
        )


@pytest.mark.parametrize(
    "origin,destination",
    (
        (P.REFERENCE, P.PRODUCTION_TARGET),
        (P.PRODUCTION_TARGET, P.REFERENCE),
    ),
    ids=(
        "reference_to_production",
        "production_to_reference",
    ),
)
def test_07_cross_profile_binding_rejected(origin, destination):

    deployment = identity()

    origin_model = model(origin, deployment)

    destination_model = model(
        destination,
        deployment,
    )

    assert origin_model.identity is destination_model.identity

    assert (
        origin_model.fingerprint()
        != destination_model.fingerprint()
    )

    for kind in KINDS:

        original = evidence(
            origin_model,
            kind=kind,
        )

        with pytest.raises(
            ValueError,
            match="Foreign trust model evidence",
        ):

            assess(
                (original,),
                destination_model,
            )


@pytest.mark.parametrize(
    "field",
    (
        "model_sha256",
        "artifact_sha256",
    ),
)
@pytest.mark.parametrize(
    "invalid",
    (
        b"a" * 64,
        None,
        True,
        "A" * 64,
        "a" * 63,
        "a" * 64 + "\n",
        "g" * 64,
    ),
    ids=(
        "bytes",
        "none",
        "boolean",
        "uppercase",
        "short",
        "trailing_newline",
        "nonhex",
    ),
)
def test_08_digest_metadata_requires_canonical_form(field, invalid):

    with pytest.raises(
        ValueError,
        match="Expected canonical lowercase SHA256",
    ):

        replace(
            evidence(),
            **{field: invalid},
        )


@pytest.mark.parametrize(
    "invalid",
    (
        "",
        " source",
        "source ",
        "source\nforged",
        "sourc\u00e9",
        "a" * 129,
        b"source",
    ),
    ids=(
        "empty",
        "leading_space",
        "trailing_space",
        "newline",
        "nonascii",
        "overlong",
        "bytes",
    ),
)
def test_09_invalid_source_metadata_rejected(invalid):

    with pytest.raises(
        ValueError,
        match="Expected canonical evidence source identity",
    ):

        replace(
            evidence(),
            source_id=invalid,
        )


@pytest.mark.parametrize(
    "source",
    (
        "a",
        "a" * 128,
    ),
    ids=(
        "minimum_length",
        "maximum_length",
    ),
)
def test_10_source_length_boundaries(source):

    record = replace(
        evidence(),
        source_id=source,
    )

    assessment = assess((record,))

    assert record.source_id == source

    assert (
        assessment.status_for(R.D01)
        is S.DECLARED_ONLY
    )

    assert_never_approved(assessment)


@pytest.mark.parametrize(
    "kind",
    KINDS,
    ids=tuple(item.name for item in KINDS),
)
def test_11_duplicate_category_cannot_replace_record(kind):

    original = evidence(kind=kind)

    variants = (
        original,
        replace(
            original,
            source_id="different-source",
        ),
        replace(
            original,
            artifact_sha256="c" * 64,
        ),
        replace(
            original,
            source_id="different-source",
            artifact_sha256="d" * 64,
        ),
    )

    for duplicate in variants:

        with pytest.raises(
            ValueError,
            match="Duplicate evidence category",
        ):

            assess((original, duplicate))

        with pytest.raises(
            ValueError,
            match="Duplicate evidence category",
        ):

            assess((duplicate, original))


@pytest.mark.parametrize(
    "profile",
    PROFILES,
    ids=tuple(item.name for item in PROFILES),
)
@pytest.mark.parametrize(
    "requirement",
    REQUIREMENTS,
    ids=tuple(item.name for item in REQUIREMENTS),
)
def test_12_exhaustive_category_combinations(profile, requirement):

    trust_model = model(profile)

    expected_statuses = (
        S.MISSING,
        S.DECLARED_ONLY,
        S.REFERENCE_REPORT_UNVERIFIED,
        S.REFERENCE_REPORT_UNVERIFIED,
        S.EXTERNAL_REPORT_UNVERIFIED,
        S.EXTERNAL_REPORT_UNVERIFIED,
        S.EXTERNAL_REPORT_UNVERIFIED,
        S.EXTERNAL_REPORT_UNVERIFIED,
    )

    assert KINDS == (
        K.DECLARATION,
        K.REFERENCE_REPORT,
        K.EXTERNAL_REPORT,
    )

    for mask, expected in enumerate(expected_statuses):

        items = tuple(
            evidence(
                trust_model,
                requirement,
                kind,
            )
            for index, kind in enumerate(KINDS)
            if mask & (1 << index)
        )

        assessment = assess(
            items,
            trust_model,
        )

        assert (
            assessment.status_for(requirement)
            is expected
        )

        assert all(
            assessment.status_for(other)
            is S.MISSING
            for other in REQUIREMENTS
            if other is not requirement
        )

        assert_never_approved(assessment)


@pytest.mark.parametrize(
    "profile",
    PROFILES,
    ids=tuple(item.name for item in PROFILES),
)
def test_13_complete_evidence_order_is_deterministic(profile):

    trust_model = model(profile)

    original = complete_evidence(trust_model)

    expected = assess(
        original,
        trust_model,
    )

    assert len(expected.evidence) == 24

    assert len(set(expected.evidence)) == 24

    assert_never_approved(expected)

    generator = random.Random(6651)

    for _ in range(32):

        shuffled = list(original)

        generator.shuffle(shuffled)

        actual = assess(
            tuple(shuffled),
            trust_model,
        )

        assert actual == expected

        assert actual.evidence == expected.evidence

        assert hash(actual) == hash(expected)

        assert actual.model is trust_model

        assert_never_approved(actual)


@pytest.mark.parametrize(
    "profile",
    PROFILES,
    ids=tuple(item.name for item in PROFILES),
)
def test_14_production_approval_is_not_input_state(profile):

    trust_model = model(profile)

    items = complete_evidence(trust_model)

    assessment = assess(
        items,
        trust_model,
    )

    assert tuple(
        field.name for field in fields(Assessment)
    ) == ("model", "evidence")

    with pytest.raises(TypeError):

        Assessment(
            model=trust_model,
            evidence=items,
            production_approved=True,
        )

    with pytest.raises(TypeError):

        replace(
            assessment,
            production_approved=True,
        )

    with pytest.raises(TypeError):

        Assessment(
            model=trust_model,
            evidence=items,
            unresolved_requirements=(),
        )

    with pytest.raises(TypeError):

        replace(
            assessment,
            unresolved_requirements=(),
        )

    assert_never_approved(assessment)


@pytest.mark.parametrize(
    "profile",
    PROFILES,
    ids=tuple(item.name for item in PROFILES),
)
def test_15_claimed_artifact_reuse_cannot_grant_trust(profile):

    trust_model = model(profile)

    items = tuple(
        evidence(
            trust_model,
            requirement,
            K.EXTERNAL_REPORT,
            source_id="claimed-independent-verifier",
            artifact_sha256="0" * 64,
        )
        for requirement in REQUIREMENTS
    )

    assessment = assess(
        items,
        trust_model,
    )

    assert len(assessment.evidence) == 8

    assert len({
        item.artifact_sha256
        for item in assessment.evidence
    }) == 1

    assert all(
        assessment.status_for(requirement)
        is S.EXTERNAL_REPORT_UNVERIFIED
        for requirement in REQUIREMENTS
    )

    assert_never_approved(assessment)


def test_16_enum_impostors_do_not_supply_canonical_identity():

    trust_model = model()

    original = evidence()

    assessment = assess(
        (original,),
        trust_model,
    )

    for invalid in (
        FakeEnum.PROFILE,
        "reference",
        True,
    ):

        with pytest.raises(ValueError):

            replace(
                trust_model,
                profile=invalid,
            )

    for invalid in (
        FakeEnum.REQUIREMENT,
        "D01",
        1,
    ):

        with pytest.raises(ValueError):

            replace(
                original,
                requirement=invalid,
            )

        with pytest.raises(ValueError):

            assessment.status_for(invalid)

    for invalid in (
        FakeEnum.EVIDENCE_KIND,
        "external_report",
        "verified",
        True,
    ):

        with pytest.raises(ValueError):

            replace(
                original,
                kind=invalid,
            )

    assert_never_approved(assessment)
