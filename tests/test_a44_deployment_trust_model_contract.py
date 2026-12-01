"""A44 / 66.51 deployment trust model contracts.

Evidence records are unverified metadata. Neither a reference report
nor an external report establishes production authorization.

All test identities and artifact digests are synthetic.
"""

import hashlib
import importlib
import json

from dataclasses import fields, replace, FrozenInstanceError

import pytest

from core.existence.history_receipt_trust_checkpoint_protected_provisioning_witness_deployment_floor_writer_policy_protected_root import (
    ProtectedDeploymentIdentity,
)


MODULE = (
    "core.existence."
    "history_receipt_trust_deployment_model"
)

DOMAIN = "AdamShell/A44/deployment-trust-model/v1"

EXPECTED_REQUIREMENTS = tuple(
    f"D{number:02d}"
    for number in range(1, 9)
)

PROFILES = (
    "REFERENCE",
    "PRODUCTION_TARGET",
)


def api():
    # Deliberately lazy import: RED collection must remain possible.
    return importlib.import_module(MODULE)


def identity(**changes):

    values = {
        "deployment_id": "deployment-a",
        "configuration_sha256": "a" * 64,
        "provisioning_nonce": b"A" * 32,
    }

    values.update(changes)

    return ProtectedDeploymentIdentity(**values)


def model(profile="REFERENCE", deployment=None):

    m = api()

    return m.DeploymentTrustModel(
        identity=(
            identity()
            if deployment is None
            else deployment
        ),
        profile=getattr(
            m.DeploymentTrustProfile,
            profile,
        ),
    )


def evidence(
    requirement="D01",
    kind="DECLARATION",
    trust_model=None,
):

    m = api()

    if trust_model is None:
        trust_model = model()

    return m.DeploymentTrustEvidence(
        identity=trust_model.identity,
        model_sha256=trust_model.fingerprint(),
        requirement=getattr(
            m.DeploymentTrustRequirement,
            requirement,
        ),
        kind=getattr(
            m.DeploymentTrustEvidenceKind,
            kind,
        ),
        source_id="synthetic-report",
        artifact_sha256="b" * 64,
    )


def assess(items=(), trust_model=None):

    m = api()

    if trust_model is None:
        trust_model = model()

    return m.DeploymentTrustAssessment(
        model=trust_model,
        evidence=items,
    )


def complete_assessment(profile):

    m = api()

    trust_model = model(profile)

    items = tuple(
        evidence(
            requirement=requirement.name,
            kind=kind.name,
            trust_model=trust_model,
        )
        for requirement in m.DeploymentTrustRequirement
        for kind in m.DeploymentTrustEvidenceKind
    )

    return assess(items, trust_model)


def assert_canonical_object(value, expected_fields):

    cls = type(value)

    assert cls.__dataclass_params__.frozen

    assert hasattr(cls, "__slots__")
    assert not hasattr(value, "__dict__")

    assert tuple(
        item.name for item in fields(cls)
    ) == expected_fields

    for name in (
        "to_dict",
        "from_dict",
        "__getitem__",
        "__setitem__",
    ):
        assert not hasattr(value, name)


# GROUP 1: MODEL IDENTITY ? 10 runtime contracts.


def test_01_exact_requirements():

    m = api()

    assert tuple(
        item.value
        for item in m.DeploymentTrustRequirement
    ) == EXPECTED_REQUIREMENTS

    assert model().requirements == tuple(
        m.DeploymentTrustRequirement
    )

    assert tuple(
        item.value
        for item in m.DeploymentTrustProfile
    ) == (
        "reference",
        "production_target",
    )

    assert tuple(
        item.value
        for item in m.DeploymentTrustEvidenceKind
    ) == (
        "declaration",
        "reference_report",
        "external_report",
    )

    assert tuple(
        item.value
        for item in m.DeploymentTrustStatus
    ) == (
        "missing",
        "declared_only",
        "reference_report_unverified",
        "external_report_unverified",
    )


def test_02_canonical_identity_reused():

    deployment = identity()

    trust_model = model(
        deployment=deployment,
    )

    assert trust_model.identity is deployment


def test_03_profile_fingerprints_differ():

    reference = model("REFERENCE")
    production = model("PRODUCTION_TARGET")

    assert (
        reference.fingerprint()
        != production.fingerprint()
    )


def test_04_stable_canonical_fingerprint():

    trust_model = model()

    deployment = trust_model.identity

    independent_payload = (
        DOMAIN,
        deployment.deployment_id,
        deployment.configuration_sha256,
        deployment.provisioning_nonce.hex(),
        "reference",
        EXPECTED_REQUIREMENTS,
    )

    encoded = json.dumps(
        independent_payload,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
        allow_nan=False,
    ).encode("ascii")

    expected = hashlib.sha256(
        encoded
    ).hexdigest()

    assert trust_model.fingerprint() == expected

    assert (
        replace(trust_model).fingerprint()
        == expected
    )


