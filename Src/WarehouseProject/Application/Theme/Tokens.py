from dataclasses import dataclass


@dataclass(frozen=True)
class ThemeTokens:
    """Every colour, size and spacing value the interface uses.

    Style.qss refers to these by name, for example ${accent}.
    Sizes are in pixels.
    """

    # Surfaces
    background: str
    surface: str
    surface_hover: str
    border: str
    border_strong: str

    # Text
    text: str
    text_muted: str
    text_disabled: str
    text_on_accent: str

    # Accent
    accent: str
    accent_hover: str
    accent_pressed: str
    accent_soft: str

    # Status
    danger: str
    danger_hover: str
    notice: str
    notice_soft: str

    # Warehouse map
    map_occupied: str
    map_occupied_border: str
    map_empty: str
    map_empty_border: str
    map_match: str

    # Typography
    font_family: str
    font_body: int
    font_section: int
    font_title: int

    # Spacing
    space_xs: int
    space_s: int
    space_m: int
    space_l: int

    # Shape
    radius: int
    sidebar_width: int
    icon_size: int


LIGHT_THEME = ThemeTokens(
    background="#F4F6F8",
    surface="#FFFFFF",
    surface_hover="#EDF0F3",
    border="#D9DEE4",
    border_strong="#87929E",
    text="#1B2430",
    text_muted="#5B6776",
    text_disabled="#98A2AE",
    text_on_accent="#FFFFFF",
    accent="#1F5FBF",
    accent_hover="#1A52A6",
    accent_pressed="#15448B",
    accent_soft="#E4EDF9",
    danger="#B3261E",
    danger_hover="#951F18",
    notice="#7A4304",
    notice_soft="#FCEFD9",
    map_occupied="#CFE6D8",
    map_occupied_border="#3B7A57",
    map_empty="#F4F6F8",
    map_empty_border="#87929E",
    map_match="#B45309",
    font_family='"Segoe UI", "Helvetica Neue", Arial',
    font_body=13,
    font_section=16,
    font_title=22,
    space_xs=4,
    space_s=8,
    space_m=16,
    space_l=24,
    radius=6,
    sidebar_width=224,
    icon_size=20,
)
