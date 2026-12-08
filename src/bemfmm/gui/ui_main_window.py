# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'main_window.ui'
##
## Created by: Qt User Interface Compiler version 6.11.1
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QAction, QActionGroup, QBrush, QColor,
    QConicalGradient, QCursor, QFont, QFontDatabase,
    QGradient, QIcon, QImage, QKeySequence,
    QLinearGradient, QPainter, QPalette, QPixmap,
    QRadialGradient, QTransform)
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox,
    QDoubleSpinBox, QFormLayout, QFrame, QGridLayout,
    QGroupBox, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
    QMenu, QMenuBar, QPlainTextEdit, QProgressBar,
    QPushButton, QScrollArea, QSizePolicy, QSlider,
    QSpacerItem, QSpinBox, QSplitter, QStackedWidget,
    QStatusBar, QTabWidget, QTableWidget, QTableWidgetItem,
    QToolBar, QVBoxLayout, QWidget)

from bemfmm.gui.widgets import SciSpinBox

class Ui_MainWindow(object):
    def setupUi(self, MainWindow):
        if not MainWindow.objectName():
            MainWindow.setObjectName(u"MainWindow")
        MainWindow.resize(1440, 900)
        self.actionNewSetup = QAction(MainWindow)
        self.actionNewSetup.setObjectName(u"actionNewSetup")
        self.actionOpenSetup = QAction(MainWindow)
        self.actionOpenSetup.setObjectName(u"actionOpenSetup")
        self.actionSaveSetup = QAction(MainWindow)
        self.actionSaveSetup.setObjectName(u"actionSaveSetup")
        self.actionSaveSetupAs = QAction(MainWindow)
        self.actionSaveSetupAs.setObjectName(u"actionSaveSetupAs")
        self.actionOpenProject = QAction(MainWindow)
        self.actionOpenProject.setObjectName(u"actionOpenProject")
        self.actionNewProject = QAction(MainWindow)
        self.actionNewProject.setObjectName(u"actionNewProject")
        self.actionCopyProject = QAction(MainWindow)
        self.actionCopyProject.setObjectName(u"actionCopyProject")
        self.actionOpenIndex = QAction(MainWindow)
        self.actionOpenIndex.setObjectName(u"actionOpenIndex")
        self.actionSaveIndexAs = QAction(MainWindow)
        self.actionSaveIndexAs.setObjectName(u"actionSaveIndexAs")
        self.actionOpenResult = QAction(MainWindow)
        self.actionOpenResult.setObjectName(u"actionOpenResult")
        self.actionExportFields = QAction(MainWindow)
        self.actionExportFields.setObjectName(u"actionExportFields")
        self.actionExportFields.setEnabled(False)
        self.actionSaveImage = QAction(MainWindow)
        self.actionSaveImage.setObjectName(u"actionSaveImage")
        self.actionExportMatlab = QAction(MainWindow)
        self.actionExportMatlab.setObjectName(u"actionExportMatlab")
        self.actionQuit = QAction(MainWindow)
        self.actionQuit.setObjectName(u"actionQuit")
        self.actionUndo = QAction(MainWindow)
        self.actionUndo.setObjectName(u"actionUndo")
        self.actionRedo = QAction(MainWindow)
        self.actionRedo.setObjectName(u"actionRedo")
        self.actionSettings = QAction(MainWindow)
        self.actionSettings.setObjectName(u"actionSettings")
        self.actionViewTop = QAction(MainWindow)
        self.actionViewTop.setObjectName(u"actionViewTop")
        self.actionViewBottom = QAction(MainWindow)
        self.actionViewBottom.setObjectName(u"actionViewBottom")
        self.actionViewFront = QAction(MainWindow)
        self.actionViewFront.setObjectName(u"actionViewFront")
        self.actionViewBack = QAction(MainWindow)
        self.actionViewBack.setObjectName(u"actionViewBack")
        self.actionViewLeft = QAction(MainWindow)
        self.actionViewLeft.setObjectName(u"actionViewLeft")
        self.actionViewRight = QAction(MainWindow)
        self.actionViewRight.setObjectName(u"actionViewRight")
        self.actionResetView = QAction(MainWindow)
        self.actionResetView.setObjectName(u"actionResetView")
        self.actionSetCameraView = QAction(MainWindow)
        self.actionSetCameraView.setObjectName(u"actionSetCameraView")
        self.actionShowCameraReadout = QAction(MainWindow)
        self.actionShowCameraReadout.setObjectName(u"actionShowCameraReadout")
        self.actionShowCameraReadout.setCheckable(True)
        self.actionNormalOrientation = QAction(MainWindow)
        self.actionNormalOrientation.setObjectName(u"actionNormalOrientation")
        self.actionNormalOrientation.setCheckable(True)
        self.actionTriangleEdges = QAction(MainWindow)
        self.actionTriangleEdges.setObjectName(u"actionTriangleEdges")
        self.actionTriangleEdges.setCheckable(True)
        self.actionRun = QAction(MainWindow)
        self.actionRun.setObjectName(u"actionRun")
        self.actionSphere = QAction(MainWindow)
        self.actionSphere.setObjectName(u"actionSphere")
        self.actionDipole = QAction(MainWindow)
        self.actionDipole.setObjectName(u"actionDipole")
        self.actionViewerHelp = QAction(MainWindow)
        self.actionViewerHelp.setObjectName(u"actionViewerHelp")
        self.actionAbout = QAction(MainWindow)
        self.actionAbout.setObjectName(u"actionAbout")
        self.modeActions = QActionGroup(MainWindow)
        self.modeActions.setObjectName(u"modeActions")
        self.actionModeTMS = QAction(self.modeActions)
        self.actionModeTMS.setObjectName(u"actionModeTMS")
        self.actionModeTMS.setCheckable(True)
        self.actionModeTMS.setChecked(True)
        self.actionModeTDCS = QAction(self.modeActions)
        self.actionModeTDCS.setObjectName(u"actionModeTDCS")
        self.actionModeTDCS.setCheckable(True)
        self.centralwidget = QWidget(MainWindow)
        self.centralwidget.setObjectName(u"centralwidget")
        self.centralLayout = QHBoxLayout(self.centralwidget)
        self.centralLayout.setObjectName(u"centralLayout")
        self.centralLayout.setContentsMargins(0, 0, 0, 0)
        self.splitter = QSplitter(self.centralwidget)
        self.splitter.setObjectName(u"splitter")
        self.splitter.setOrientation(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.sideTabs = QTabWidget(self.splitter)
        self.sideTabs.setObjectName(u"sideTabs")
        self.sideTabs.setMinimumSize(QSize(400, 0))
        self.sideTabs.setMaximumSize(QSize(560, 16777215))
        self.sideTabs.setDocumentMode(True)
        self.modelTab = QWidget()
        self.modelTab.setObjectName(u"modelTab")
        self.modelLayout = QVBoxLayout(self.modelTab)
        self.modelLayout.setObjectName(u"modelLayout")
        self.projectGroup = QGroupBox(self.modelTab)
        self.projectGroup.setObjectName(u"projectGroup")
        self.projectLayout = QVBoxLayout(self.projectGroup)
        self.projectLayout.setObjectName(u"projectLayout")
        self.projectName = QLabel(self.projectGroup)
        self.projectName.setObjectName(u"projectName")
        self.projectName.setWordWrap(True)
        self.projectName.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        self.projectLayout.addWidget(self.projectName)

        self.projectSetupRow = QHBoxLayout()
        self.projectSetupRow.setObjectName(u"projectSetupRow")
        self.projectSetupLabel = QLabel(self.projectGroup)
        self.projectSetupLabel.setObjectName(u"projectSetupLabel")

        self.projectSetupRow.addWidget(self.projectSetupLabel)

        self.projectSetups = QComboBox(self.projectGroup)
        self.projectSetups.setObjectName(u"projectSetups")
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.projectSetups.sizePolicy().hasHeightForWidth())
        self.projectSetups.setSizePolicy(sizePolicy)

        self.projectSetupRow.addWidget(self.projectSetups)

        self.openProjectSetupButton = QPushButton(self.projectGroup)
        self.openProjectSetupButton.setObjectName(u"openProjectSetupButton")

        self.projectSetupRow.addWidget(self.openProjectSetupButton)


        self.projectLayout.addLayout(self.projectSetupRow)

        self.projectButtons = QHBoxLayout()
        self.projectButtons.setObjectName(u"projectButtons")
        self.openProjectButton = QPushButton(self.projectGroup)
        self.openProjectButton.setObjectName(u"openProjectButton")

        self.projectButtons.addWidget(self.openProjectButton)

        self.newProjectButton = QPushButton(self.projectGroup)
        self.newProjectButton.setObjectName(u"newProjectButton")

        self.projectButtons.addWidget(self.newProjectButton)

        self.copyProjectButton = QPushButton(self.projectGroup)
        self.copyProjectButton.setObjectName(u"copyProjectButton")

        self.projectButtons.addWidget(self.copyProjectButton)

        self.projectButtonSpacer = QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.projectButtons.addItem(self.projectButtonSpacer)


        self.projectLayout.addLayout(self.projectButtons)


        self.modelLayout.addWidget(self.projectGroup)

        self.indexGroup = QGroupBox(self.modelTab)
        self.indexGroup.setObjectName(u"indexGroup")
        self.indexLayout = QGridLayout(self.indexGroup)
        self.indexLayout.setObjectName(u"indexLayout")
        self.indexPath = QLineEdit(self.indexGroup)
        self.indexPath.setObjectName(u"indexPath")
        self.indexPath.setReadOnly(True)

        self.indexLayout.addWidget(self.indexPath, 0, 0, 1, 1)

        self.openIndexButton = QPushButton(self.indexGroup)
        self.openIndexButton.setObjectName(u"openIndexButton")

        self.indexLayout.addWidget(self.openIndexButton, 0, 1, 1, 1)

        self.modelSummary = QLabel(self.indexGroup)
        self.modelSummary.setObjectName(u"modelSummary")
        self.modelSummary.setWordWrap(True)

        self.indexLayout.addWidget(self.modelSummary, 1, 0, 1, 2)


        self.modelLayout.addWidget(self.indexGroup)

        self.tissueGroup = QGroupBox(self.modelTab)
        self.tissueGroup.setObjectName(u"tissueGroup")
        self.tissueLayout = QVBoxLayout(self.tissueGroup)
        self.tissueLayout.setObjectName(u"tissueLayout")
        self.tissueHint = QLabel(self.tissueGroup)
        self.tissueHint.setObjectName(u"tissueHint")
        self.tissueHint.setWordWrap(True)

        self.tissueLayout.addWidget(self.tissueHint)

        self.tissueTable = QTableWidget(self.tissueGroup)
        if (self.tissueTable.columnCount() < 4):
            self.tissueTable.setColumnCount(4)
        __qtablewidgetitem = QTableWidgetItem()
        self.tissueTable.setHorizontalHeaderItem(0, __qtablewidgetitem)
        __qtablewidgetitem1 = QTableWidgetItem()
        self.tissueTable.setHorizontalHeaderItem(1, __qtablewidgetitem1)
        __qtablewidgetitem2 = QTableWidgetItem()
        self.tissueTable.setHorizontalHeaderItem(2, __qtablewidgetitem2)
        __qtablewidgetitem3 = QTableWidgetItem()
        self.tissueTable.setHorizontalHeaderItem(3, __qtablewidgetitem3)
        self.tissueTable.setObjectName(u"tissueTable")
        self.tissueTable.setAlternatingRowColors(True)
        self.tissueTable.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tissueTable.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tissueTable.horizontalHeader().setStretchLastSection(True)
        self.tissueTable.verticalHeader().setVisible(False)

        self.tissueLayout.addWidget(self.tissueTable)

        self.tissueButtons = QHBoxLayout()
        self.tissueButtons.setObjectName(u"tissueButtons")
        self.addTissueButton = QPushButton(self.tissueGroup)
        self.addTissueButton.setObjectName(u"addTissueButton")

        self.tissueButtons.addWidget(self.addTissueButton)

        self.removeTissueButton = QPushButton(self.tissueGroup)
        self.removeTissueButton.setObjectName(u"removeTissueButton")

        self.tissueButtons.addWidget(self.removeTissueButton)

        self.defaultConductivityButton = QPushButton(self.tissueGroup)
        self.defaultConductivityButton.setObjectName(u"defaultConductivityButton")

        self.tissueButtons.addWidget(self.defaultConductivityButton)

        self.tissueButtonSpacer = QSpacerItem(20, 10, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.tissueButtons.addItem(self.tissueButtonSpacer)

        self.saveIndexButton = QPushButton(self.tissueGroup)
        self.saveIndexButton.setObjectName(u"saveIndexButton")

        self.tissueButtons.addWidget(self.saveIndexButton)

        self.applyIndexButton = QPushButton(self.tissueGroup)
        self.applyIndexButton.setObjectName(u"applyIndexButton")
        self.applyIndexButton.setEnabled(False)

        self.tissueButtons.addWidget(self.applyIndexButton)


        self.tissueLayout.addLayout(self.tissueButtons)


        self.modelLayout.addWidget(self.tissueGroup)

        self.displayGroup = QGroupBox(self.modelTab)
        self.displayGroup.setObjectName(u"displayGroup")
        self.displayGroupLayout = QVBoxLayout(self.displayGroup)
        self.displayGroupLayout.setObjectName(u"displayGroupLayout")
        self.displayScroll = QScrollArea(self.displayGroup)
        self.displayScroll.setObjectName(u"displayScroll")
        self.displayScroll.setFrameShape(QFrame.Shape.NoFrame)
        self.displayScroll.setWidgetResizable(True)
        self.displayContents = QWidget()
        self.displayContents.setObjectName(u"displayContents")
        self.displayLayout = QGridLayout(self.displayContents)
        self.displayLayout.setObjectName(u"displayLayout")
        self.displayScroll.setWidget(self.displayContents)

        self.displayGroupLayout.addWidget(self.displayScroll)


        self.modelLayout.addWidget(self.displayGroup)

        self.sideTabs.addTab(self.modelTab, "")
        self.stimulationTab = QWidget()
        self.stimulationTab.setObjectName(u"stimulationTab")
        self.stimulationLayout = QVBoxLayout(self.stimulationTab)
        self.stimulationLayout.setObjectName(u"stimulationLayout")
        self.stimStack = QStackedWidget(self.stimulationTab)
        self.stimStack.setObjectName(u"stimStack")
        self.coilPage = QWidget()
        self.coilPage.setObjectName(u"coilPage")
        self.coilPageLayout = QVBoxLayout(self.coilPage)
        self.coilPageLayout.setObjectName(u"coilPageLayout")
        self.coilPageLayout.setContentsMargins(0, -1, 0, -1)
        self.coilPlacementGroup = QGroupBox(self.coilPage)
        self.coilPlacementGroup.setObjectName(u"coilPlacementGroup")
        self.coilPlacementLayout = QFormLayout(self.coilPlacementGroup)
        self.coilPlacementLayout.setObjectName(u"coilPlacementLayout")
        self.coilSurfaceLabel = QLabel(self.coilPlacementGroup)
        self.coilSurfaceLabel.setObjectName(u"coilSurfaceLabel")

        self.coilPlacementLayout.setWidget(0, QFormLayout.ItemRole.LabelRole, self.coilSurfaceLabel)

        self.coilSurfaceCombo = QComboBox(self.coilPlacementGroup)
        self.coilSurfaceCombo.setObjectName(u"coilSurfaceCombo")

        self.coilPlacementLayout.setWidget(0, QFormLayout.ItemRole.FieldRole, self.coilSurfaceCombo)

        self.alignLabel = QLabel(self.coilPlacementGroup)
        self.alignLabel.setObjectName(u"alignLabel")

        self.coilPlacementLayout.setWidget(1, QFormLayout.ItemRole.LabelRole, self.alignLabel)

        self.alignCombo = QComboBox(self.coilPlacementGroup)
        self.alignCombo.setObjectName(u"alignCombo")

        self.coilPlacementLayout.setWidget(1, QFormLayout.ItemRole.FieldRole, self.alignCombo)


        self.coilPageLayout.addWidget(self.coilPlacementGroup)

        self.addCoilLayout = QHBoxLayout()
        self.addCoilLayout.setObjectName(u"addCoilLayout")
        self.coilTypeCombo = QComboBox(self.coilPage)
        self.coilTypeCombo.setObjectName(u"coilTypeCombo")
        sizePolicy.setHeightForWidth(self.coilTypeCombo.sizePolicy().hasHeightForWidth())
        self.coilTypeCombo.setSizePolicy(sizePolicy)

        self.addCoilLayout.addWidget(self.coilTypeCombo)

        self.addCoilButton = QPushButton(self.coilPage)
        self.addCoilButton.setObjectName(u"addCoilButton")

        self.addCoilLayout.addWidget(self.addCoilButton)


        self.coilPageLayout.addLayout(self.addCoilLayout)

        self.coilList = QListWidget(self.coilPage)
        self.coilList.setObjectName(u"coilList")
        self.coilList.setMaximumSize(QSize(16777215, 140))
        self.coilList.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked|QAbstractItemView.EditTrigger.EditKeyPressed)

        self.coilPageLayout.addWidget(self.coilList)

        self.coilListButtons = QHBoxLayout()
        self.coilListButtons.setObjectName(u"coilListButtons")
        self.deleteCoilButton = QPushButton(self.coilPage)
        self.deleteCoilButton.setObjectName(u"deleteCoilButton")

        self.coilListButtons.addWidget(self.deleteCoilButton)

        self.coilListSpacer = QSpacerItem(20, 10, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.coilListButtons.addItem(self.coilListSpacer)

        self.coilAlphaLabel = QLabel(self.coilPage)
        self.coilAlphaLabel.setObjectName(u"coilAlphaLabel")

        self.coilListButtons.addWidget(self.coilAlphaLabel)

        self.coilAlpha = QSlider(self.coilPage)
        self.coilAlpha.setObjectName(u"coilAlpha")
        self.coilAlpha.setMaximumSize(QSize(120, 16777215))
        self.coilAlpha.setMaximum(100)
        self.coilAlpha.setValue(100)
        self.coilAlpha.setOrientation(Qt.Orientation.Horizontal)

        self.coilListButtons.addWidget(self.coilAlpha)


        self.coilPageLayout.addLayout(self.coilListButtons)

        self.coilEditor = QGroupBox(self.coilPage)
        self.coilEditor.setObjectName(u"coilEditor")
        self.coilEditor.setEnabled(False)
        self.coilEditorLayout = QFormLayout(self.coilEditor)
        self.coilEditorLayout.setObjectName(u"coilEditorLayout")
        self.coilPositionLabel = QLabel(self.coilEditor)
        self.coilPositionLabel.setObjectName(u"coilPositionLabel")

        self.coilEditorLayout.setWidget(0, QFormLayout.ItemRole.LabelRole, self.coilPositionLabel)

        self.coilPositionLayout = QHBoxLayout()
        self.coilPositionLayout.setObjectName(u"coilPositionLayout")
        self.coilX = QDoubleSpinBox(self.coilEditor)
        self.coilX.setObjectName(u"coilX")

        self.coilPositionLayout.addWidget(self.coilX)

        self.coilY = QDoubleSpinBox(self.coilEditor)
        self.coilY.setObjectName(u"coilY")

        self.coilPositionLayout.addWidget(self.coilY)

        self.coilZ = QDoubleSpinBox(self.coilEditor)
        self.coilZ.setObjectName(u"coilZ")

        self.coilPositionLayout.addWidget(self.coilZ)


        self.coilEditorLayout.setLayout(0, QFormLayout.ItemRole.FieldRole, self.coilPositionLayout)

        self.coilRotationLabel = QLabel(self.coilEditor)
        self.coilRotationLabel.setObjectName(u"coilRotationLabel")

        self.coilEditorLayout.setWidget(1, QFormLayout.ItemRole.LabelRole, self.coilRotationLabel)

        self.coilRotationLayout = QHBoxLayout()
        self.coilRotationLayout.setObjectName(u"coilRotationLayout")
        self.coilRX = QDoubleSpinBox(self.coilEditor)
        self.coilRX.setObjectName(u"coilRX")

        self.coilRotationLayout.addWidget(self.coilRX)

        self.coilRY = QDoubleSpinBox(self.coilEditor)
        self.coilRY.setObjectName(u"coilRY")

        self.coilRotationLayout.addWidget(self.coilRY)

        self.coilRZ = QDoubleSpinBox(self.coilEditor)
        self.coilRZ.setObjectName(u"coilRZ")

        self.coilRotationLayout.addWidget(self.coilRZ)


        self.coilEditorLayout.setLayout(1, QFormLayout.ItemRole.FieldRole, self.coilRotationLayout)

        self.coilTwistLabel = QLabel(self.coilEditor)
        self.coilTwistLabel.setObjectName(u"coilTwistLabel")

        self.coilEditorLayout.setWidget(2, QFormLayout.ItemRole.LabelRole, self.coilTwistLabel)

        self.coilTwist = QDoubleSpinBox(self.coilEditor)
        self.coilTwist.setObjectName(u"coilTwist")

        self.coilEditorLayout.setWidget(2, QFormLayout.ItemRole.FieldRole, self.coilTwist)

        self.coilDistanceLabel = QLabel(self.coilEditor)
        self.coilDistanceLabel.setObjectName(u"coilDistanceLabel")

        self.coilEditorLayout.setWidget(3, QFormLayout.ItemRole.LabelRole, self.coilDistanceLabel)

        self.coilDistance = QDoubleSpinBox(self.coilEditor)
        self.coilDistance.setObjectName(u"coilDistance")

        self.coilEditorLayout.setWidget(3, QFormLayout.ItemRole.FieldRole, self.coilDistance)

        self.coilDIdtLabel = QLabel(self.coilEditor)
        self.coilDIdtLabel.setObjectName(u"coilDIdtLabel")

        self.coilEditorLayout.setWidget(4, QFormLayout.ItemRole.LabelRole, self.coilDIdtLabel)

        self.coilDIdt = QDoubleSpinBox(self.coilEditor)
        self.coilDIdt.setObjectName(u"coilDIdt")

        self.coilEditorLayout.setWidget(4, QFormLayout.ItemRole.FieldRole, self.coilDIdt)

        self.coilActionLayout = QHBoxLayout()
        self.coilActionLayout.setObjectName(u"coilActionLayout")
        self.autoOrientButton = QPushButton(self.coilEditor)
        self.autoOrientButton.setObjectName(u"autoOrientButton")

        self.coilActionLayout.addWidget(self.autoOrientButton)

        self.flipButton = QPushButton(self.coilEditor)
        self.flipButton.setObjectName(u"flipButton")

        self.coilActionLayout.addWidget(self.flipButton)


        self.coilEditorLayout.setLayout(5, QFormLayout.ItemRole.SpanningRole, self.coilActionLayout)

        self.targetLabel = QLabel(self.coilEditor)
        self.targetLabel.setObjectName(u"targetLabel")

        self.coilEditorLayout.setWidget(6, QFormLayout.ItemRole.LabelRole, self.targetLabel)

        self.targetLayout = QHBoxLayout()
        self.targetLayout.setObjectName(u"targetLayout")
        self.targetCombo = QComboBox(self.coilEditor)
        self.targetCombo.setObjectName(u"targetCombo")
        sizePolicy.setHeightForWidth(self.targetCombo.sizePolicy().hasHeightForWidth())
        self.targetCombo.setSizePolicy(sizePolicy)

        self.targetLayout.addWidget(self.targetCombo)

        self.aimButton = QPushButton(self.coilEditor)
        self.aimButton.setObjectName(u"aimButton")
        self.aimButton.setCheckable(True)

        self.targetLayout.addWidget(self.aimButton)


        self.coilEditorLayout.setLayout(6, QFormLayout.ItemRole.FieldRole, self.targetLayout)


        self.coilPageLayout.addWidget(self.coilEditor)

        self.coilPageSpacer = QSpacerItem(20, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.coilPageLayout.addItem(self.coilPageSpacer)

        self.stimStack.addWidget(self.coilPage)
        self.electrodePage = QWidget()
        self.electrodePage.setObjectName(u"electrodePage")
        self.electrodePageLayout = QVBoxLayout(self.electrodePage)
        self.electrodePageLayout.setObjectName(u"electrodePageLayout")
        self.electrodePageLayout.setContentsMargins(0, -1, 0, -1)
        self.electrodePlacementGroup = QGroupBox(self.electrodePage)
        self.electrodePlacementGroup.setObjectName(u"electrodePlacementGroup")
        self.electrodePlacementLayout = QFormLayout(self.electrodePlacementGroup)
        self.electrodePlacementLayout.setObjectName(u"electrodePlacementLayout")
        self.electrodeSurfaceLabel = QLabel(self.electrodePlacementGroup)
        self.electrodeSurfaceLabel.setObjectName(u"electrodeSurfaceLabel")

        self.electrodePlacementLayout.setWidget(0, QFormLayout.ItemRole.LabelRole, self.electrodeSurfaceLabel)

        self.electrodeSurfaceCombo = QComboBox(self.electrodePlacementGroup)
        self.electrodeSurfaceCombo.setObjectName(u"electrodeSurfaceCombo")

        self.electrodePlacementLayout.setWidget(0, QFormLayout.ItemRole.FieldRole, self.electrodeSurfaceCombo)


        self.electrodePageLayout.addWidget(self.electrodePlacementGroup)

        self.addElectrodeLayout = QHBoxLayout()
        self.addElectrodeLayout.setObjectName(u"addElectrodeLayout")
        self.electrodeHint = QLabel(self.electrodePage)
        self.electrodeHint.setObjectName(u"electrodeHint")
        self.electrodeHint.setWordWrap(True)

        self.addElectrodeLayout.addWidget(self.electrodeHint)

        self.addElectrodeSpacer = QSpacerItem(20, 10, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.addElectrodeLayout.addItem(self.addElectrodeSpacer)

        self.addElectrodeButton = QPushButton(self.electrodePage)
        self.addElectrodeButton.setObjectName(u"addElectrodeButton")

        self.addElectrodeLayout.addWidget(self.addElectrodeButton)


        self.electrodePageLayout.addLayout(self.addElectrodeLayout)

        self.electrodeList = QListWidget(self.electrodePage)
        self.electrodeList.setObjectName(u"electrodeList")
        self.electrodeList.setMaximumSize(QSize(16777215, 140))
        self.electrodeList.setEditTriggers(QAbstractItemView.EditTrigger.DoubleClicked|QAbstractItemView.EditTrigger.EditKeyPressed)

        self.electrodePageLayout.addWidget(self.electrodeList)

        self.electrodeListButtons = QHBoxLayout()
        self.electrodeListButtons.setObjectName(u"electrodeListButtons")
        self.deleteElectrodeButton = QPushButton(self.electrodePage)
        self.deleteElectrodeButton.setObjectName(u"deleteElectrodeButton")

        self.electrodeListButtons.addWidget(self.deleteElectrodeButton)

        self.electrodeListSpacer = QSpacerItem(20, 10, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.electrodeListButtons.addItem(self.electrodeListSpacer)

        self.electrodeAlphaLabel = QLabel(self.electrodePage)
        self.electrodeAlphaLabel.setObjectName(u"electrodeAlphaLabel")

        self.electrodeListButtons.addWidget(self.electrodeAlphaLabel)

        self.electrodeAlpha = QSlider(self.electrodePage)
        self.electrodeAlpha.setObjectName(u"electrodeAlpha")
        self.electrodeAlpha.setMaximumSize(QSize(120, 16777215))
        self.electrodeAlpha.setMaximum(100)
        self.electrodeAlpha.setValue(100)
        self.electrodeAlpha.setOrientation(Qt.Orientation.Horizontal)

        self.electrodeListButtons.addWidget(self.electrodeAlpha)


        self.electrodePageLayout.addLayout(self.electrodeListButtons)

        self.electrodeEditor = QGroupBox(self.electrodePage)
        self.electrodeEditor.setObjectName(u"electrodeEditor")
        self.electrodeEditor.setEnabled(False)
        self.electrodeEditorLayout = QFormLayout(self.electrodeEditor)
        self.electrodeEditorLayout.setObjectName(u"electrodeEditorLayout")
        self.electrodePositionLabel = QLabel(self.electrodeEditor)
        self.electrodePositionLabel.setObjectName(u"electrodePositionLabel")

        self.electrodeEditorLayout.setWidget(0, QFormLayout.ItemRole.LabelRole, self.electrodePositionLabel)

        self.electrodePositionLayout = QHBoxLayout()
        self.electrodePositionLayout.setObjectName(u"electrodePositionLayout")
        self.electrodeX = QDoubleSpinBox(self.electrodeEditor)
        self.electrodeX.setObjectName(u"electrodeX")

        self.electrodePositionLayout.addWidget(self.electrodeX)

        self.electrodeY = QDoubleSpinBox(self.electrodeEditor)
        self.electrodeY.setObjectName(u"electrodeY")

        self.electrodePositionLayout.addWidget(self.electrodeY)

        self.electrodeZ = QDoubleSpinBox(self.electrodeEditor)
        self.electrodeZ.setObjectName(u"electrodeZ")

        self.electrodePositionLayout.addWidget(self.electrodeZ)


        self.electrodeEditorLayout.setLayout(0, QFormLayout.ItemRole.FieldRole, self.electrodePositionLayout)

        self.electrodeShapeLabel = QLabel(self.electrodeEditor)
        self.electrodeShapeLabel.setObjectName(u"electrodeShapeLabel")

        self.electrodeEditorLayout.setWidget(1, QFormLayout.ItemRole.LabelRole, self.electrodeShapeLabel)

        self.electrodeShapeLayout = QHBoxLayout()
        self.electrodeShapeLayout.setObjectName(u"electrodeShapeLayout")
        self.electrodeShape = QComboBox(self.electrodeEditor)
        self.electrodeShape.setObjectName(u"electrodeShape")

        self.electrodeShapeLayout.addWidget(self.electrodeShape)

        self.designElectrodeShape = QPushButton(self.electrodeEditor)
        self.designElectrodeShape.setObjectName(u"designElectrodeShape")

        self.electrodeShapeLayout.addWidget(self.designElectrodeShape)


        self.electrodeEditorLayout.setLayout(1, QFormLayout.ItemRole.FieldRole, self.electrodeShapeLayout)

        self.electrodeRadiusLabel = QLabel(self.electrodeEditor)
        self.electrodeRadiusLabel.setObjectName(u"electrodeRadiusLabel")

        self.electrodeEditorLayout.setWidget(2, QFormLayout.ItemRole.LabelRole, self.electrodeRadiusLabel)

        self.electrodeRadius = QDoubleSpinBox(self.electrodeEditor)
        self.electrodeRadius.setObjectName(u"electrodeRadius")

        self.electrodeEditorLayout.setWidget(2, QFormLayout.ItemRole.FieldRole, self.electrodeRadius)

        self.electrodeScaleXLabel = QLabel(self.electrodeEditor)
        self.electrodeScaleXLabel.setObjectName(u"electrodeScaleXLabel")

        self.electrodeEditorLayout.setWidget(3, QFormLayout.ItemRole.LabelRole, self.electrodeScaleXLabel)

        self.electrodeScaleX = QDoubleSpinBox(self.electrodeEditor)
        self.electrodeScaleX.setObjectName(u"electrodeScaleX")

        self.electrodeEditorLayout.setWidget(3, QFormLayout.ItemRole.FieldRole, self.electrodeScaleX)

        self.electrodeScaleYLabel = QLabel(self.electrodeEditor)
        self.electrodeScaleYLabel.setObjectName(u"electrodeScaleYLabel")

        self.electrodeEditorLayout.setWidget(4, QFormLayout.ItemRole.LabelRole, self.electrodeScaleYLabel)

        self.electrodeScaleY = QDoubleSpinBox(self.electrodeEditor)
        self.electrodeScaleY.setObjectName(u"electrodeScaleY")

        self.electrodeEditorLayout.setWidget(4, QFormLayout.ItemRole.FieldRole, self.electrodeScaleY)

        self.electrodeRotationLabel = QLabel(self.electrodeEditor)
        self.electrodeRotationLabel.setObjectName(u"electrodeRotationLabel")

        self.electrodeEditorLayout.setWidget(5, QFormLayout.ItemRole.LabelRole, self.electrodeRotationLabel)

        self.electrodeRotation = QDoubleSpinBox(self.electrodeEditor)
        self.electrodeRotation.setObjectName(u"electrodeRotation")

        self.electrodeEditorLayout.setWidget(5, QFormLayout.ItemRole.FieldRole, self.electrodeRotation)

        self.electrodeVoltageLabel = QLabel(self.electrodeEditor)
        self.electrodeVoltageLabel.setObjectName(u"electrodeVoltageLabel")

        self.electrodeEditorLayout.setWidget(6, QFormLayout.ItemRole.LabelRole, self.electrodeVoltageLabel)

        self.electrodeVoltage = QDoubleSpinBox(self.electrodeEditor)
        self.electrodeVoltage.setObjectName(u"electrodeVoltage")

        self.electrodeEditorLayout.setWidget(6, QFormLayout.ItemRole.FieldRole, self.electrodeVoltage)


        self.electrodePageLayout.addWidget(self.electrodeEditor)

        self.electrodePageSpacer = QSpacerItem(20, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.electrodePageLayout.addItem(self.electrodePageSpacer)

        self.stimStack.addWidget(self.electrodePage)

        self.stimulationLayout.addWidget(self.stimStack)

        self.stimulationSpacer = QSpacerItem(20, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.stimulationLayout.addItem(self.stimulationSpacer)

        self.sideTabs.addTab(self.stimulationTab, "")
        self.planesTab = QWidget()
        self.planesTab.setObjectName(u"planesTab")
        self.planesTabLayout = QVBoxLayout(self.planesTab)
        self.planesTabLayout.setObjectName(u"planesTabLayout")
        self.planeListGroup = QGroupBox(self.planesTab)
        self.planeListGroup.setObjectName(u"planeListGroup")
        self.planeListLayout = QVBoxLayout(self.planeListGroup)
        self.planeListLayout.setObjectName(u"planeListLayout")
        self.planeList = QListWidget(self.planeListGroup)
        self.planeList.setObjectName(u"planeList")
        self.planeList.setMaximumSize(QSize(16777215, 140))

        self.planeListLayout.addWidget(self.planeList)

        self.planeListButtons = QHBoxLayout()
        self.planeListButtons.setObjectName(u"planeListButtons")
        self.addPlaneButton = QPushButton(self.planeListGroup)
        self.addPlaneButton.setObjectName(u"addPlaneButton")

        self.planeListButtons.addWidget(self.addPlaneButton)

        self.removePlaneButton = QPushButton(self.planeListGroup)
        self.removePlaneButton.setObjectName(u"removePlaneButton")

        self.planeListButtons.addWidget(self.removePlaneButton)

        self.resetPlanesButton = QPushButton(self.planeListGroup)
        self.resetPlanesButton.setObjectName(u"resetPlanesButton")

        self.planeListButtons.addWidget(self.resetPlanesButton)

        self.planeListButtonsSpacer = QSpacerItem(0, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.planeListButtons.addItem(self.planeListButtonsSpacer)


        self.planeListLayout.addLayout(self.planeListButtons)


        self.planesTabLayout.addWidget(self.planeListGroup)

        self.planeEditGroup = QGroupBox(self.planesTab)
        self.planeEditGroup.setObjectName(u"planeEditGroup")
        self.planeEditLayout = QFormLayout(self.planeEditGroup)
        self.planeEditLayout.setObjectName(u"planeEditLayout")
        self.planeOrientationLabel = QLabel(self.planeEditGroup)
        self.planeOrientationLabel.setObjectName(u"planeOrientationLabel")

        self.planeEditLayout.setWidget(0, QFormLayout.ItemRole.LabelRole, self.planeOrientationLabel)

        self.planeOrientationLayout = QHBoxLayout()
        self.planeOrientationLayout.setObjectName(u"planeOrientationLayout")
        self.planeYZButton = QPushButton(self.planeEditGroup)
        self.planeYZButton.setObjectName(u"planeYZButton")

        self.planeOrientationLayout.addWidget(self.planeYZButton)

        self.planeXZButton = QPushButton(self.planeEditGroup)
        self.planeXZButton.setObjectName(u"planeXZButton")

        self.planeOrientationLayout.addWidget(self.planeXZButton)

        self.planeXYButton = QPushButton(self.planeEditGroup)
        self.planeXYButton.setObjectName(u"planeXYButton")

        self.planeOrientationLayout.addWidget(self.planeXYButton)


        self.planeEditLayout.setLayout(0, QFormLayout.ItemRole.FieldRole, self.planeOrientationLayout)

        self.planeNormalLabel = QLabel(self.planeEditGroup)
        self.planeNormalLabel.setObjectName(u"planeNormalLabel")

        self.planeEditLayout.setWidget(1, QFormLayout.ItemRole.LabelRole, self.planeNormalLabel)

        self.planeNormalLayout = QHBoxLayout()
        self.planeNormalLayout.setObjectName(u"planeNormalLayout")
        self.planeNx = QDoubleSpinBox(self.planeEditGroup)
        self.planeNx.setObjectName(u"planeNx")

        self.planeNormalLayout.addWidget(self.planeNx)

        self.planeNy = QDoubleSpinBox(self.planeEditGroup)
        self.planeNy.setObjectName(u"planeNy")

        self.planeNormalLayout.addWidget(self.planeNy)

        self.planeNz = QDoubleSpinBox(self.planeEditGroup)
        self.planeNz.setObjectName(u"planeNz")

        self.planeNormalLayout.addWidget(self.planeNz)


        self.planeEditLayout.setLayout(1, QFormLayout.ItemRole.FieldRole, self.planeNormalLayout)

        self.planeOffsetLabel = QLabel(self.planeEditGroup)
        self.planeOffsetLabel.setObjectName(u"planeOffsetLabel")

        self.planeEditLayout.setWidget(2, QFormLayout.ItemRole.LabelRole, self.planeOffsetLabel)

        self.planeOffsetLayout = QHBoxLayout()
        self.planeOffsetLayout.setObjectName(u"planeOffsetLayout")
        self.planeOffsetSlider = QSlider(self.planeEditGroup)
        self.planeOffsetSlider.setObjectName(u"planeOffsetSlider")
        self.planeOffsetSlider.setOrientation(Qt.Orientation.Horizontal)

        self.planeOffsetLayout.addWidget(self.planeOffsetSlider)

        self.planeOffset = QDoubleSpinBox(self.planeEditGroup)
        self.planeOffset.setObjectName(u"planeOffset")

        self.planeOffsetLayout.addWidget(self.planeOffset)


        self.planeEditLayout.setLayout(2, QFormLayout.ItemRole.FieldRole, self.planeOffsetLayout)

        self.pickPlaneButton = QPushButton(self.planeEditGroup)
        self.pickPlaneButton.setObjectName(u"pickPlaneButton")
        self.pickPlaneButton.setCheckable(True)

        self.planeEditLayout.setWidget(3, QFormLayout.ItemRole.FieldRole, self.pickPlaneButton)


        self.planesTabLayout.addWidget(self.planeEditGroup)

        self.planesHelp = QLabel(self.planesTab)
        self.planesHelp.setObjectName(u"planesHelp")
        self.planesHelp.setWordWrap(True)

        self.planesTabLayout.addWidget(self.planesHelp)

        self.planeSliceLayout = QHBoxLayout()
        self.planeSliceLayout.setObjectName(u"planeSliceLayout")
        self.planeSliceInfo = QLabel(self.planesTab)
        self.planeSliceInfo.setObjectName(u"planeSliceInfo")
        sizePolicy1 = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        sizePolicy1.setHorizontalStretch(0)
        sizePolicy1.setVerticalStretch(0)
        sizePolicy1.setHeightForWidth(self.planeSliceInfo.sizePolicy().hasHeightForWidth())
        self.planeSliceInfo.setSizePolicy(sizePolicy1)
        self.planeSliceInfo.setWordWrap(True)

        self.planeSliceLayout.addWidget(self.planeSliceInfo)

        self.planeComputeButton = QPushButton(self.planesTab)
        self.planeComputeButton.setObjectName(u"planeComputeButton")
        self.planeComputeButton.setEnabled(False)

        self.planeSliceLayout.addWidget(self.planeComputeButton)


        self.planesTabLayout.addLayout(self.planeSliceLayout)

        self.showPlanes = QCheckBox(self.planesTab)
        self.showPlanes.setObjectName(u"showPlanes")

        self.planesTabLayout.addWidget(self.showPlanes)

        self.planesSpacer = QSpacerItem(20, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.planesTabLayout.addItem(self.planesSpacer)

        self.sideTabs.addTab(self.planesTab, "")
        self.solveTab = QWidget()
        self.solveTab.setObjectName(u"solveTab")
        self.solveLayout = QVBoxLayout(self.solveTab)
        self.solveLayout.setObjectName(u"solveLayout")
        self.solveSummary = QLabel(self.solveTab)
        self.solveSummary.setObjectName(u"solveSummary")
        self.solveSummary.setWordWrap(True)

        self.solveLayout.addWidget(self.solveSummary)

        self.solverGroup = QGroupBox(self.solveTab)
        self.solverGroup.setObjectName(u"solverGroup")
        self.solverLayout = QFormLayout(self.solverGroup)
        self.solverLayout.setObjectName(u"solverLayout")
        self.presetLabel = QLabel(self.solverGroup)
        self.presetLabel.setObjectName(u"presetLabel")

        self.solverLayout.setWidget(0, QFormLayout.ItemRole.LabelRole, self.presetLabel)

        self.presetCombo = QComboBox(self.solverGroup)
        self.presetCombo.setObjectName(u"presetCombo")

        self.solverLayout.setWidget(0, QFormLayout.ItemRole.FieldRole, self.presetCombo)

        self.numNeighborsLabel = QLabel(self.solverGroup)
        self.numNeighborsLabel.setObjectName(u"numNeighborsLabel")

        self.solverLayout.setWidget(1, QFormLayout.ItemRole.LabelRole, self.numNeighborsLabel)

        self.numNeighbors = QSpinBox(self.solverGroup)
        self.numNeighbors.setObjectName(u"numNeighbors")
        self.numNeighbors.setMinimum(1)
        self.numNeighbors.setMaximum(10000)
        self.numNeighbors.setValue(4)

        self.solverLayout.setWidget(1, QFormLayout.ItemRole.FieldRole, self.numNeighbors)

        self.numNeighborsPLabel = QLabel(self.solverGroup)
        self.numNeighborsPLabel.setObjectName(u"numNeighborsPLabel")

        self.solverLayout.setWidget(2, QFormLayout.ItemRole.LabelRole, self.numNeighborsPLabel)

        self.numNeighborsP = QSpinBox(self.solverGroup)
        self.numNeighborsP.setObjectName(u"numNeighborsP")
        self.numNeighborsP.setMinimum(1)
        self.numNeighborsP.setMaximum(10000)
        self.numNeighborsP.setValue(512)

        self.solverLayout.setWidget(2, QFormLayout.ItemRole.FieldRole, self.numNeighborsP)

        self.iterationsLabel = QLabel(self.solverGroup)
        self.iterationsLabel.setObjectName(u"iterationsLabel")

        self.solverLayout.setWidget(3, QFormLayout.ItemRole.LabelRole, self.iterationsLabel)

        self.iterations = QSpinBox(self.solverGroup)
        self.iterations.setObjectName(u"iterations")
        self.iterations.setMinimum(1)
        self.iterations.setMaximum(10000)
        self.iterations.setValue(20)

        self.solverLayout.setWidget(3, QFormLayout.ItemRole.FieldRole, self.iterations)

        self.relresLabel = QLabel(self.solverGroup)
        self.relresLabel.setObjectName(u"relresLabel")

        self.solverLayout.setWidget(4, QFormLayout.ItemRole.LabelRole, self.relresLabel)

        self.relres = SciSpinBox(self.solverGroup)
        self.relres.setObjectName(u"relres")
        self.relres.setMinimum(0.000000000001000)
        self.relres.setMaximum(1.000000000000000)
        self.relres.setValue(0.000100000000000)

        self.solverLayout.setWidget(4, QFormLayout.ItemRole.FieldRole, self.relres)


        self.solveLayout.addWidget(self.solverGroup)

        self.outputGroup = QGroupBox(self.solveTab)
        self.outputGroup.setObjectName(u"outputGroup")
        self.outputLayout = QFormLayout(self.outputGroup)
        self.outputLayout.setObjectName(u"outputLayout")
        self.outputDirLabel = QLabel(self.outputGroup)
        self.outputDirLabel.setObjectName(u"outputDirLabel")

        self.outputLayout.setWidget(0, QFormLayout.ItemRole.LabelRole, self.outputDirLabel)

        self.outputDirLayout = QHBoxLayout()
        self.outputDirLayout.setObjectName(u"outputDirLayout")
        self.outputDir = QLineEdit(self.outputGroup)
        self.outputDir.setObjectName(u"outputDir")

        self.outputDirLayout.addWidget(self.outputDir)

        self.browseOutputButton = QPushButton(self.outputGroup)
        self.browseOutputButton.setObjectName(u"browseOutputButton")

        self.outputDirLayout.addWidget(self.browseOutputButton)


        self.outputLayout.setLayout(0, QFormLayout.ItemRole.FieldRole, self.outputDirLayout)

        self.exportFormatLabel = QLabel(self.outputGroup)
        self.exportFormatLabel.setObjectName(u"exportFormatLabel")

        self.outputLayout.setWidget(1, QFormLayout.ItemRole.LabelRole, self.exportFormatLabel)

        self.exportFormat = QComboBox(self.outputGroup)
        self.exportFormat.addItem("")
        self.exportFormat.addItem("")
        self.exportFormat.addItem("")
        self.exportFormat.addItem("")
        self.exportFormat.addItem("")
        self.exportFormat.setObjectName(u"exportFormat")

        self.outputLayout.setWidget(1, QFormLayout.ItemRole.FieldRole, self.exportFormat)

        self.exportFieldsLabel = QLabel(self.outputGroup)
        self.exportFieldsLabel.setObjectName(u"exportFieldsLabel")

        self.outputLayout.setWidget(2, QFormLayout.ItemRole.LabelRole, self.exportFieldsLabel)

        self.exportFieldsLayout = QGridLayout()
        self.exportFieldsLayout.setObjectName(u"exportFieldsLayout")
        self.saveE = QCheckBox(self.outputGroup)
        self.saveE.setObjectName(u"saveE")
        self.saveE.setChecked(True)

        self.exportFieldsLayout.addWidget(self.saveE, 0, 0, 1, 1)

        self.saveEmag = QCheckBox(self.outputGroup)
        self.saveEmag.setObjectName(u"saveEmag")

        self.exportFieldsLayout.addWidget(self.saveEmag, 0, 1, 1, 1)

        self.saveEn = QCheckBox(self.outputGroup)
        self.saveEn.setObjectName(u"saveEn")
        self.saveEn.setChecked(True)

        self.exportFieldsLayout.addWidget(self.saveEn, 1, 0, 1, 1)

        self.saveC = QCheckBox(self.outputGroup)
        self.saveC.setObjectName(u"saveC")
        self.saveC.setChecked(True)

        self.exportFieldsLayout.addWidget(self.saveC, 1, 1, 1, 1)

        self.saveJn = QCheckBox(self.outputGroup)
        self.saveJn.setObjectName(u"saveJn")

        self.exportFieldsLayout.addWidget(self.saveJn, 2, 0, 1, 1)

        self.savePot = QCheckBox(self.outputGroup)
        self.savePot.setObjectName(u"savePot")

        self.exportFieldsLayout.addWidget(self.savePot, 2, 1, 1, 1)


        self.outputLayout.setLayout(2, QFormLayout.ItemRole.FieldRole, self.exportFieldsLayout)

        self.computeSlices = QCheckBox(self.outputGroup)
        self.computeSlices.setObjectName(u"computeSlices")

        self.outputLayout.setWidget(3, QFormLayout.ItemRole.FieldRole, self.computeSlices)


        self.solveLayout.addWidget(self.outputGroup)

        self.runLayout = QHBoxLayout()
        self.runLayout.setObjectName(u"runLayout")
        self.runButton = QPushButton(self.solveTab)
        self.runButton.setObjectName(u"runButton")
        self.runButton.setMinimumSize(QSize(0, 34))

        self.runLayout.addWidget(self.runButton)

        self.cancelButton = QPushButton(self.solveTab)
        self.cancelButton.setObjectName(u"cancelButton")
        self.cancelButton.setEnabled(False)
        self.cancelButton.setMinimumSize(QSize(0, 34))

        self.runLayout.addWidget(self.cancelButton)


        self.solveLayout.addLayout(self.runLayout)

        self.stageLabel = QLabel(self.solveTab)
        self.stageLabel.setObjectName(u"stageLabel")

        self.solveLayout.addWidget(self.stageLabel)

        self.progressBar = QProgressBar(self.solveTab)
        self.progressBar.setObjectName(u"progressBar")
        self.progressBar.setValue(0)

        self.solveLayout.addWidget(self.progressBar)

        self.logView = QPlainTextEdit(self.solveTab)
        self.logView.setObjectName(u"logView")
        self.logView.setReadOnly(True)
        self.logView.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)

        self.solveLayout.addWidget(self.logView)

        self.sideTabs.addTab(self.solveTab, "")
        self.resultsTab = QWidget()
        self.resultsTab.setObjectName(u"resultsTab")
        self.resultsLayout = QVBoxLayout(self.resultsTab)
        self.resultsLayout.setObjectName(u"resultsLayout")
        self.runGroup = QGroupBox(self.resultsTab)
        self.runGroup.setObjectName(u"runGroup")
        self.runInfoLayout = QFormLayout(self.runGroup)
        self.runInfoLayout.setObjectName(u"runInfoLayout")
        self.resultKindLabel = QLabel(self.runGroup)
        self.resultKindLabel.setObjectName(u"resultKindLabel")

        self.runInfoLayout.setWidget(0, QFormLayout.ItemRole.LabelRole, self.resultKindLabel)

        self.resultKind = QLabel(self.runGroup)
        self.resultKind.setObjectName(u"resultKind")

        self.runInfoLayout.setWidget(0, QFormLayout.ItemRole.FieldRole, self.resultKind)

        self.resultCreatedLabel = QLabel(self.runGroup)
        self.resultCreatedLabel.setObjectName(u"resultCreatedLabel")

        self.runInfoLayout.setWidget(1, QFormLayout.ItemRole.LabelRole, self.resultCreatedLabel)

        self.resultCreated = QLabel(self.runGroup)
        self.resultCreated.setObjectName(u"resultCreated")

        self.runInfoLayout.setWidget(1, QFormLayout.ItemRole.FieldRole, self.resultCreated)

        self.resultConvergenceLabel = QLabel(self.runGroup)
        self.resultConvergenceLabel.setObjectName(u"resultConvergenceLabel")

        self.runInfoLayout.setWidget(2, QFormLayout.ItemRole.LabelRole, self.resultConvergenceLabel)

        self.resultConvergence = QLabel(self.runGroup)
        self.resultConvergence.setObjectName(u"resultConvergence")

        self.runInfoLayout.setWidget(2, QFormLayout.ItemRole.FieldRole, self.resultConvergence)

        self.resultFolderLabel = QLabel(self.runGroup)
        self.resultFolderLabel.setObjectName(u"resultFolderLabel")

        self.runInfoLayout.setWidget(3, QFormLayout.ItemRole.LabelRole, self.resultFolderLabel)

        self.resultFolder = QLabel(self.runGroup)
        self.resultFolder.setObjectName(u"resultFolder")
        self.resultFolder.setWordWrap(True)
        self.resultFolder.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

        self.runInfoLayout.setWidget(3, QFormLayout.ItemRole.FieldRole, self.resultFolder)


        self.resultsLayout.addWidget(self.runGroup)

        self.showGroup = QGroupBox(self.resultsTab)
        self.showGroup.setObjectName(u"showGroup")
        self.showLayout = QFormLayout(self.showGroup)
        self.showLayout.setObjectName(u"showLayout")
        self.resultFieldLabel = QLabel(self.showGroup)
        self.resultFieldLabel.setObjectName(u"resultFieldLabel")

        self.showLayout.setWidget(0, QFormLayout.ItemRole.LabelRole, self.resultFieldLabel)

        self.resultField = QComboBox(self.showGroup)
        self.resultField.setObjectName(u"resultField")

        self.showLayout.setWidget(0, QFormLayout.ItemRole.FieldRole, self.resultField)

        self.resultTissueLabel = QLabel(self.showGroup)
        self.resultTissueLabel.setObjectName(u"resultTissueLabel")

        self.showLayout.setWidget(1, QFormLayout.ItemRole.LabelRole, self.resultTissueLabel)

        self.resultTissues = QListWidget(self.showGroup)
        self.resultTissues.setObjectName(u"resultTissues")
        self.resultTissues.setMaximumSize(QSize(16777215, 140))

        self.showLayout.setWidget(1, QFormLayout.ItemRole.FieldRole, self.resultTissues)

        self.resultColormapLabel = QLabel(self.showGroup)
        self.resultColormapLabel.setObjectName(u"resultColormapLabel")

        self.showLayout.setWidget(2, QFormLayout.ItemRole.LabelRole, self.resultColormapLabel)

        self.resultColormap = QComboBox(self.showGroup)
        self.resultColormap.addItem("")
        self.resultColormap.addItem("")
        self.resultColormap.addItem("")
        self.resultColormap.addItem("")
        self.resultColormap.addItem("")
        self.resultColormap.setObjectName(u"resultColormap")

        self.showLayout.setWidget(2, QFormLayout.ItemRole.FieldRole, self.resultColormap)

        self.resultRangeLabel = QLabel(self.showGroup)
        self.resultRangeLabel.setObjectName(u"resultRangeLabel")

        self.showLayout.setWidget(3, QFormLayout.ItemRole.LabelRole, self.resultRangeLabel)

        self.resultRangeLayout = QHBoxLayout()
        self.resultRangeLayout.setObjectName(u"resultRangeLayout")
        self.autoRange = QCheckBox(self.showGroup)
        self.autoRange.setObjectName(u"autoRange")
        self.autoRange.setChecked(True)

        self.resultRangeLayout.addWidget(self.autoRange)

        self.rangeLowPercentile = QDoubleSpinBox(self.showGroup)
        self.rangeLowPercentile.setObjectName(u"rangeLowPercentile")
        self.rangeLowPercentile.setEnabled(False)
        self.rangeLowPercentile.setMinimum(0.000000000000000)
        self.rangeLowPercentile.setDecimals(1)
        self.rangeLowPercentile.setMaximum(100.000000000000000)
        self.rangeLowPercentile.setValue(0.500000000000000)

        self.resultRangeLayout.addWidget(self.rangeLowPercentile)

        self.rangeLowValue = QLabel(self.showGroup)
        self.rangeLowValue.setObjectName(u"rangeLowValue")

        self.resultRangeLayout.addWidget(self.rangeLowValue)

        self.rangeHighPercentile = QDoubleSpinBox(self.showGroup)
        self.rangeHighPercentile.setObjectName(u"rangeHighPercentile")
        self.rangeHighPercentile.setEnabled(False)
        self.rangeHighPercentile.setMinimum(0.000000000000000)
        self.rangeHighPercentile.setDecimals(1)
        self.rangeHighPercentile.setMaximum(100.000000000000000)
        self.rangeHighPercentile.setValue(99.500000000000000)

        self.resultRangeLayout.addWidget(self.rangeHighPercentile)

        self.rangeHighValue = QLabel(self.showGroup)
        self.rangeHighValue.setObjectName(u"rangeHighValue")

        self.resultRangeLayout.addWidget(self.rangeHighValue)


        self.showLayout.setLayout(3, QFormLayout.ItemRole.FieldRole, self.resultRangeLayout)

        self.showResultButton = QPushButton(self.showGroup)
        self.showResultButton.setObjectName(u"showResultButton")
        self.showResultButton.setEnabled(False)
        self.showResultButton.setCheckable(True)

        self.showLayout.setWidget(4, QFormLayout.ItemRole.SpanningRole, self.showResultButton)

        self.showItemsCheck = QCheckBox(self.showGroup)
        self.showItemsCheck.setObjectName(u"showItemsCheck")
        self.showItemsCheck.setChecked(True)

        self.showLayout.setWidget(5, QFormLayout.ItemRole.SpanningRole, self.showItemsCheck)


        self.resultsLayout.addWidget(self.showGroup)

        self.electrodeResultGroup = QGroupBox(self.resultsTab)
        self.electrodeResultGroup.setObjectName(u"electrodeResultGroup")
        self.electrodeResultLayout = QVBoxLayout(self.electrodeResultGroup)
        self.electrodeResultLayout.setObjectName(u"electrodeResultLayout")
        self.electrodeTable = QTableWidget(self.electrodeResultGroup)
        if (self.electrodeTable.columnCount() < 4):
            self.electrodeTable.setColumnCount(4)
        __qtablewidgetitem4 = QTableWidgetItem()
        self.electrodeTable.setHorizontalHeaderItem(0, __qtablewidgetitem4)
        __qtablewidgetitem5 = QTableWidgetItem()
        self.electrodeTable.setHorizontalHeaderItem(1, __qtablewidgetitem5)
        __qtablewidgetitem6 = QTableWidgetItem()
        self.electrodeTable.setHorizontalHeaderItem(2, __qtablewidgetitem6)
        __qtablewidgetitem7 = QTableWidgetItem()
        self.electrodeTable.setHorizontalHeaderItem(3, __qtablewidgetitem7)
        self.electrodeTable.setObjectName(u"electrodeTable")
        self.electrodeTable.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.electrodeTable.setAlternatingRowColors(True)
        self.electrodeTable.horizontalHeader().setStretchLastSection(True)
        self.electrodeTable.verticalHeader().setVisible(False)

        self.electrodeResultLayout.addWidget(self.electrodeTable)

        self.electrodeSummary = QLabel(self.electrodeResultGroup)
        self.electrodeSummary.setObjectName(u"electrodeSummary")

        self.electrodeResultLayout.addWidget(self.electrodeSummary)


        self.resultsLayout.addWidget(self.electrodeResultGroup)

        self.resultButtons = QHBoxLayout()
        self.resultButtons.setObjectName(u"resultButtons")
        self.exportFieldsButton = QPushButton(self.resultsTab)
        self.exportFieldsButton.setObjectName(u"exportFieldsButton")
        self.exportFieldsButton.setEnabled(False)

        self.resultButtons.addWidget(self.exportFieldsButton)

        self.plotWindowsButton = QPushButton(self.resultsTab)
        self.plotWindowsButton.setObjectName(u"plotWindowsButton")
        self.plotWindowsButton.setEnabled(False)

        self.resultButtons.addWidget(self.plotWindowsButton)

        self.openFolderButton = QPushButton(self.resultsTab)
        self.openFolderButton.setObjectName(u"openFolderButton")
        self.openFolderButton.setEnabled(False)

        self.resultButtons.addWidget(self.openFolderButton)


        self.resultsLayout.addLayout(self.resultButtons)

        self.resultsSpacer = QSpacerItem(20, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)

        self.resultsLayout.addItem(self.resultsSpacer)

        self.sideTabs.addTab(self.resultsTab, "")
        self.splitter.addWidget(self.sideTabs)
        self.viewTabs = QTabWidget(self.splitter)
        self.viewTabs.setObjectName(u"viewTabs")
        sizePolicy2 = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        sizePolicy2.setHorizontalStretch(1)
        sizePolicy2.setVerticalStretch(0)
        sizePolicy2.setHeightForWidth(self.viewTabs.sizePolicy().hasHeightForWidth())
        self.viewTabs.setSizePolicy(sizePolicy2)
        self.viewTabs.setDocumentMode(True)
        self.sceneTab = QWidget()
        self.sceneTab.setObjectName(u"sceneTab")
        self.sceneTabLayout = QVBoxLayout(self.sceneTab)
        self.sceneTabLayout.setObjectName(u"sceneTabLayout")
        self.sceneTabLayout.setContentsMargins(0, 0, 0, 0)
        self.viewPort = QWidget(self.sceneTab)
        self.viewPort.setObjectName(u"viewPort")
        sizePolicy3 = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        sizePolicy3.setHorizontalStretch(0)
        sizePolicy3.setVerticalStretch(1)
        sizePolicy3.setHeightForWidth(self.viewPort.sizePolicy().hasHeightForWidth())
        self.viewPort.setSizePolicy(sizePolicy3)

        self.sceneTabLayout.addWidget(self.viewPort)

        self.viewTabs.addTab(self.sceneTab, "")
        self.convergenceTab = QWidget()
        self.convergenceTab.setObjectName(u"convergenceTab")
        self.convergenceTabLayout = QVBoxLayout(self.convergenceTab)
        self.convergenceTabLayout.setObjectName(u"convergenceTabLayout")
        self.convergencePlot = QWidget(self.convergenceTab)
        self.convergencePlot.setObjectName(u"convergencePlot")
        sizePolicy3.setHeightForWidth(self.convergencePlot.sizePolicy().hasHeightForWidth())
        self.convergencePlot.setSizePolicy(sizePolicy3)

        self.convergenceTabLayout.addWidget(self.convergencePlot)

        self.viewTabs.addTab(self.convergenceTab, "")
        self.slicesTab = QWidget()
        self.slicesTab.setObjectName(u"slicesTab")
        self.slicesTabLayout = QVBoxLayout(self.slicesTab)
        self.slicesTabLayout.setObjectName(u"slicesTabLayout")
        self.sliceControls = QHBoxLayout()
        self.sliceControls.setObjectName(u"sliceControls")
        self.slicePlaneLabel = QLabel(self.slicesTab)
        self.slicePlaneLabel.setObjectName(u"slicePlaneLabel")

        self.sliceControls.addWidget(self.slicePlaneLabel)

        self.slicePlane = QComboBox(self.slicesTab)
        self.slicePlane.setObjectName(u"slicePlane")

        self.sliceControls.addWidget(self.slicePlane)

        self.sliceColormapLabel = QLabel(self.slicesTab)
        self.sliceColormapLabel.setObjectName(u"sliceColormapLabel")

        self.sliceControls.addWidget(self.sliceColormapLabel)

        self.sliceColormap = QComboBox(self.slicesTab)
        self.sliceColormap.addItem("")
        self.sliceColormap.addItem("")
        self.sliceColormap.addItem("")
        self.sliceColormap.addItem("")
        self.sliceColormap.addItem("")
        self.sliceColormap.addItem("")
        self.sliceColormap.setObjectName(u"sliceColormap")

        self.sliceControls.addWidget(self.sliceColormap)

        self.sliceOutside = QCheckBox(self.slicesTab)
        self.sliceOutside.setObjectName(u"sliceOutside")
        self.sliceOutside.setChecked(True)

        self.sliceControls.addWidget(self.sliceOutside)

        self.sliceInfo = QLabel(self.slicesTab)
        self.sliceInfo.setObjectName(u"sliceInfo")
        sizePolicy1.setHeightForWidth(self.sliceInfo.sizePolicy().hasHeightForWidth())
        self.sliceInfo.setSizePolicy(sizePolicy1)

        self.sliceControls.addWidget(self.sliceInfo)

        self.computeSlicesButton = QPushButton(self.slicesTab)
        self.computeSlicesButton.setObjectName(u"computeSlicesButton")
        self.computeSlicesButton.setEnabled(False)

        self.sliceControls.addWidget(self.computeSlicesButton)


        self.slicesTabLayout.addLayout(self.sliceControls)

        self.sliceScaleControls = QHBoxLayout()
        self.sliceScaleControls.setObjectName(u"sliceScaleControls")
        self.sliceScaleLabel = QLabel(self.slicesTab)
        self.sliceScaleLabel.setObjectName(u"sliceScaleLabel")

        self.sliceScaleControls.addWidget(self.sliceScaleLabel)

        self.sliceScale = QComboBox(self.slicesTab)
        self.sliceScale.addItem("")
        self.sliceScale.addItem("")
        self.sliceScale.setObjectName(u"sliceScale")

        self.sliceScaleControls.addWidget(self.sliceScale)

        self.sliceLogFactorLabel = QLabel(self.slicesTab)
        self.sliceLogFactorLabel.setObjectName(u"sliceLogFactorLabel")

        self.sliceScaleControls.addWidget(self.sliceLogFactorLabel)

        self.sliceLogFactor = QDoubleSpinBox(self.slicesTab)
        self.sliceLogFactor.setObjectName(u"sliceLogFactor")

        self.sliceScaleControls.addWidget(self.sliceLogFactor)

        self.sliceRangeLabel = QLabel(self.slicesTab)
        self.sliceRangeLabel.setObjectName(u"sliceRangeLabel")

        self.sliceScaleControls.addWidget(self.sliceRangeLabel)

        self.sliceAutoRange = QCheckBox(self.slicesTab)
        self.sliceAutoRange.setObjectName(u"sliceAutoRange")
        self.sliceAutoRange.setChecked(True)

        self.sliceScaleControls.addWidget(self.sliceAutoRange)

        self.sliceMin = QDoubleSpinBox(self.slicesTab)
        self.sliceMin.setObjectName(u"sliceMin")
        self.sliceMin.setEnabled(False)

        self.sliceScaleControls.addWidget(self.sliceMin)

        self.sliceMax = QDoubleSpinBox(self.slicesTab)
        self.sliceMax.setObjectName(u"sliceMax")
        self.sliceMax.setEnabled(False)

        self.sliceScaleControls.addWidget(self.sliceMax)

        self.sliceRangeUnit = QLabel(self.slicesTab)
        self.sliceRangeUnit.setObjectName(u"sliceRangeUnit")

        self.sliceScaleControls.addWidget(self.sliceRangeUnit)

        self.sliceScaleSpacer = QSpacerItem(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.sliceScaleControls.addItem(self.sliceScaleSpacer)


        self.slicesTabLayout.addLayout(self.sliceScaleControls)

        self.slicesPlot = QWidget(self.slicesTab)
        self.slicesPlot.setObjectName(u"slicesPlot")
        sizePolicy3.setHeightForWidth(self.slicesPlot.sizePolicy().hasHeightForWidth())
        self.slicesPlot.setSizePolicy(sizePolicy3)

        self.slicesTabLayout.addWidget(self.slicesPlot)

        self.viewTabs.addTab(self.slicesTab, "")
        self.electrodesTab = QWidget()
        self.electrodesTab.setObjectName(u"electrodesTab")
        self.electrodesTabLayout = QVBoxLayout(self.electrodesTab)
        self.electrodesTabLayout.setObjectName(u"electrodesTabLayout")
        self.electrodesPlot = QWidget(self.electrodesTab)
        self.electrodesPlot.setObjectName(u"electrodesPlot")
        sizePolicy3.setHeightForWidth(self.electrodesPlot.sizePolicy().hasHeightForWidth())
        self.electrodesPlot.setSizePolicy(sizePolicy3)

        self.electrodesTabLayout.addWidget(self.electrodesPlot)

        self.viewTabs.addTab(self.electrodesTab, "")
        self.splitter.addWidget(self.viewTabs)

        self.centralLayout.addWidget(self.splitter)

        MainWindow.setCentralWidget(self.centralwidget)
        self.menubar = QMenuBar(MainWindow)
        self.menubar.setObjectName(u"menubar")
        self.menuFile = QMenu(self.menubar)
        self.menuFile.setObjectName(u"menuFile")
        self.menuEdit = QMenu(self.menubar)
        self.menuEdit.setObjectName(u"menuEdit")
        self.menuMode = QMenu(self.menubar)
        self.menuMode.setObjectName(u"menuMode")
        self.menuView = QMenu(self.menubar)
        self.menuView.setObjectName(u"menuView")
        self.menuRun = QMenu(self.menubar)
        self.menuRun.setObjectName(u"menuRun")
        self.menuHelp = QMenu(self.menubar)
        self.menuHelp.setObjectName(u"menuHelp")
        MainWindow.setMenuBar(self.menubar)
        self.mainToolBar = QToolBar(MainWindow)
        self.mainToolBar.setObjectName(u"mainToolBar")
        self.mainToolBar.setMovable(False)
        self.mainToolBar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        MainWindow.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.mainToolBar)
        self.statusbar = QStatusBar(MainWindow)
        self.statusbar.setObjectName(u"statusbar")
        MainWindow.setStatusBar(self.statusbar)

        self.menubar.addAction(self.menuFile.menuAction())
        self.menubar.addAction(self.menuEdit.menuAction())
        self.menubar.addAction(self.menuMode.menuAction())
        self.menubar.addAction(self.menuView.menuAction())
        self.menubar.addAction(self.menuRun.menuAction())
        self.menubar.addAction(self.menuHelp.menuAction())
        self.menuFile.addAction(self.actionOpenProject)
        self.menuFile.addAction(self.actionNewProject)
        self.menuFile.addAction(self.actionCopyProject)
        self.menuFile.addSeparator()
        self.menuFile.addAction(self.actionNewSetup)
        self.menuFile.addAction(self.actionOpenSetup)
        self.menuFile.addAction(self.actionSaveSetup)
        self.menuFile.addAction(self.actionSaveSetupAs)
        self.menuFile.addSeparator()
        self.menuFile.addAction(self.actionOpenIndex)
        self.menuFile.addAction(self.actionSaveIndexAs)
        self.menuFile.addSeparator()
        self.menuFile.addAction(self.actionOpenResult)
        self.menuFile.addAction(self.actionExportFields)
        self.menuFile.addAction(self.actionSaveImage)
        self.menuFile.addAction(self.actionExportMatlab)
        self.menuFile.addSeparator()
        self.menuFile.addAction(self.actionQuit)
        self.menuEdit.addAction(self.actionUndo)
        self.menuEdit.addAction(self.actionRedo)
        self.menuEdit.addSeparator()
        self.menuEdit.addAction(self.actionSettings)
        self.menuMode.addAction(self.actionModeTMS)
        self.menuMode.addAction(self.actionModeTDCS)
        self.menuView.addAction(self.actionViewTop)
        self.menuView.addAction(self.actionViewBottom)
        self.menuView.addAction(self.actionViewFront)
        self.menuView.addAction(self.actionViewBack)
        self.menuView.addAction(self.actionViewLeft)
        self.menuView.addAction(self.actionViewRight)
        self.menuView.addSeparator()
        self.menuView.addAction(self.actionResetView)
        self.menuView.addAction(self.actionSetCameraView)
        self.menuView.addAction(self.actionShowCameraReadout)
        self.menuView.addSeparator()
        self.menuView.addAction(self.actionNormalOrientation)
        self.menuView.addAction(self.actionTriangleEdges)
        self.menuRun.addAction(self.actionRun)
        self.menuRun.addSeparator()
        self.menuRun.addAction(self.actionSphere)
        self.menuRun.addAction(self.actionDipole)
        self.menuHelp.addAction(self.actionViewerHelp)
        self.menuHelp.addAction(self.actionAbout)
        self.mainToolBar.addAction(self.actionModeTMS)
        self.mainToolBar.addAction(self.actionModeTDCS)
        self.mainToolBar.addSeparator()
        self.mainToolBar.addAction(self.actionOpenSetup)
        self.mainToolBar.addAction(self.actionSaveSetup)
        self.mainToolBar.addSeparator()
        self.mainToolBar.addAction(self.actionUndo)
        self.mainToolBar.addAction(self.actionRedo)
        self.mainToolBar.addSeparator()
        self.mainToolBar.addAction(self.actionViewTop)
        self.mainToolBar.addAction(self.actionViewBottom)
        self.mainToolBar.addAction(self.actionViewFront)
        self.mainToolBar.addAction(self.actionViewBack)
        self.mainToolBar.addAction(self.actionViewLeft)
        self.mainToolBar.addAction(self.actionViewRight)
        self.mainToolBar.addAction(self.actionResetView)
        self.mainToolBar.addSeparator()
        self.mainToolBar.addAction(self.actionSaveImage)
        self.mainToolBar.addSeparator()
        self.mainToolBar.addAction(self.actionRun)

        self.retranslateUi(MainWindow)

        self.sideTabs.setCurrentIndex(0)
        self.stimStack.setCurrentIndex(0)
        self.viewTabs.setCurrentIndex(0)


        QMetaObject.connectSlotsByName(MainWindow)
    # setupUi

    def retranslateUi(self, MainWindow):
        MainWindow.setWindowTitle(QCoreApplication.translate("MainWindow", u"BEM-FMM", None))
        self.actionNewSetup.setText(QCoreApplication.translate("MainWindow", u"&New setup", None))
#if QT_CONFIG(shortcut)
        self.actionNewSetup.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+N", None))
#endif // QT_CONFIG(shortcut)
        self.actionOpenSetup.setText(QCoreApplication.translate("MainWindow", u"&Open setup...", None))
#if QT_CONFIG(shortcut)
        self.actionOpenSetup.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+O", None))
#endif // QT_CONFIG(shortcut)
        self.actionSaveSetup.setText(QCoreApplication.translate("MainWindow", u"&Save setup", None))
#if QT_CONFIG(shortcut)
        self.actionSaveSetup.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+S", None))
#endif // QT_CONFIG(shortcut)
        self.actionSaveSetupAs.setText(QCoreApplication.translate("MainWindow", u"Save setup &as...", None))
#if QT_CONFIG(shortcut)
        self.actionSaveSetupAs.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+Shift+S", None))
#endif // QT_CONFIG(shortcut)
        self.actionOpenProject.setText(QCoreApplication.translate("MainWindow", u"Open &project...", None))
        self.actionNewProject.setText(QCoreApplication.translate("MainWindow", u"New project from surfaces...", None))
        self.actionCopyProject.setText(QCoreApplication.translate("MainWindow", u"Copy project...", None))
        self.actionOpenIndex.setText(QCoreApplication.translate("MainWindow", u"Open tissue &index...", None))
        self.actionSaveIndexAs.setText(QCoreApplication.translate("MainWindow", u"Save tissue index as...", None))
        self.actionOpenResult.setText(QCoreApplication.translate("MainWindow", u"Open &result...", None))
#if QT_CONFIG(shortcut)
        self.actionOpenResult.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+R", None))
#endif // QT_CONFIG(shortcut)
        self.actionExportFields.setText(QCoreApplication.translate("MainWindow", u"&Export results...", None))
        self.actionSaveImage.setText(QCoreApplication.translate("MainWindow", u"Save 3D view &image...", None))
        self.actionSaveImage.setIconText(QCoreApplication.translate("MainWindow", u"Snapshot", None))
#if QT_CONFIG(tooltip)
        self.actionSaveImage.setToolTip(QCoreApplication.translate("MainWindow", u"Save the 3D view as an image", None))
#endif // QT_CONFIG(tooltip)
        self.actionExportMatlab.setText(QCoreApplication.translate("MainWindow", u"Export model to &MATLAB...", None))
        self.actionQuit.setText(QCoreApplication.translate("MainWindow", u"&Quit", None))
#if QT_CONFIG(shortcut)
        self.actionQuit.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+Q", None))
#endif // QT_CONFIG(shortcut)
        self.actionUndo.setText(QCoreApplication.translate("MainWindow", u"&Undo", None))
#if QT_CONFIG(shortcut)
        self.actionUndo.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+Z", None))
#endif // QT_CONFIG(shortcut)
        self.actionRedo.setText(QCoreApplication.translate("MainWindow", u"&Redo", None))
#if QT_CONFIG(shortcut)
        self.actionRedo.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+Shift+Z", None))
#endif // QT_CONFIG(shortcut)
        self.actionSettings.setText(QCoreApplication.translate("MainWindow", u"Se&ttings...", None))
#if QT_CONFIG(shortcut)
        self.actionSettings.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+,", None))
#endif // QT_CONFIG(shortcut)
        self.actionViewTop.setText(QCoreApplication.translate("MainWindow", u"Top", None))
        self.actionViewTop.setIconText(QCoreApplication.translate("MainWindow", u"Top", None))
        self.actionViewBottom.setText(QCoreApplication.translate("MainWindow", u"Bottom", None))
        self.actionViewBottom.setIconText(QCoreApplication.translate("MainWindow", u"Bottom", None))
        self.actionViewFront.setText(QCoreApplication.translate("MainWindow", u"Front", None))
        self.actionViewFront.setIconText(QCoreApplication.translate("MainWindow", u"Front", None))
        self.actionViewBack.setText(QCoreApplication.translate("MainWindow", u"Back", None))
        self.actionViewBack.setIconText(QCoreApplication.translate("MainWindow", u"Back", None))
        self.actionViewLeft.setText(QCoreApplication.translate("MainWindow", u"Left", None))
        self.actionViewLeft.setIconText(QCoreApplication.translate("MainWindow", u"Left", None))
        self.actionViewRight.setText(QCoreApplication.translate("MainWindow", u"Right", None))
        self.actionViewRight.setIconText(QCoreApplication.translate("MainWindow", u"Right", None))
        self.actionResetView.setText(QCoreApplication.translate("MainWindow", u"Reset view", None))
        self.actionResetView.setIconText(QCoreApplication.translate("MainWindow", u"Reset", None))
        self.actionSetCameraView.setText(QCoreApplication.translate("MainWindow", u"Set camera view...", None))
        self.actionShowCameraReadout.setText(QCoreApplication.translate("MainWindow", u"Show camera values", None))
        self.actionNormalOrientation.setText(QCoreApplication.translate("MainWindow", u"Show normal orientation", None))
#if QT_CONFIG(tooltip)
        self.actionNormalOrientation.setToolTip(QCoreApplication.translate("MainWindow", u"Color faces by the sign of their normal dotted with the radial direction from the origin. Orange is outward; pink is inward.", None))
#endif // QT_CONFIG(tooltip)
        self.actionTriangleEdges.setText(QCoreApplication.translate("MainWindow", u"Show triangle edges", None))
#if QT_CONFIG(tooltip)
        self.actionTriangleEdges.setToolTip(QCoreApplication.translate("MainWindow", u"Overlay triangle edges on the tissue surfaces in the 3D view.", None))
#endif // QT_CONFIG(tooltip)
        self.actionRun.setText(QCoreApplication.translate("MainWindow", u"Run &solver", None))
        self.actionRun.setIconText(QCoreApplication.translate("MainWindow", u"Run", None))
#if QT_CONFIG(shortcut)
        self.actionRun.setShortcut(QCoreApplication.translate("MainWindow", u"F5", None))
#endif // QT_CONFIG(shortcut)
        self.actionSphere.setText(QCoreApplication.translate("MainWindow", u"Sphere check (uniform field)", None))
        self.actionDipole.setText(QCoreApplication.translate("MainWindow", u"Dipole on skull", None))
        self.actionViewerHelp.setText(QCoreApplication.translate("MainWindow", u"3D view &keys", None))
        self.actionAbout.setText(QCoreApplication.translate("MainWindow", u"&About", None))
        self.actionModeTMS.setText(QCoreApplication.translate("MainWindow", u"TMS", None))
#if QT_CONFIG(tooltip)
        self.actionModeTMS.setToolTip(QCoreApplication.translate("MainWindow", u"Transcranial magnetic stimulation, place coils", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(shortcut)
        self.actionModeTMS.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+1", None))
#endif // QT_CONFIG(shortcut)
        self.actionModeTDCS.setText(QCoreApplication.translate("MainWindow", u"TES", None))
#if QT_CONFIG(tooltip)
        self.actionModeTDCS.setToolTip(QCoreApplication.translate("MainWindow", u"Transcranial electrical stimulation, place electrodes", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(shortcut)
        self.actionModeTDCS.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+2", None))
#endif // QT_CONFIG(shortcut)
        self.projectGroup.setTitle(QCoreApplication.translate("MainWindow", u"Project", None))
        self.projectName.setText(QCoreApplication.translate("MainWindow", u"-", None))
        self.projectSetupLabel.setText(QCoreApplication.translate("MainWindow", u"Setups", None))
#if QT_CONFIG(tooltip)
        self.projectSetups.setToolTip(QCoreApplication.translate("MainWindow", u"The setups saved in the project's setups folder", None))
#endif // QT_CONFIG(tooltip)
        self.openProjectSetupButton.setText(QCoreApplication.translate("MainWindow", u"Open", None))
#if QT_CONFIG(tooltip)
        self.openProjectButton.setToolTip(QCoreApplication.translate("MainWindow", u"Open another project", None))
#endif // QT_CONFIG(tooltip)
        self.openProjectButton.setText(QCoreApplication.translate("MainWindow", u"Open...", None))
#if QT_CONFIG(tooltip)
        self.newProjectButton.setToolTip(QCoreApplication.translate("MainWindow", u"A new project from closed surface meshes", None))
#endif // QT_CONFIG(tooltip)
        self.newProjectButton.setText(QCoreApplication.translate("MainWindow", u"New...", None))
#if QT_CONFIG(tooltip)
        self.copyProjectButton.setToolTip(QCoreApplication.translate("MainWindow", u"Copy the model and setups of this project to a new folder, to work in a read only one", None))
#endif // QT_CONFIG(tooltip)
        self.copyProjectButton.setText(QCoreApplication.translate("MainWindow", u"Copy...", None))
        self.indexGroup.setTitle(QCoreApplication.translate("MainWindow", u"Tissue index", None))
        self.openIndexButton.setText(QCoreApplication.translate("MainWindow", u"Open...", None))
        self.modelSummary.setText(QCoreApplication.translate("MainWindow", u"No model loaded", None))
        self.tissueGroup.setTitle(QCoreApplication.translate("MainWindow", u"Tissues", None))
        self.tissueHint.setText(QCoreApplication.translate("MainWindow", u"Each tissue is a closed surface. Outside is the tissue just beyond that surface, FreeSpace for air.", None))
        ___qtablewidgetitem = self.tissueTable.horizontalHeaderItem(0)
        ___qtablewidgetitem.setText(QCoreApplication.translate("MainWindow", u"Tissue", None))
        ___qtablewidgetitem1 = self.tissueTable.horizontalHeaderItem(1)
        ___qtablewidgetitem1.setText(QCoreApplication.translate("MainWindow", u"S/m", None))
        ___qtablewidgetitem2 = self.tissueTable.horizontalHeaderItem(2)
        ___qtablewidgetitem2.setText(QCoreApplication.translate("MainWindow", u"Outside", None))
        ___qtablewidgetitem3 = self.tissueTable.horizontalHeaderItem(3)
        ___qtablewidgetitem3.setText(QCoreApplication.translate("MainWindow", u"Mesh file", None))
        self.addTissueButton.setText(QCoreApplication.translate("MainWindow", u"Add...", None))
        self.removeTissueButton.setText(QCoreApplication.translate("MainWindow", u"Remove", None))
#if QT_CONFIG(tooltip)
        self.defaultConductivityButton.setToolTip(QCoreApplication.translate("MainWindow", u"Set the conductivity of every tissue in the default list, by its name", None))
#endif // QT_CONFIG(tooltip)
        self.defaultConductivityButton.setText(QCoreApplication.translate("MainWindow", u"Defaults", None))
        self.saveIndexButton.setText(QCoreApplication.translate("MainWindow", u"Save as...", None))
#if QT_CONFIG(tooltip)
        self.applyIndexButton.setToolTip(QCoreApplication.translate("MainWindow", u"Reload the model with the edited tissues", None))
#endif // QT_CONFIG(tooltip)
        self.applyIndexButton.setText(QCoreApplication.translate("MainWindow", u"Apply", None))
        self.displayGroup.setTitle(QCoreApplication.translate("MainWindow", u"Display", None))
        self.sideTabs.setTabText(self.sideTabs.indexOf(self.modelTab), QCoreApplication.translate("MainWindow", u"Model", None))
        self.coilPlacementGroup.setTitle(QCoreApplication.translate("MainWindow", u"Placement", None))
        self.coilSurfaceLabel.setText(QCoreApplication.translate("MainWindow", u"Place on", None))
#if QT_CONFIG(tooltip)
        self.coilSurfaceCombo.setToolTip(QCoreApplication.translate("MainWindow", u"Surface the coils sit above and are dragged over", None))
#endif // QT_CONFIG(tooltip)
        self.alignLabel.setText(QCoreApplication.translate("MainWindow", u"Align to", None))
#if QT_CONFIG(tooltip)
        self.alignCombo.setToolTip(QCoreApplication.translate("MainWindow", u"The coil axis follows the surface normal of this tissue when a coil is oriented, dragged or aimed", None))
#endif // QT_CONFIG(tooltip)
        self.addCoilButton.setText(QCoreApplication.translate("MainWindow", u"Add coil", None))
        self.deleteCoilButton.setText(QCoreApplication.translate("MainWindow", u"Delete", None))
        self.coilAlphaLabel.setText(QCoreApplication.translate("MainWindow", u"Opacity", None))
        self.coilEditor.setTitle(QCoreApplication.translate("MainWindow", u"Selected coil", None))
        self.coilPositionLabel.setText(QCoreApplication.translate("MainWindow", u"Position (mm)", None))
        self.coilRotationLabel.setText(QCoreApplication.translate("MainWindow", u"Rotation (deg)", None))
        self.coilTwistLabel.setText(QCoreApplication.translate("MainWindow", u"Twist (deg)", None))
#if QT_CONFIG(tooltip)
        self.coilTwist.setToolTip(QCoreApplication.translate("MainWindow", u"Rotation about the coil axis", None))
#endif // QT_CONFIG(tooltip)
        self.coilDistanceLabel.setText(QCoreApplication.translate("MainWindow", u"Distance (mm)", None))
#if QT_CONFIG(tooltip)
        self.coilDistance.setToolTip(QCoreApplication.translate("MainWindow", u"Distance from the bottom of the coil to the surface", None))
#endif // QT_CONFIG(tooltip)
        self.coilDIdtLabel.setText(QCoreApplication.translate("MainWindow", u"dI/dt (A/us)", None))
#if QT_CONFIG(tooltip)
        self.autoOrientButton.setToolTip(QCoreApplication.translate("MainWindow", u"Point the coil axis along the normal of the Align to tissue", None))
#endif // QT_CONFIG(tooltip)
        self.autoOrientButton.setText(QCoreApplication.translate("MainWindow", u"Auto orient", None))
        self.flipButton.setText(QCoreApplication.translate("MainWindow", u"Flip", None))
        self.targetLabel.setText(QCoreApplication.translate("MainWindow", u"Aim at", None))
#if QT_CONFIG(tooltip)
        self.targetCombo.setToolTip(QCoreApplication.translate("MainWindow", u"Tissue to pick the target point on", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.aimButton.setToolTip(QCoreApplication.translate("MainWindow", u"Click a point on the target tissue, then press again to move the coil above it", None))
#endif // QT_CONFIG(tooltip)
        self.aimButton.setText(QCoreApplication.translate("MainWindow", u"Pick target", None))
        self.electrodePlacementGroup.setTitle(QCoreApplication.translate("MainWindow", u"Placement", None))
        self.electrodeSurfaceLabel.setText(QCoreApplication.translate("MainWindow", u"Place on", None))
#if QT_CONFIG(tooltip)
        self.electrodeSurfaceCombo.setToolTip(QCoreApplication.translate("MainWindow", u"Surface the electrodes are imprinted on, current flows in through it", None))
#endif // QT_CONFIG(tooltip)
        self.electrodeHint.setText(QCoreApplication.translate("MainWindow", u"Click Add electrode, then click the surface to place it", None))
        self.addElectrodeButton.setText(QCoreApplication.translate("MainWindow", u"Add electrode", None))
        self.deleteElectrodeButton.setText(QCoreApplication.translate("MainWindow", u"Delete", None))
        self.electrodeAlphaLabel.setText(QCoreApplication.translate("MainWindow", u"Opacity", None))
        self.electrodeEditor.setTitle(QCoreApplication.translate("MainWindow", u"Selected electrode", None))
        self.electrodePositionLabel.setText(QCoreApplication.translate("MainWindow", u"Position (mm)", None))
        self.electrodeShapeLabel.setText(QCoreApplication.translate("MainWindow", u"Footprint", None))
        self.designElectrodeShape.setText(QCoreApplication.translate("MainWindow", u"Design...", None))
#if QT_CONFIG(tooltip)
        self.designElectrodeShape.setToolTip(QCoreApplication.translate("MainWindow", u"Create or edit a reusable custom polygon footprint", None))
#endif // QT_CONFIG(tooltip)
        self.electrodeRadiusLabel.setText(QCoreApplication.translate("MainWindow", u"Radius (mm)", None))
        self.electrodeScaleXLabel.setText(QCoreApplication.translate("MainWindow", u"Scale X (%)", None))
        self.electrodeScaleYLabel.setText(QCoreApplication.translate("MainWindow", u"Scale Y (%)", None))
        self.electrodeRotationLabel.setText(QCoreApplication.translate("MainWindow", u"Rotation (deg)", None))
        self.electrodeVoltageLabel.setText(QCoreApplication.translate("MainWindow", u"Voltage (V)", None))
        self.sideTabs.setTabText(self.sideTabs.indexOf(self.stimulationTab), QCoreApplication.translate("MainWindow", u"Stimulation", None))
        self.planeListGroup.setTitle(QCoreApplication.translate("MainWindow", u"Slice planes", None))
#if QT_CONFIG(tooltip)
        self.addPlaneButton.setToolTip(QCoreApplication.translate("MainWindow", u"Add a copy of the selected plane", None))
#endif // QT_CONFIG(tooltip)
        self.addPlaneButton.setText(QCoreApplication.translate("MainWindow", u"Add", None))
        self.removePlaneButton.setText(QCoreApplication.translate("MainWindow", u"Remove", None))
#if QT_CONFIG(tooltip)
        self.resetPlanesButton.setToolTip(QCoreApplication.translate("MainWindow", u"The planes through the model center normal to x, y and z", None))
#endif // QT_CONFIG(tooltip)
        self.resetPlanesButton.setText(QCoreApplication.translate("MainWindow", u"Defaults", None))
        self.planeEditGroup.setTitle(QCoreApplication.translate("MainWindow", u"Selected plane", None))
        self.planeOrientationLabel.setText(QCoreApplication.translate("MainWindow", u"Orientation", None))
#if QT_CONFIG(tooltip)
        self.planeYZButton.setToolTip(QCoreApplication.translate("MainWindow", u"Normal to x", None))
#endif // QT_CONFIG(tooltip)
        self.planeYZButton.setText(QCoreApplication.translate("MainWindow", u"YZ", None))
#if QT_CONFIG(tooltip)
        self.planeXZButton.setToolTip(QCoreApplication.translate("MainWindow", u"Normal to y", None))
#endif // QT_CONFIG(tooltip)
        self.planeXZButton.setText(QCoreApplication.translate("MainWindow", u"XZ", None))
#if QT_CONFIG(tooltip)
        self.planeXYButton.setToolTip(QCoreApplication.translate("MainWindow", u"Normal to z", None))
#endif // QT_CONFIG(tooltip)
        self.planeXYButton.setText(QCoreApplication.translate("MainWindow", u"XY", None))
        self.planeNormalLabel.setText(QCoreApplication.translate("MainWindow", u"Normal", None))
#if QT_CONFIG(tooltip)
        self.planeNx.setToolTip(QCoreApplication.translate("MainWindow", u"x of the normal, any length, for example 1, -1, 0 for the plane y = x", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.planeNy.setToolTip(QCoreApplication.translate("MainWindow", u"y of the normal", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.planeNz.setToolTip(QCoreApplication.translate("MainWindow", u"z of the normal", None))
#endif // QT_CONFIG(tooltip)
        self.planeOffsetLabel.setText(QCoreApplication.translate("MainWindow", u"Position", None))
#if QT_CONFIG(tooltip)
        self.planeOffsetSlider.setToolTip(QCoreApplication.translate("MainWindow", u"Moves the plane along its normal across the model", None))
#endif // QT_CONFIG(tooltip)
#if QT_CONFIG(tooltip)
        self.planeOffset.setToolTip(QCoreApplication.translate("MainWindow", u"Signed distance of the plane from the origin along its normal", None))
#endif // QT_CONFIG(tooltip)
        self.planeOffset.setSuffix(QCoreApplication.translate("MainWindow", u" mm", None))
#if QT_CONFIG(tooltip)
        self.pickPlaneButton.setToolTip(QCoreApplication.translate("MainWindow", u"Click a point on a surface in the 3D view to put the plane through it", None))
#endif // QT_CONFIG(tooltip)
        self.pickPlaneButton.setText(QCoreApplication.translate("MainWindow", u"Through a picked point", None))
        self.planesHelp.setText(QCoreApplication.translate("MainWindow", u"Drag the arrow in the 3D view to move the selected plane along its normal.", None))
        self.planeSliceInfo.setText("")
#if QT_CONFIG(tooltip)
        self.planeComputeButton.setToolTip(QCoreApplication.translate("MainWindow", u"Compute the E-field on these planes for the loaded result", None))
#endif // QT_CONFIG(tooltip)
        self.planeComputeButton.setText(QCoreApplication.translate("MainWindow", u"Compute slices", None))
        self.showPlanes.setText(QCoreApplication.translate("MainWindow", u"Show the planes on the other tabs", None))
        self.sideTabs.setTabText(self.sideTabs.indexOf(self.planesTab), QCoreApplication.translate("MainWindow", u"Planes", None))
        self.solveSummary.setText(QCoreApplication.translate("MainWindow", u"Nothing to solve yet", None))
        self.solverGroup.setTitle(QCoreApplication.translate("MainWindow", u"Solver", None))
        self.presetLabel.setText(QCoreApplication.translate("MainWindow", u"Preset", None))
#if QT_CONFIG(tooltip)
        self.presetCombo.setToolTip(QCoreApplication.translate("MainWindow", u"Fills in the solver settings below, Custom once one is changed", None))
#endif // QT_CONFIG(tooltip)
        self.numNeighborsLabel.setText(QCoreApplication.translate("MainWindow", u"Neighbor integrals", None))
#if QT_CONFIG(tooltip)
        self.numNeighbors.setToolTip(QCoreApplication.translate("MainWindow", u"Nearest facets integrated exactly for the E-field", None))
#endif // QT_CONFIG(tooltip)
        self.numNeighborsPLabel.setText(QCoreApplication.translate("MainWindow", u"Potential integrals", None))
#if QT_CONFIG(tooltip)
        self.numNeighborsP.setToolTip(QCoreApplication.translate("MainWindow", u"Nearest facets integrated exactly for the potential on electrodes", None))
#endif // QT_CONFIG(tooltip)
        self.iterationsLabel.setText(QCoreApplication.translate("MainWindow", u"Max iterations", None))
        self.relresLabel.setText(QCoreApplication.translate("MainWindow", u"Tolerance", None))
#if QT_CONFIG(tooltip)
        self.relres.setToolTip(QCoreApplication.translate("MainWindow", u"Stop when the relative residual is below this", None))
#endif // QT_CONFIG(tooltip)
        self.outputGroup.setTitle(QCoreApplication.translate("MainWindow", u"Output", None))
        self.outputDirLabel.setText(QCoreApplication.translate("MainWindow", u"Folder", None))
        self.browseOutputButton.setText(QCoreApplication.translate("MainWindow", u"Browse...", None))
        self.exportFormatLabel.setText(QCoreApplication.translate("MainWindow", u"Also export", None))
        self.exportFormat.setItemText(0, QCoreApplication.translate("MainWindow", u"none", None))
        self.exportFormat.setItemText(1, QCoreApplication.translate("MainWindow", u"mat", None))
        self.exportFormat.setItemText(2, QCoreApplication.translate("MainWindow", u"npz", None))
        self.exportFormat.setItemText(3, QCoreApplication.translate("MainWindow", u"csv", None))
        self.exportFormat.setItemText(4, QCoreApplication.translate("MainWindow", u"pkl", None))

        self.exportFieldsLabel.setText(QCoreApplication.translate("MainWindow", u"Quantities", None))
#if QT_CONFIG(tooltip)
        self.saveE.setToolTip(QCoreApplication.translate("MainWindow", u"Saved as E.<format>", None))
#endif // QT_CONFIG(tooltip)
        self.saveE.setText(QCoreApplication.translate("MainWindow", u"E-field", None))
#if QT_CONFIG(tooltip)
        self.saveEmag.setToolTip(QCoreApplication.translate("MainWindow", u"Saved as Emag.<format>", None))
#endif // QT_CONFIG(tooltip)
        self.saveEmag.setText(QCoreApplication.translate("MainWindow", u"E-field magnitude", None))
#if QT_CONFIG(tooltip)
        self.saveEn.setToolTip(QCoreApplication.translate("MainWindow", u"Saved as En.<format>", None))
#endif // QT_CONFIG(tooltip)
        self.saveEn.setText(QCoreApplication.translate("MainWindow", u"Normal E-field", None))
#if QT_CONFIG(tooltip)
        self.saveC.setToolTip(QCoreApplication.translate("MainWindow", u"Surface charge density divided by eps0 (V/m), saved as c.<format>", None))
#endif // QT_CONFIG(tooltip)
        self.saveC.setText(QCoreApplication.translate("MainWindow", u"Charge", None))
#if QT_CONFIG(tooltip)
        self.saveJn.setToolTip(QCoreApplication.translate("MainWindow", u"Saved as Jn.<format>", None))
#endif // QT_CONFIG(tooltip)
        self.saveJn.setText(QCoreApplication.translate("MainWindow", u"Normal current density", None))
#if QT_CONFIG(tooltip)
        self.savePot.setToolTip(QCoreApplication.translate("MainWindow", u"Saved as Pot.<format>", None))
#endif // QT_CONFIG(tooltip)
        self.savePot.setText(QCoreApplication.translate("MainWindow", u"Potential", None))
#if QT_CONFIG(tooltip)
        self.computeSlices.setToolTip(QCoreApplication.translate("MainWindow", u"E-field on the slice planes, shown in the Slices tab", None))
#endif // QT_CONFIG(tooltip)
        self.computeSlices.setText(QCoreApplication.translate("MainWindow", u"Compute E-field slices", None))
        self.runButton.setText(QCoreApplication.translate("MainWindow", u"Run", None))
        self.cancelButton.setText(QCoreApplication.translate("MainWindow", u"Cancel", None))
        self.stageLabel.setText(QCoreApplication.translate("MainWindow", u"Idle", None))
        self.sideTabs.setTabText(self.sideTabs.indexOf(self.solveTab), QCoreApplication.translate("MainWindow", u"Solve", None))
        self.runGroup.setTitle(QCoreApplication.translate("MainWindow", u"Run", None))
        self.resultKindLabel.setText(QCoreApplication.translate("MainWindow", u"Type", None))
        self.resultKind.setText(QCoreApplication.translate("MainWindow", u"-", None))
        self.resultCreatedLabel.setText(QCoreApplication.translate("MainWindow", u"Created", None))
        self.resultCreated.setText(QCoreApplication.translate("MainWindow", u"-", None))
        self.resultConvergenceLabel.setText(QCoreApplication.translate("MainWindow", u"Convergence", None))
        self.resultConvergence.setText(QCoreApplication.translate("MainWindow", u"-", None))
        self.resultFolderLabel.setText(QCoreApplication.translate("MainWindow", u"Folder", None))
        self.resultFolder.setText(QCoreApplication.translate("MainWindow", u"-", None))
        self.showGroup.setTitle(QCoreApplication.translate("MainWindow", u"Display solution", None))
        self.resultFieldLabel.setText(QCoreApplication.translate("MainWindow", u"Quantity", None))
        self.resultTissueLabel.setText(QCoreApplication.translate("MainWindow", u"Tissues", None))
        self.resultColormapLabel.setText(QCoreApplication.translate("MainWindow", u"Colormap", None))
        self.resultColormap.setItemText(0, QCoreApplication.translate("MainWindow", u"jet", None))
        self.resultColormap.setItemText(1, QCoreApplication.translate("MainWindow", u"viridis", None))
        self.resultColormap.setItemText(2, QCoreApplication.translate("MainWindow", u"plasma", None))
        self.resultColormap.setItemText(3, QCoreApplication.translate("MainWindow", u"hot", None))
        self.resultColormap.setItemText(4, QCoreApplication.translate("MainWindow", u"RdBu_r", None))

        self.resultRangeLabel.setText(QCoreApplication.translate("MainWindow", u"Range", None))
#if QT_CONFIG(tooltip)
        self.autoRange.setToolTip(QCoreApplication.translate("MainWindow", u"Use the 0.5th and 99.5th percentiles", None))
#endif // QT_CONFIG(tooltip)
        self.autoRange.setText(QCoreApplication.translate("MainWindow", u"Auto", None))
#if QT_CONFIG(tooltip)
        self.rangeLowPercentile.setToolTip(QCoreApplication.translate("MainWindow", u"Lower color limit percentile (0\u2013100)", None))
#endif // QT_CONFIG(tooltip)
        self.rangeLowValue.setText("")
#if QT_CONFIG(tooltip)
        self.rangeHighPercentile.setToolTip(QCoreApplication.translate("MainWindow", u"Upper color limit percentile (0\u2013100)", None))
#endif // QT_CONFIG(tooltip)
        self.rangeHighValue.setText("")
        self.showResultButton.setText(QCoreApplication.translate("MainWindow", u"Show in 3D view", None))
#if QT_CONFIG(tooltip)
        self.showItemsCheck.setToolTip(QCoreApplication.translate("MainWindow", u"Draw the coils or electrodes over the result", None))
#endif // QT_CONFIG(tooltip)
        self.showItemsCheck.setText(QCoreApplication.translate("MainWindow", u"Show coils", None))
        self.electrodeResultGroup.setTitle(QCoreApplication.translate("MainWindow", u"Electrodes", None))
        ___qtablewidgetitem4 = self.electrodeTable.horizontalHeaderItem(0)
        ___qtablewidgetitem4.setText(QCoreApplication.translate("MainWindow", u"Electrode", None))
        ___qtablewidgetitem5 = self.electrodeTable.horizontalHeaderItem(1)
        ___qtablewidgetitem5.setText(QCoreApplication.translate("MainWindow", u"Set (V)", None))
        ___qtablewidgetitem6 = self.electrodeTable.horizontalHeaderItem(2)
        ___qtablewidgetitem6.setText(QCoreApplication.translate("MainWindow", u"Solved (V)", None))
        ___qtablewidgetitem7 = self.electrodeTable.horizontalHeaderItem(3)
        ___qtablewidgetitem7.setText(QCoreApplication.translate("MainWindow", u"Current (mA)", None))
        self.electrodeSummary.setText("")
        self.exportFieldsButton.setText(QCoreApplication.translate("MainWindow", u"Export results...", None))
#if QT_CONFIG(tooltip)
        self.plotWindowsButton.setToolTip(QCoreApplication.translate("MainWindow", u"Opens this result in the plot windows of bemfmm show, outside this window. The tabs next to the 3D view show the same plots", None))
#endif // QT_CONFIG(tooltip)
        self.plotWindowsButton.setText(QCoreApplication.translate("MainWindow", u"Open in separate windows", None))
        self.openFolderButton.setText(QCoreApplication.translate("MainWindow", u"Open folder", None))
        self.sideTabs.setTabText(self.sideTabs.indexOf(self.resultsTab), QCoreApplication.translate("MainWindow", u"Results", None))
        self.viewTabs.setTabText(self.viewTabs.indexOf(self.sceneTab), QCoreApplication.translate("MainWindow", u"3D view", None))
        self.viewTabs.setTabText(self.viewTabs.indexOf(self.convergenceTab), QCoreApplication.translate("MainWindow", u"Convergence", None))
        self.slicePlaneLabel.setText(QCoreApplication.translate("MainWindow", u"Plane", None))
        self.sliceColormapLabel.setText(QCoreApplication.translate("MainWindow", u"Colormap", None))
        self.sliceColormap.setItemText(0, QCoreApplication.translate("MainWindow", u"viridis", None))
        self.sliceColormap.setItemText(1, QCoreApplication.translate("MainWindow", u"plasma", None))
        self.sliceColormap.setItemText(2, QCoreApplication.translate("MainWindow", u"inferno", None))
        self.sliceColormap.setItemText(3, QCoreApplication.translate("MainWindow", u"cividis", None))
        self.sliceColormap.setItemText(4, QCoreApplication.translate("MainWindow", u"hot", None))
        self.sliceColormap.setItemText(5, QCoreApplication.translate("MainWindow", u"jet", None))

#if QT_CONFIG(tooltip)
        self.sliceOutside.setToolTip(QCoreApplication.translate("MainWindow", u"Also show the field in the air around the head", None))
#endif // QT_CONFIG(tooltip)
        self.sliceOutside.setText(QCoreApplication.translate("MainWindow", u"Show outside the head", None))
        self.sliceInfo.setText("")
#if QT_CONFIG(tooltip)
        self.computeSlicesButton.setToolTip(QCoreApplication.translate("MainWindow", u"Compute the E-field on the slice planes set in the Planes tab", None))
#endif // QT_CONFIG(tooltip)
        self.computeSlicesButton.setText(QCoreApplication.translate("MainWindow", u"Compute slices", None))
        self.sliceScaleLabel.setText(QCoreApplication.translate("MainWindow", u"Scale", None))
        self.sliceScale.setItemText(0, QCoreApplication.translate("MainWindow", u"Log", None))
        self.sliceScale.setItemText(1, QCoreApplication.translate("MainWindow", u"Linear", None))

#if QT_CONFIG(tooltip)
        self.sliceScale.setToolTip(QCoreApplication.translate("MainWindow", u"Log spreads out the low values, linear shows the field as it is", None))
#endif // QT_CONFIG(tooltip)
        self.sliceLogFactorLabel.setText(QCoreApplication.translate("MainWindow", u"Log factor", None))
#if QT_CONFIG(tooltip)
        self.sliceLogFactor.setToolTip(QCoreApplication.translate("MainWindow", u"Values below about this fraction of the highest one are spread out, smaller spreads out more", None))
#endif // QT_CONFIG(tooltip)
        self.sliceRangeLabel.setText(QCoreApplication.translate("MainWindow", u"Range", None))
#if QT_CONFIG(tooltip)
        self.sliceAutoRange.setToolTip(QCoreApplication.translate("MainWindow", u"Each slice uses the range of the field on the tissue it was computed for", None))
#endif // QT_CONFIG(tooltip)
        self.sliceAutoRange.setText(QCoreApplication.translate("MainWindow", u"Auto", None))
        self.sliceRangeUnit.setText(QCoreApplication.translate("MainWindow", u"V/m", None))
        self.viewTabs.setTabText(self.viewTabs.indexOf(self.slicesTab), QCoreApplication.translate("MainWindow", u"Slices", None))
        self.viewTabs.setTabText(self.viewTabs.indexOf(self.electrodesTab), QCoreApplication.translate("MainWindow", u"Electrodes", None))
        self.menuFile.setTitle(QCoreApplication.translate("MainWindow", u"&File", None))
        self.menuEdit.setTitle(QCoreApplication.translate("MainWindow", u"&Edit", None))
        self.menuMode.setTitle(QCoreApplication.translate("MainWindow", u"&Mode", None))
        self.menuView.setTitle(QCoreApplication.translate("MainWindow", u"&View", None))
        self.menuRun.setTitle(QCoreApplication.translate("MainWindow", u"&Run", None))
        self.menuHelp.setTitle(QCoreApplication.translate("MainWindow", u"&Help", None))
        self.mainToolBar.setWindowTitle(QCoreApplication.translate("MainWindow", u"Main toolbar", None))
    # retranslateUi

