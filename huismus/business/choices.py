# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The closed lists that Settings stores a value of: the legal form, and
what the feedback card last sent. Here, beside the model, so the model
needs nothing from the modules that use them (core.profile and
core.feedback, which sends over the internet). Never rename a stored value."""

from django.utils.translation import gettext_lazy as _

# Rechtsvorm: the one axis that is stored (Settings.legal_entity, #302),
# because no setting or data says it. Empty: not chosen.
SOLE_PROPRIETOR = "eenmanszaak"
PARTNERSHIP = "vof"
PRIVATE_COMPANY = "bv"
FOUNDATION = "stichting"
ASSOCIATION = "vereniging"
OTHER_FORM = "anders"
LEGAL_ENTITY_CHOICES = [
    (SOLE_PROPRIETOR, _("Eenmanszaak")),
    (PARTNERSHIP, _("Vof")),
    (PRIVATE_COMPANY, _("Bv")),
    (FOUNDATION, _("Stichting")),
    (ASSOCIATION, _("Vereniging")),
    (OTHER_FORM, _("Anders")),
]


# (key stored in Settings, option text on the form, label in the app). The
# card asked this until #302; what was sent last stays in
# Settings.feedback_organisation, only for the legal form suggestion
# (business.legal_entity).
ORGANISATIONS = (
    ("kor", "Eenmanszaak of vof met KOR", _("Eenmanszaak of vof met KOR")),
    ("btw", "Eenmanszaak of vof met btw", _("Eenmanszaak of vof met btw")),
    ("bv", "Bv of holding", _("Bv of holding")),
    ("stichting", "Stichting", _("Stichting")),
    ("vereniging", "Vereniging", _("Vereniging")),
    ("anders", "Anders", _("Anders")),
)

# Settings.feedback_status. Not asked yet: the done page of the step-by-step
# start asks; skipped or sent: it doesn't ask again.
NOT_ASKED = ""
SKIPPED = "skipped"
SENT = "sent"
STATUS_CHOICES = [(NOT_ASKED, "not asked"), (SKIPPED, "skipped"), (SENT, "sent")]

ORGANISATION_CHOICES = [(key, label) for key, _text, label in ORGANISATIONS]
