"""Assessment compute for vongole.

Extends lynguine's engine with a verified component registry (CIP-0007).
Admission API and seed registrations land in follow-on tasks; this skeleton
exposes the inheritance surface only.
"""

from __future__ import annotations

import lynguine.assess.compute


class Compute(lynguine.assess.compute.Compute):
    """Verified-registry compute engine.

    Today this class is a thin subclass of ``lynguine.assess.compute.Compute``.
    Registered assessment components, evidence metadata, and restricted-mode
    harness behaviour are added by later CIP-0007 phases.
    """

    # Intentionally empty until register_component / seed migration land.
