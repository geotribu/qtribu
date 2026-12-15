#! python3  # noqa: E265

"""
    Form to submit a news for a GeoRDP.
TODO: markdown highlight https://github.com/rupeshk/MarkdownHighlighter/blob/master/editor.py
https://github.com/baudren/NoteOrganiser/blob/devel/noteorganiser/syntax.py
"""

# standard
from functools import partial
from pathlib import Path
from typing import Optional, Union
from urllib.parse import quote, urlencode, urlparse

# PyQGIS
from qgis.core import Qgis, QgsApplication
from qgis.PyQt import uic
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QIcon, QPalette
from qgis.PyQt.QtWidgets import QDialog, QDialogButtonBox, QWidget

# plugin
from qtribu.__about__ import __title__, __version__
from qtribu.constants import (
    GEORDP_NEWS_CATEGORIES,
    GEORDP_NEWS_ICONS,
    ICON_GEORDP,
    LOCAL_CDN_PATH,
    RDP_ISSUE_FORM_NAME,
    SOURCE_REPOSITORY_URL,
    GeotribuImage,
    contribution_guides_base_url,
)
from qtribu.gui.gui_commons import set_widget_invalid
from qtribu.gui.wdg_authoring import AuthoringWidget
from qtribu.gui.wdg_editing_compliance import EditingPolicyWidget
from qtribu.toolbelt import NetworkRequestsManager, PlgLogger, PlgOptionsManager
from qtribu.toolbelt.commons import open_url_in_browser


