"""Canonical domain enumerations for ConnectedOps."""

from __future__ import annotations

from enum import StrEnum


class AssetType(StrEnum):
    """Canonical asset node types defined in PRD DO-03."""

    BUSINESS_SERVICE = "BusinessService"
    APPLICATION = "Application"
    DATA_PRODUCT = "DataProduct"
    DATASET = "Dataset"
    PIPELINE = "Pipeline"
    WORKLOAD = "Workload"
    PLATFORM = "Platform"
    CLOUD_RESOURCE = "CloudResource"


class RelationshipType(StrEnum):
    """Canonical directed edge types defined in PRD DO-03."""

    SUPPORTS = "supports"
    USES = "uses"
    CONTAINS = "contains"
    FEEDS = "feeds"
    EXECUTES_AS = "executes_as"
    RUNS_ON = "runs_on"
    COMPOSED_OF = "composed_of"
    OWNED_BY = "owned_by"


class Criticality(StrEnum):
    """Business/operational criticality tier."""

    TIER_1 = "TIER_1"
    TIER_2 = "TIER_2"
    TIER_3 = "TIER_3"
    UNKNOWN = "UNKNOWN"


class TraversalDirection(StrEnum):
    """Graph traversal direction."""

    UPSTREAM = "UPSTREAM"
    DOWNSTREAM = "DOWNSTREAM"


class EvidenceStatus(StrEnum):
    """Completeness state of gathered evidence."""

    COMPLETE = "COMPLETE"
    DEGRADED = "DEGRADED"


class SignalType(StrEnum):
    """Normalized operational signal classifications."""

    PIPELINE_EXECUTION = "PipelineExecution"
    ALERT = "Alert"
    EVENT = "Event"
    LOG_EVIDENCE = "LogEvidence"
    CHANGE = "Change"
    INCIDENT = "Incident"
    DATA_QUALITY_RESULT = "DataQualityResult"


class Role(StrEnum):
    """RBAC roles governing L0-L3 platform access and approvals."""

    DATAOPS_ENGINEER = "DataOpsEngineer"
    OPERATIONS_LEAD = "OperationsLead"
    CHANGE_APPROVER = "ChangeApprover"
    VIEWER = "Viewer"


class KnowledgeQualityIssueType(StrEnum):
    """Measurable knowledge-graph quality defect categories (PRD DO-03 AC7)."""

    MISSING_OWNER = "MISSING_OWNER"
    MISSING_CRITICALITY = "MISSING_CRITICALITY"
    UNRESOLVED_ENTITY = "UNRESOLVED_ENTITY"
    AMBIGUOUS_NAME = "AMBIGUOUS_NAME"
    DANGLING_EDGE = "DANGLING_EDGE"
    INVALID_RELATIONSHIP = "INVALID_RELATIONSHIP"
