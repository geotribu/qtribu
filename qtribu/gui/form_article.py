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
from urllib.parse import quote, urlencode

# PyQGIS
from qgis.core import Qgis
from qgis.PyQt import uic
from qgis.PyQt.QtCore import QDate
from qgis.PyQt.QtWidgets import QDialog, QDialogButtonBox, QWidget

# plugin
from qtribu.__about__ import __title__, __version__
from qtribu.constants import (
    ARTICLE_ISSUE_FORM_NAME,
    ICON_ARTICLE,
    SOURCE_REPOSITORY_URL,
    contribution_guides_base_url,
)
from qtribu.gui.gui_commons import set_widget_invalid
from qtribu.gui.wdg_authoring import AuthoringWidget
from qtribu.gui.wdg_editing_compliance import EditingPolicyWidget
from qtribu.toolbelt import NetworkRequestsManager, PlgLogger, PlgOptionsManager
from qtribu.toolbelt.commons import open_url_in_browser


class ArticleForm(QDialog):
    """QDialog form to submit an article."""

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
        self.setWindowIcon(ICON_ARTICLE)

        # connect help button
        self.btn_box.helpRequested.connect(
            partial(
                open_url_in_browser,
                f"{contribution_guides_base_url}articles/workflow/",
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
        self.wdg_editing_compliance.chb_license_rdp.setEnabled(False)
        self.wdg_editing_compliance.chb_transparency.setText(
            self.wdg_editing_compliance.chb_transparency.text()
            + self.tr("\n If not, I give some details in the comment area.")
        )

        # set the minimum proposed date to 2 weeks from
        today: QDate = QDate.currentDate()
        min_date: QDate = today.addDays(14)
        self.dte_proposed_date.setMinimumDate(min_date)

    @property
    def issue_form_url(self) -> str:
        """Get Github issue form base URL.

        :return: issue form base URL
        :rtype: str
        """
        return f"{SOURCE_REPOSITORY_URL}issues/new?&template={ARTICLE_ISSUE_FORM_NAME}"

    def check_required_fields(self) -> bool:
        invalid_fields = []
        error_message = ""

        # clear the flags of a previous check
        for wdg in (
            self.lne_title,
            self.txt_description,
            self.dte_proposed_date,
            self.wdg_author.lne_firstname,
            self.wdg_author.lne_lastname,
            self.wdg_author.lne_email,
        ):
            set_widget_invalid(wdg, False)

        # check title
        if len(self.lne_title.text()) < 3:
            invalid_fields.append(self.lne_title)
            error_message += self.tr(
                "- A title is required, with at least 3 characters.\n"
            )

        # check description
        if len(self.txt_description.toPlainText()) < 10:
            invalid_fields.append(self.txt_description)
            error_message += self.tr(
                "- The description is not long enough (10 characters at least).\n"
            )

        # check date
        if not len(self.dte_proposed_date.date().toString("dd/MM/yyyy")):
            invalid_fields.append(self.txt_description)
            error_message += self.tr("- Date has to be filled.\n")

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
                wdg.setStyleSheet("border: 1px solid red;")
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
            "cb_author_aware_ai_guidelines": str(
                self.wdg_editing_compliance.chb_genai_editing_policy.isChecked()
            ),
            "in_art_title": self.lne_title.text(),
            "in_art_date": self.dte_proposed_date.date().toString("dd/MM/yyyy"),
            "tx_art_content": self.txt_description.toPlainText(),
            "tx_misc_comment": f"{self.txt_comment.toPlainText()} \n---\n\n"
            + self.tr("Prefilled with ")
            + f"{__title__} {__version__}",
            "title": f"[Proposition] {self.lne_title.text()} - {__title__} {__version__}",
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
