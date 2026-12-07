# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Proef 6f: de app zelf toont alleen hoe het ging; het werk zit in de tests."""

import toga


class Proef(toga.App):
    def startup(self):
        from proefpdf.maak import make_all

        try:
            text = "\n".join(make_all())
        except Exception as error:  # noqa: BLE001 - een proef laat de fout zien
            text = f"Mislukt: {error!r}"
        self.main_window = toga.MainWindow()
        self.main_window.content = toga.MultilineTextInput(value=text, readonly=True)
        self.main_window.show()


def main():
    return Proef()
