"""Imports every module's models so SQLAlchemy metadata knows all tables."""

from app.modules.ai import models as ai_models  # noqa: F401
from app.modules.audit import models as audit_models  # noqa: F401
from app.modules.cases import models as cases_models  # noqa: F401
from app.modules.identity import models as identity_models  # noqa: F401
from app.modules.integrations import models as integrations_models  # noqa: F401
from app.modules.review import models as review_models  # noqa: F401
from app.modules.rules import models as rules_models  # noqa: F401
