from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)


class TissueGroupsDialog(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.setWindowTitle("Tissue groups")
        self.resize(400, 460)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Choose a group or create one:"))
        self.groups = QComboBox()
        layout.addWidget(self.groups)
        self.name = QLineEdit()
        self.name.setPlaceholderText("Group name")
        layout.addWidget(self.name)
        self.tissues = QListWidget()
        for name in window.model.names:
            item = QListWidgetItem(name, self.tissues)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Unchecked)
        layout.addWidget(self.tissues)
        selection = QHBoxLayout()
        for label, checked in (("Select all", True), ("Clear", False)):
            button = QPushButton(label)
            button.clicked.connect(
                lambda _checked=False, value=checked: self.select_all(value)
            )
            selection.addWidget(button)
        layout.addLayout(selection)
        actions = QHBoxLayout()
        self.save_button = QPushButton("Save group")
        self.save_button.setEnabled(not window.project.read_only)
        self.save_button.clicked.connect(self.save_group)
        actions.addWidget(self.save_button)
        self.delete_button = QPushButton("Delete group")
        self.delete_button.clicked.connect(self.delete_group)
        actions.addWidget(self.delete_button)
        layout.addLayout(actions)
        display = QHBoxLayout()
        for label, visible in (("Show selected", True), ("Hide selected", False)):
            button = QPushButton(label)
            button.clicked.connect(
                lambda _checked=False, value=visible: self.show_selected(value)
            )
            display.addWidget(button)
        layout.addLayout(display)
        self.groups.currentIndexChanged.connect(self.load_group)
        self.refresh_groups()

    def selected(self):
        return [
            self.tissues.item(i).text()
            for i in range(self.tissues.count())
            if self.tissues.item(i).checkState() == Qt.Checked
        ]

    def select_all(self, checked):
        for i in range(self.tissues.count()):
            self.tissues.item(i).setCheckState(Qt.Checked if checked else Qt.Unchecked)

    def refresh_groups(self, selected=""):
        self.groups.blockSignals(True)
        self.groups.clear()
        self.groups.addItem("New group", "")
        for name in self.window.project.tissue_groups:
            self.groups.addItem(name, name)
        self.groups.setCurrentIndex(max(0, self.groups.findData(selected)))
        self.groups.blockSignals(False)
        self.load_group()

    def load_group(self, *_):
        name = self.groups.currentData()
        self.name.setText(name)
        members = self.window.project.tissue_groups.get(name, [])
        missing = sorted(set(members) - set(self.window.model.names))
        if missing:
            QMessageBox.warning(
                self,
                "Tissue group",
                "Tissues missing from this model: " + ", ".join(missing),
            )
        for i in range(self.tissues.count()):
            item = self.tissues.item(i)
            item.setCheckState(Qt.Checked if item.text() in members else Qt.Unchecked)
        self.delete_button.setEnabled(bool(name) and not self.window.project.read_only)

    def save_group(self):
        name = self.name.text().strip()
        members = self.selected()
        if not name or not members:
            QMessageBox.warning(
                self, "Tissue group", "Enter a name and select at least one tissue."
            )
            return
        current = self.groups.currentData()
        if name in self.window.project.tissue_groups and name != current:
            QMessageBox.warning(
                self, "Tissue group", "A group with that name already exists."
            )
            return
        missing = set(self.window.project.tissue_groups.get(current, [])) - set(
            self.window.model.names
        )
        if (
            missing
            and QMessageBox.question(
                self,
                "Tissue group",
                "Save without missing tissues: " + ", ".join(sorted(missing)) + "?",
            )
            != QMessageBox.Yes
        ):
            return
        groups = dict(self.window.project.tissue_groups)
        if current and current != name:
            del groups[current]
        groups[name] = members
        if self.save_groups(groups):
            self.refresh_groups(name)

    def delete_group(self):
        name = self.groups.currentData()
        if (
            not name
            or QMessageBox.question(
                self, "Delete tissue group", f"Delete the group '{name}'?"
            )
            != QMessageBox.Yes
        ):
            return
        groups = dict(self.window.project.tissue_groups)
        del groups[name]
        if self.save_groups(groups):
            self.refresh_groups()

    def save_groups(self, groups):
        if self.window.project.read_only:
            QMessageBox.warning(
                self, "Tissue group", "Copy this read-only project to edit groups."
            )
            return False
        project = replace(self.window.project, tissue_groups=groups)
        try:
            project.save()
        except OSError as error:
            QMessageBox.warning(self, "Could not save tissue groups", str(error))
            return False
        self.window.project = project
        if self.window.tissue_display_dialog is not None:
            self.window.tissue_display_dialog.set_groups(groups)
        return True

    def show_selected(self, visible):
        for name in self.selected():
            self.window.display[name][0].setChecked(visible)
