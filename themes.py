"""
Theme definitions for SystemPulse.

Each theme is a dictionary of color tokens used to generate the stylesheet.
"""

DARK = {
    "name": "Dark",
    "window_bg": "#161616",
    "text_primary": "#e0e0e0",
    "text_secondary": "#888888",
    "text_header": "#f0f0f0",
    "text_muted": "#b0b0b0",
    "card_bg": "#1f1f1f",
    "card_hover": "#242424",
    "card_border": "#2f2f2f",
    "card_border_hover": "#3a3a3a",
    "section_bg": "#1f1f1f",
    "section_border": "#2f2f2f",
    "progress_bg": "#252525",
    "progress_border": "#333333",
    "warning_bg": "#2a1f1f",
    "warning_text": "#ff6b6b",
    "dialog_bg": "#1a1a1a",
    "accent": "#4a90e2",
    "metric_value": "#f0f0f0",
    "graph_bg": "#252525",
    "graph_grid": "#333333",

    # Tab bar colors
    "tab_bg": "#1a1a1a",
    "tab_selected_bg": "#252525",
    "tab_hover_bg": "#222222",
    "tab_text": "#b0b0b0",
    "tab_selected_text": "#ffffff",
    "tab_border": "#333333",
}

BLUE = {
    "name": "Blue",
    "window_bg": "#0d1b2a",
    "text_primary": "#b8d4e8",
    "text_secondary": "#6b8fa3",
    "text_header": "#d0e4f0",
    "text_muted": "#8fa8c0",
    "card_bg": "#162a44",
    "card_hover": "#1e3a5f",
    "card_border": "#2a4a6f",
    "card_border_hover": "#3a5a7f",
    "section_bg": "#162a44",
    "section_border": "#2a4a6f",
    "progress_bg": "#1a2f4a",
    "progress_border": "#2f4a6a",
    "warning_bg": "#3a1f2a",
    "warning_text": "#ff8a8a",
    "dialog_bg": "#0f1f38",
    "accent": "#5dade2",
    "metric_value": "#d0e4f0",
    "graph_bg": "#1e3a5f",
    "graph_grid": "#2f4a6a",

    # Tab bar colors
    "tab_bg": "#112a44",
    "tab_selected_bg": "#1e3a5f",
    "tab_hover_bg": "#162a44",
    "tab_text": "#a0c4e0",
    "tab_selected_text": "#e0f0ff",
    "tab_border": "#2a4a6f",
}

WARM = {
    "name": "Warm",
    "window_bg": "#16120f",
    "text_primary": "#c8b8a0",
    "text_secondary": "#8a7a68",
    "text_header": "#d4c4ac",
    "text_muted": "#a09080",
    "card_bg": "#221e18",
    "card_hover": "#2c2822",
    "card_border": "#3a3530",
    "card_border_hover": "#4a443d",
    "section_bg": "#221e18",
    "section_border": "#3a3530",
    "progress_bg": "#2a2620",
    "progress_border": "#3a3630",
    "warning_bg": "#3a2520",
    "warning_text": "#ff9a8a",
    "dialog_bg": "#1f1814",
    "accent": "#d4a373",
    "metric_value": "#d4c4ac",
    "graph_bg": "#2a2620",
    "graph_grid": "#3a3630",

    # Tab bar colors
    "tab_bg": "#1f1814",
    "tab_selected_bg": "#2c2822",
    "tab_hover_bg": "#25201c",
    "tab_text": "#c0a080",
    "tab_selected_text": "#f0e0c0",
    "tab_border": "#3a3530",
}

THEMES = {
    "dark": DARK,
    "blue": BLUE,
    "warm": WARM,
}

def get_theme(name: str):
    """Returns the theme dictionary. Falls back to dark."""
    return THEMES.get(name.lower(), DARK)


