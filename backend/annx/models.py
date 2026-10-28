"""Registry of every Annx table (all prefixed annx_, all carrying tenant_id).

They share the LifeAnnx declarative base so foreign keys to the reused core tables (tenants, users) resolve.
The schema itself is created only by the Annx Alembic migrations, never by LifeAnnx's create_all.
"""

from annx.ai.models import AIOutput  # noqa: F401
from annx.auth.models import LoginSession, PasswordHistory, PasswordReset, SsoRequest, UserAuth  # noqa: F401
from annx.organization.models import (  # noqa: F401
    BusinessUnit,
    PartnerProfile,
    PartnerType,
    Role,
    RoleAction,
    UserProfile,
    UserRole,
)
from annx.platform.access import BusinessAccess  # noqa: F401
from annx.platform.life import LifeCaseOrigin, LifeProduct  # noqa: F401
from annx.products.models import (  # noqa: F401
    DistributorProfile,
    ProductProfile,
    ProfileLink,
    ProfileMessage,
    StatusHistory,
)
from annx.review.models import Notification, ReviewDecision  # noqa: F401
from annx.shelf.models import ProductActivation, Restriction, ShelfSetting  # noqa: F401
from annx.suitability.models import ConfigHistory, Question, QuestionGroup, ReviewStop  # noqa: F401
from annx.transactions.models import SubmissionAttempt, Transaction, TxEvent, UserSetting  # noqa: F401
from annx.transmission.models import InboundFile, OutboundFile, Reject  # noqa: F401
from annx.validation.models import Attachment, Document, ValidationRun  # noqa: F401
