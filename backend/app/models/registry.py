"""Import every model module so ``Base.metadata`` knows every table.

Anything that needs the complete schema (the app at startup, Alembic when it
compares models to the database) imports this one module instead of keeping
its own list, so a new model file only has to be added here.
"""

from app.models import assistant as _assistant  # noqa: F401
from app.models import historical as _historical  # noqa: F401
from app.models import library as _library  # noqa: F401
from app.models import outreach as _outreach  # noqa: F401
from app.models import progress as _progress  # noqa: F401
from app.models import project as _project  # noqa: F401
from app.models import security as _security  # noqa: F401
from app.models import team as _team  # noqa: F401
from app.models import workspace as _workspace  # noqa: F401
from app.models import workspace_org as _workspace_org  # noqa: F401
from app.db.bootstrap import AppState as _app_state  # noqa: F401,E402