def get_stylesheet(theme: dict) -> str:
    """Generates the application stylesheet from a theme dictionary."""
    return f"""
        QMainWindow {{
            background-color: {theme['window_bg']};
            color: {theme['text_primary']};
        }}
        QFrame#metricCard {{
            background-color: {theme['card_bg']};
            border: 1px solid {theme['card_border']};
            border-radius: 12px;
            padding: 4px;
        }}
        QFrame#metricCard:hover {{
            background-color: {theme['card_hover']};
            border: 1px solid {theme['card_border_hover']};
        }}

        /* Common section styling used in Power, System Info, etc. */
        QFrame.section, QFrame#powerSection, QFrame#infoSection {{
            background-color: {theme['section_bg']};
            border: 1px solid {theme['section_border']};
            border-radius: 8px;
            padding: 12px;
        }}

        /* Section titles (e.g. "Battery Status", "Computer System") */
        QLabel.sectionTitle {{
            font-size: 14px;
            font-weight: 600;
            color: {theme['accent']};
            margin-bottom: 8px;
        }}

        QLabel#header {{
            font-size: 21px;
            font-weight: 600;
            color: {theme['text_header']};
            letter-spacing: 0.4px;
        }}
        QLabel#metricTitle {{
            font-size: 11px;
            font-weight: 500;
            color: {theme['text_secondary']};
            letter-spacing: 0.25px;
        }}
        QLabel#metricValue {{
            font-size: 17px;
            font-weight: 600;
            color: {theme['metric_value']};
        }}
        QProgressBar {{
            border: 1px solid {theme['progress_border']};
            border-radius: 5px;
            text-align: center;
            background-color: {theme['progress_bg']};
            height: 18px;
            color: {theme['text_primary']};
        }}
        QProgressBar::chunk {{
            background-color: {theme['accent']};
            border-radius: 4px;
        }}

        /* Warning styling (used in Startup tab) */
        QLabel.warning {{
            color: {theme['warning_text']};
            background-color: {theme['warning_bg']};
            padding: 8px 12px;
            border-radius: 6px;
            border: 1px solid {theme['warning_text']};
        }}

        /* Detail dialog background */
        QDialog {{
            background-color: {theme['dialog_bg']};
        }}

        /* Labels inside themed sections inherit readable colors (Power, System Info, etc.) */
        QFrame.section QLabel,
        QFrame#powerSection QLabel,
        QFrame#infoSection QLabel {{
            color: {theme['text_primary']};
        }}

        /* Muted / secondary text inside sections */
        QLabel#muted,
        QFrame#powerSection QLabel#muted {{
            color: {theme['text_muted']};
        }}

        /* ====================== TAB BAR ====================== */
        QTabWidget::pane {{
            border: 1px solid {theme['tab_border']};
            background-color: {theme['window_bg']};
            top: -1px;
        }}

        QTabBar::tab {{
            background-color: {theme['tab_bg']};
            color: {theme['tab_text']};
            border: 1px solid {theme['tab_border']};
            border-bottom: none;
            padding: 5px 12px;
            font-size: 12px;
            margin-right: 2px;
            min-width: 70px;
        }}

        QTabBar::tab:selected {{
            background-color: {theme['tab_selected_bg']};
            color: {theme['tab_selected_text']};
            font-weight: 600;
            border-bottom: 3px solid {theme['accent']};
            margin-bottom: -1px;
        }}

        QTabBar::tab:hover:!selected {{
            background-color: {theme['tab_hover_bg']};
        }}

        QTabBar::tab:first {{
            margin-left: 4px;
        }}

        /* ====================== TABLES ====================== */
        QTableWidget {{
            background-color: {theme['window_bg']};
            color: {theme['text_primary']};
            gridline-color: {theme['tab_border']};
            alternate-background-color: {theme['card_bg']};
            selection-background-color: {theme['accent']};
            selection-color: white;
            border: 1px solid {theme['tab_border']};
        }}

        QHeaderView::section {{
            background-color: {theme['section_bg']};
            color: {theme['text_secondary']};
            padding: 5px 8px;
            border: 1px solid {theme['tab_border']};
            font-weight: 500;
        }}

        QTableWidget::item {{
            padding: 4px;
        }}

        QTableWidget::item:selected {{
            background-color: {theme['accent']};
            color: white;
        }}
    """