class RdpNewsForm(QDialog):
    """QDialog form to submit a news to a next GeoRDP."""

    # type hints for sub-widgets
    wdg_author: AuthoringWidget
    wdg_editing_compliance: EditingPolicyWidget

    def __init__(self, parent: Optional[QWidget] = None):
        """Constructor.

        :param parent: parent widget or application
        :type parent: QWidget
        """
        super().__init__(parent)
        uic.loadUi(Path(__file__).parent / f"{Path(__file__).stem}.ui", self)

        self.log = PlgLogger().log
        self.plg_settings = PlgOptionsManager()
        self.qntwk = NetworkRequestsManager()

        # initialize GUI
        self.initGui()

    def initGui(self) -> None:
        """Initialize GUI elements."""

        # custom icon
        self.setWindowIcon(ICON_GEORDP)

        # title
        self.lne_title.textChanged.connect(self.auto_preview)

        # populate combobox of news category
        self.cbb_category.addItem("", None)
        for rdp_category in GEORDP_NEWS_CATEGORIES:
            self.cbb_category.addItem(rdp_category.name, rdp_category)
            self.cbb_category.setItemData(
                rdp_category.order - 1,
                rdp_category.description,
                Qt.ItemDataRole.ToolTipRole,
            )

        # icon combobox
        self.cbb_icon_populate()
        self.cbb_icon.textActivated.connect(self.cbb_icon_selected)

        # connect preview button
        self.btn_preview.setIcon(
            QIcon(QgsApplication.iconPath("mActionShowAllLayersGray.svg"))
        )
        self.btn_preview.clicked.connect(self.generate_preview)
        # read-only look from the QGIS theme (window colour instead of input base)
        self.txt_preview.viewport().setBackgroundRole(QPalette.ColorRole.Window)

        self.txt_body.textChanged.connect(self.auto_preview)

        # connect standard buttons
        self.btn_box.helpRequested.connect(
            partial(
                open_url_in_browser,
                f"{contribution_guides_base_url}rdp/add_news/",
            )
        )
        self.btn_box.button(QDialogButtonBox.StandardButton.Ok).clicked.connect(
            self.on_btn_submit
        )
        self.btn_box.button(QDialogButtonBox.StandardButton.Ok).setDefault(True)
        self.btn_box.button(QDialogButtonBox.StandardButton.Ok).setText(
            self.tr("Submit")
        )

        # custom sub-widget
        self.wdg_editing_compliance.lbl_license_article.setEnabled(False)
        self.wdg_editing_compliance.cbb_license_article.setEnabled(False)
        self.wdg_editing_compliance.append_transparency_details(
            self.tr("\n If not, I give some details in the comment area.")
        )

    @property
    def issue_form_url(self) -> str:
        """Get Github issue form base URL.

        :return: issue form base URL
        :rtype: str
        """
        return f"{SOURCE_REPOSITORY_URL}issues/new?&template={RDP_ISSUE_FORM_NAME}"

    def cbb_icon_populate(self) -> None:
        """Populate combobox of news icons."""
        # save current index
        current_item_idx = self.cbb_icon.currentIndex()

        # clear
        self.cbb_icon.clear()

        # populate
        self.cbb_icon.addItem("", None)
        for rdp_icon in GEORDP_NEWS_ICONS:
            if rdp_icon.kind != "icon":
                continue

            if rdp_icon.local_path().is_file():
                self.cbb_icon.addItem(
                    QIcon(str(rdp_icon.local_path().resolve())), rdp_icon.name, rdp_icon
                )
            else:
                self.cbb_icon.addItem(rdp_icon.name, rdp_icon)

            # icon tooltip
            self.cbb_icon.setItemData(
                GEORDP_NEWS_ICONS.index(rdp_icon) + 1,
                rdp_icon.description,
                Qt.ItemDataRole.ToolTipRole,
            )

        # restore current index
        self.cbb_icon.setCurrentIndex(current_item_idx)

    def cbb_icon_selected(self) -> None:
        """Download selected icon locally if it doesn't exist already."""
        selected_icon: GeotribuImage = self.cbb_icon.currentData()
        if not selected_icon:
            return

        icon_local_path = selected_icon.local_path()
        if not icon_local_path.is_file():
            self.log(
                message=f"Icon doesn't exist locally: {icon_local_path}",
                log_level=Qgis.MessageLevel.NoLevel,
            )
            icon_local_path.parent.mkdir(parents=True, exist_ok=True)
            self.qntwk.download_file_to(
                remote_url=selected_icon.url,
                local_path=str(icon_local_path.resolve()),
            )
            # repopulate combobox to get updated items icons
            self.cbb_icon_populate()

        self.auto_preview()

    def auto_preview(self) -> None:
        """To be connected to input widgets. Triggers the preview if the related
        checkbox is checked.
        """
        if self.chb_auto_preview.isChecked():
            self.generate_preview()

    def generate_preview(self) -> None:
        """Render news in the preview area."""
        # title
        md_txt: str = f"### {self.lne_title.text()}\n"

        # icon
        selected_icon: GeotribuImage = self.cbb_icon.currentData()
        if selected_icon:
            icon_remote_url_parsed = urlparse(selected_icon.url)
            icon_local_path = Path(LOCAL_CDN_PATH / icon_remote_url_parsed.path[1:])
            md_txt += f"\n![selected_icon.description]({icon_local_path})\n"
        else:
            md_txt += "\n"

        md_txt += f"\n{self.txt_body.toPlainText()}\n"

        # show it
        self.txt_preview.clear()
        self.txt_preview.setMarkdown(md_txt)

    def check_required_fields(self) -> bool:
        invalid_fields: list[QWidget] = []
        error_message = ""

        # clear the flags of a previous check
        for wdg in (
            self.cbb_category,
            self.lne_title,
            self.txt_body,
            self.wdg_editing_compliance.lbl_license_rdp,
            self.wdg_author.lne_firstname,
            self.wdg_author.lne_lastname,
            self.wdg_author.lne_email,
        ):
            set_widget_invalid(wdg, False)

        # check category
        if not self.cbb_category.currentData():
            invalid_fields.append(self.cbb_category)
            error_message += self.tr("- A category is required.\n")

        # check title
        if len(self.lne_title.text()) < 3:
            invalid_fields.append(self.lne_title)
            error_message += self.tr(
                "- A title is required, with at least 3 characters.\n"
            )

        # check body
        if len(self.txt_body.toPlainText()) < 25:
            invalid_fields.append(self.txt_body)
            error_message += self.tr(
                "- News is not long enough (25 characters at least).\n"
            )

        # check license
        if not self.wdg_editing_compliance.chb_license_rdp.isChecked():
            invalid_fields.append(self.wdg_editing_compliance.lbl_license_rdp)
            error_message += self.tr("- License must be accepted.\n")

        # check author firstname
        if len(self.wdg_author.lne_firstname.text()) < 2:
            invalid_fields.append(self.wdg_author.lne_firstname)
            error_message += self.tr(
                "- For attribution purpose, author's firstname is required.\n"
            )

        # check author lastname
        if len(self.wdg_author.lne_lastname.text()) < 2:
            invalid_fields.append(self.wdg_author.lne_lastname)
            error_message += self.tr(
                "- For attribution purpose, author's lastname is required.\n"
            )

        # check author email
        if len(self.wdg_author.lne_email.text()) < 5:
            invalid_fields.append(self.wdg_author.lne_email)
            error_message += self.tr(
                "- For attribution purpose, author's email is required.\n"
            )

        # inform
        if len(invalid_fields):
            self.log(
                parent_location=self,
                message=self.tr("Some of required fields are incorrectly filled."),
                push=True,
                log_level=Qgis.MessageLevel.Critical,
                duration=20,
                button=True,
                button_label=self.tr("See details..."),
                button_more_text=self.tr(
                    "Fields in bold must be filled. Missing fields:\n"
                )
                + error_message,
            )
            for wdg in invalid_fields:
                set_widget_invalid(wdg, True)
            return False

        return True

    def on_btn_submit(self) -> Union[bool, str, None]:
        """Check if required form fields are correctly filled and submit to Github issue
        form.

        :return: False if some check fails. True and emit accepted() signal if
            everything is ok.
        :rtype: bool
        """
        if not self.check_required_fields():
            return False

        # values are percent-encoded: user text may hold '&', '#', '+'...
        url_params: dict[str, str] = {
            "in_author_name": f"{self.wdg_author.lne_firstname.text()} "
            f"{self.wdg_author.lne_lastname.text()}",
            "in_author_mail": self.wdg_author.lne_email.text(),
            "in_author_linkedin": self.wdg_author.lne_linkedin_account.text(),
            "in_author_mastodon": self.wdg_author.lne_mastodon_account.text(),
            "in_author_bluesky": self.wdg_author.lne_bluesky_account.text(),
            "in_author_license": "true",
            "cb_author_content_relationship": str(
                self.wdg_editing_compliance.chb_transparency.isChecked()
            ),
            "dr_news_category": self.cbb_category.currentText(),
            "in_news_title": self.lne_title.text(),
            "in_news_icon": self.cbb_icon.currentText(),
            "tx_news_content": self.txt_body.toPlainText(),
            "tx_misc_comment": f"{self.txt_comment.toPlainText()} \n---\n\n"
            + self.tr("Prefilled with ")
            + f"{__title__} {__version__}",
            "title": f"[GeoRDP] {self.lne_title.text()} - {__title__} {__version__}",
        }
        completed_url: str = (
            f"{self.issue_form_url}&{urlencode(url_params, quote_via=quote)}"
        )
        self.log(
            message=f"Opening issue form: {completed_url}",
            log_level=Qgis.MessageLevel.NoLevel,
        )
        url_opened: bool = open_url_in_browser(url=completed_url)
        if url_opened:
            self.log(
                message=self.tr("Issue form URL opened in default system web browser."),
                log_level=Qgis.MessageLevel.NoLevel,
            )
            super().accept()
            return True
        else:
            self.log(
                parent_location=self,
                message=self.tr(
                    "Opening issue form URL in default system web browser failed. "
                    "Check if there is any special characters in form fields and try again."
                ),
                push=True,
                duration=10,
                log_level=Qgis.MessageLevel.Critical,
            )
            return False
