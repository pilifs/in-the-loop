"""Qualifiers available to the project review composer."""
from project_consumer import QUALIFIER as CONSUMER
from project_first_evidence import QUALIFIER as FIRST_EVIDENCE
from project_frame_transfer import QUALIFIER as FRAME
from project_permission_history import QUALIFIER as HISTORY
from project_selector_domain import QUALIFIER as SELECTORS
from qualifier_registry import registry

QUALIFIERS = registry(CONSUMER, FRAME, HISTORY, FIRST_EVIDENCE, SELECTORS)
