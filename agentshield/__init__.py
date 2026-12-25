"""Old name for grantdiff, kept so existing commands work from a clone. Not packaged."""
import grantdiff
from grantdiff import *  # noqa: F401,F403
from grantdiff import __version__  # noqa: F401

# Submodules such as agentshield.ledger load from the renamed package.
__path__ = grantdiff.__path__