@pytest.mark.parametrize(
    "field,value",
    (
        ("deployment_id", "deployment-b"),
        ("configuration_sha256", "c" * 64),
        ("provisioning_nonce", b"B" * 32),
    ),
)
def test_05_fingerprint_binds_identity(field, value):

    original = model()

    changed = replace(
        original,
        identity=replace(
            original.identity,
            **{field: value},
        ),
    )

    assert (
        changed.fingerprint()
        != original.fingerprint()
    )


def test_06_mapping_identity_rejected():

    with pytest.raises(ValueError):

        replace(
            model(),
            identity={},
        )


def test_07_noncanonical_profile_rejected():

    with pytest.raises(ValueError):

        replace(
            model(),
            profile="reference",
        )


def test_08_model_is_frozen():

    original = model()

    assert_canonical_object(
        original,
        ("identity", "profile"),
    )

    with pytest.raises(FrozenInstanceError):

        original.profile = model(
            "PRODUCTION_TARGET"
        ).profile


# GROUP 2: EMPTY ASSESSMENTS ? 8 runtime contracts.


@pytest.mark.parametrize("profile", PROFILES)
def test_09_empty_requirements_missing(profile):

    m = api()

    assessment = assess(
        trust_model=model(profile),
    )

    assert all(
        assessment.status_for(requirement)
        is m.DeploymentTrustStatus.MISSING
        for requirement in m.DeploymentTrustRequirement
    )


@pytest.mark.parametrize("profile", PROFILES)
def test_10_empty_requirements_unresolved(profile):

    m = api()

    assessment = assess(
        trust_model=model(profile),
    )

    assert (
        assessment.unresolved_requirements
        == tuple(m.DeploymentTrustRequirement)
    )


@pytest.mark.parametrize("profile", PROFILES)
def test_11_empty_assessment_not_approved(profile):

    assessment = assess(
        trust_model=model(profile),
    )

    assert assessment.production_approved is False


@pytest.mark.parametrize("profile", PROFILES)
def test_12_empty_readiness_rejected(profile):

    assessment = assess(
        trust_model=model(profile),
    )

    with pytest.raises(PermissionError):

        assessment.require_production_ready()


# GROUP 3: EVIDENCE CLASSIFICATION ? 7 runtime contracts.


def test_13_declaration_is_not_verification():

    m = api()

    assessment = assess((
        evidence(kind="DECLARATION"),
    ))

    assert (
        assessment.status_for(
            m.DeploymentTrustRequirement.D01
        )
        is m.DeploymentTrustStatus.DECLARED_ONLY
    )


def test_14_reference_report_unverified():

    m = api()

    assessment = assess((
        evidence(kind="REFERENCE_REPORT"),
    ))

    assert (
        assessment.status_for(
            m.DeploymentTrustRequirement.D01
        )
        is m.DeploymentTrustStatus
        .REFERENCE_REPORT_UNVERIFIED
    )


def test_15_external_report_unverified():

    m = api()

    assessment = assess((
        evidence(kind="EXTERNAL_REPORT"),
    ))

    assert (
        assessment.status_for(
            m.DeploymentTrustRequirement.D01
        )
        is m.DeploymentTrustStatus
        .EXTERNAL_REPORT_UNVERIFIED
    )


def test_16_different_categories_retained():

    m = api()

    items = tuple(
        evidence(kind=kind.name)
        for kind in m.DeploymentTrustEvidenceKind
    )

    assessment = assess(items)

    assert len(assessment.evidence) == 3

    assert set(assessment.evidence) == set(items)

    assert (
        assessment.status_for(
            m.DeploymentTrustRequirement.D01
        )
        is m.DeploymentTrustStatus
        .EXTERNAL_REPORT_UNVERIFIED
    )


def test_17_canonical_evidence_ordering():

    m = api()

    items = tuple(
        evidence(kind=kind.name)
        for kind in m.DeploymentTrustEvidenceKind
    )

    first = assess(items)

    second = assess(
        tuple(reversed(items))
    )

    assert first == second

    assert first.evidence == tuple(sorted(
        items,
        key=lambda item: (
            item.requirement.value,
            item.kind.value,
        ),
    ))


def test_18_requirement_evidence_isolated():

    m = api()

    assessment = assess((
        evidence(requirement="D01"),
    ))

    assert (
        assessment.status_for(
            m.DeploymentTrustRequirement.D02
        )
        is m.DeploymentTrustStatus.MISSING
    )


