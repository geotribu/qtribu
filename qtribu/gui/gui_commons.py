#! python3  # noqa: E265

"""
Common GUI utils.
"""

# standard
from typing import Optional

# PyQGIS
from qgis.PyQt.QtCore import QCoreApplication, QEvent, QObject, QRegularExpression
from qgis.PyQt.QtGui import QGuiApplication, QPalette, QRegularExpressionValidator
from qgis.PyQt.QtWidgets import QWidget


# -- VALIDATORS

# alphanumeric
_alphanum_qreg = QRegularExpression("[a-z-A-Z-0-9-_]+")
QVAL_ALPHANUM = QRegularExpressionValidator(_alphanum_qreg)

# alphanumeric extended
_alphanumx_qreg = QRegularExpression("[a-z-A-Z-0-9-_-.--]+")
QVAL_ALPHANUMX = QRegularExpressionValidator(_alphanumx_qreg)

# emails
_email_qreg = QRegularExpression(
    "\\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\\.[A-Z]{2,4}\\b",
    QRegularExpression.PatternOption.CaseInsensitiveOption,
)
QVAL_EMAIL = QRegularExpressionValidator(_email_qreg)

# URL
_url_qreg = QRegularExpression(
    r"^https?://(?:[-\w.\/]|(?:%[\da-fA-F]{2}))+",
    QRegularExpression.PatternOption.UseUnicodePropertiesOption,
)
QVAL_URL = QRegularExpressionValidator(_url_qreg)


# -- THEME


def is_dark_mode(palette: Optional[QPalette] = None) -> bool:
    """Tell whether the effective palette is dark (text lighter than background).

    The palette is the reference, not QStyleHints.colorScheme().
    QGIS theme (Night Mapping) set the application palette and leave the color scheme
    to the system's, so a dark QGIS theme on a light desktop reports Light.

    :param palette: palette to test, defaults to the application palette
    :type palette: Optional[QPalette]

    :return: True if the palette is dark
    :rtype: bool
    """
    palette = palette or QGuiApplication.palette()
    return (
        palette.color(QPalette.ColorRole.Window).lightness()
        < palette.color(QPalette.ColorRole.WindowText).lightness()
    )


# error color depending on dark/light theme
ERROR_COLOR_ON_LIGHT = "#c62828"
ERROR_COLOR_ON_DARK = "#ff8a80"


# handle case whre the them swicthes (app or system)
class _InvalidStyleUpdater(QObject):
    """Event filter re-applying the invalid style of a widget when its palette
    changes (QGIS theme switch, system light/dark switch), as Qt 6 recommends for
    application-specific colours."""

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 (Qt override)
        if event.type() == QEvent.Type.PaletteChange and isinstance(watched, QWidget):
            _apply_invalid_style_sheet(watched)
        return False


_invalid_style_updater: Optional[_InvalidStyleUpdater] = None


# -- FORM FEEDBACK --


# for invalid form fields
def _apply_invalid_style_sheet(widget: QWidget) -> None:
    """Set the invalid style sheet of a widget, with the error colour matching its
    palette. Does nothing if the style sheet is already the right one, which also
    stops the PaletteChange events that setStyleSheet may send.

    :param widget: form field
    :type widget: QWidget
    """
    color = (
        ERROR_COLOR_ON_DARK if is_dark_mode(widget.palette()) else ERROR_COLOR_ON_LIGHT
    )
    style_sheet = (
        f'{widget.metaObject().className()}[invalid="true"] '
        f"{{ border: 1px solid {color}; }}"
    )
    if widget.styleSheet() != style_sheet:
        widget.setStyleSheet(style_sheet)


def set_widget_invalid(widget: QWidget, invalid: bool) -> None:
    """Flag or unflag a form field as invalid, through the dynamic property
    'invalid' and a style sheet scoped to the widget's class (not its children).

    The error colour follows the theme (light or dark) and is updated when it changes.
    The explanation is given next to it (message bar), never by the colour alone.

    :param widget: form field to flag
    :type widget: QWidget
    :param invalid: True to flag the field, False to restore its normal look
    :type invalid: bool
    """
    global _invalid_style_updater
    if _invalid_style_updater is None:
        # parented to the application: lives as long as it, one for all widgets
        _invalid_style_updater = _InvalidStyleUpdater(QCoreApplication.instance())

    if not widget.property("invalid_style_watched"):
        widget.installEventFilter(_invalid_style_updater)
        widget.setProperty("invalid_style_watched", True)
    _apply_invalid_style_sheet(widget)

    widget.setProperty("invalid", invalid)
    # the style sheet is not re-evaluated on property change without repolish
    widget.style().unpolish(widget)
    widget.style().polish(widget)
    widget.update()
