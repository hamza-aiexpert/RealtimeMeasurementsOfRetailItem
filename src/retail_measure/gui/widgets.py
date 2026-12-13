"""Widgets that need Python. Their looks are defined in kv/components.kv."""

from __future__ import annotations

from kivy.app import App
from kivy.properties import ListProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.modalview import ModalView

from .illustrations import Illustration

__all__ = ["Illustration", "PhoneDialog", "ResultList", "ResultRow"]


class ResultRow(BoxLayout):
    name_text = StringProperty()
    value_text = StringProperty()


class ResultList(BoxLayout):
    rows = ListProperty()

    def on_rows(self, _widget, rows) -> None:
        # Reuse the rows, because this runs on every video frame.
        while len(self.children) > len(rows):
            self.remove_widget(self.children[0])
        while len(self.children) < len(rows):
            self.add_widget(ResultRow())
        for row, (name, value) in zip(reversed(self.children), rows, strict=True):
            row.name_text, row.value_text = name, value


class PhoneDialog(ModalView):
    address = StringProperty()

    def connect(self, address: str) -> None:
        if address.strip():
            self.dismiss()
            App.get_running_app().use_phone(address)