def test_19_report_cannot_close_requirement():

    m = api()

    assessment = assess((
        evidence(kind="EXTERNAL_REPORT"),
    ))

    assert (
        assessment.unresolved_requirements
        == tuple(m.DeploymentTrustRequirement)
    )


# GROUP 4: INVALID EVIDENCE ? 16 runtime contracts.


def test_20_foreign_deployment_rejected():

    original = evidence()

    foreign = replace(
        original,
        identity=identity(
            deployment_id="deployment-b",
        ),
    )

    with pytest.raises(ValueError):

        assess((foreign,))


def test_21_foreign_model_fingerprint_rejected():

    original = evidence()

    foreign = replace(
        original,
        model_sha256="f" * 64,
    )

    with pytest.raises(ValueError):

        assess((foreign,))


def test_22_cross_profile_evidence_rejected():

    reference_evidence = evidence(
        trust_model=model("REFERENCE"),
    )

    with pytest.raises(ValueError):

        assess(
            (reference_evidence,),
            model("PRODUCTION_TARGET"),
        )


def test_23_duplicate_category_rejected():

    original = evidence()

    duplicate = replace(
        original,
        artifact_sha256="c" * 64,
    )

    with pytest.raises(ValueError):

        assess((original, duplicate))


def test_24_mutable_evidence_collection_rejected():

    original = evidence()

    with pytest.raises(ValueError):

        assess([original])


def test_25_mapping_evidence_rejected():

    with pytest.raises(ValueError):

        assess(({},))


def test_26_unknown_requirement_rejected():

    original = evidence()

    with pytest.raises(ValueError):

        replace(
            original,
            requirement="D09",
        )


def test_27_self_declared_verified_kind_rejected():

    original = evidence()

    with pytest.raises(ValueError):

        replace(
            original,
            kind="verified",
        )


@pytest.mark.parametrize(
    "invalid_digest",
    (
        "a" * 63,
        "A" * 64,
        "z" * 64,
    ),
    ids=(
        "wrong_length",
        "uppercase",
        "invalid_characters",
    ),
)
def test_28_invalid_artifact_digest_rejected(
    invalid_digest,
):

    original = evidence()

    with pytest.raises(ValueError):

        replace(
            original,
            artifact_sha256=invalid_digest,
        )


@pytest.mark.parametrize(
    "invalid_source",
    (
        "",
        "source\nforged",
    ),
    ids=(
        "empty",
        "control_character",
    ),
)
def test_29_invalid_source_rejected(invalid_source):

    original = evidence()

    with pytest.raises(ValueError):

        replace(
            original,
            source_id=invalid_source,
        )


def test_30_evidence_is_frozen():

    m = api()

    original = evidence()

    assert_canonical_object(
        original,
        (
            "identity",
            "model_sha256",
            "requirement",
            "kind",
            "source_id",
            "artifact_sha256",
        ),
    )

    with pytest.raises(FrozenInstanceError):

        original.kind = (
            m.DeploymentTrustEvidenceKind
            .EXTERNAL_REPORT
        )


def test_31_assessment_is_frozen():

    assessment = assess((evidence(),))

    assert_canonical_object(
        assessment,
        ("model", "evidence"),
    )

    with pytest.raises(FrozenInstanceError):

        assessment.evidence = ()


def test_32_noncanonical_status_query_rejected():

    assessment = assess()

    with pytest.raises(ValueError):

        assessment.status_for("D01")


# GROUP 5: NO FALSE APPROVAL ? 10 runtime contracts.


@pytest.mark.parametrize("profile", PROFILES)
def test_33_all_evidence_categories_retained(profile):

    assessment = complete_assessment(profile)

    assert len(assessment.evidence) == 24


@pytest.mark.parametrize("profile", PROFILES)
def test_34_all_external_reports_unverified(profile):

    m = api()

    assessment = complete_assessment(profile)

    assert all(
        assessment.status_for(requirement)
        is m.DeploymentTrustStatus
        .EXTERNAL_REPORT_UNVERIFIED
        for requirement in m.DeploymentTrustRequirement
    )


@pytest.mark.parametrize("profile", PROFILES)
def test_35_full_inventory_remains_unresolved(profile):

    m = api()

    assessment = complete_assessment(profile)

    assert (
        assessment.unresolved_requirements
        == tuple(m.DeploymentTrustRequirement)
    )


@pytest.mark.parametrize("profile", PROFILES)
def test_36_full_inventory_not_approved(profile):

    assessment = complete_assessment(profile)

    assert assessment.production_approved is False


@pytest.mark.parametrize("profile", PROFILES)
def test_37_full_inventory_readiness_rejected(profile):

    assessment = complete_assessment(profile)

    with pytest.raises(PermissionError):

        assessment.require_production_ready()
