"""Colors shared by the layout files and the drawings."""


def _rgb(value: str) -> tuple[float, float, float, float]:
    return (*(int(value[i : i + 2], 16) / 255 for i in (0, 2, 4)), 1.0)


BACKGROUND = _rgb("F3F5F9")
SURFACE = _rgb("FFFFFF")
SIDEBAR = _rgb("14213D")
SIDEBAR_ACTIVE = _rgb("263A63")
SIDEBAR_TEXT = _rgb("C5D0E3")
TEXT = _rgb("172033")
MUTED = _rgb("5B6679")
BORDER = _rgb("DDE3EC")
PRIMARY = _rgb("2463EB")
PRIMARY_DOWN = _rgb("1B4DB8")
SOFT = _rgb("E8EFFE")
SOFT_DOWN = _rgb("D3E0FB")
DISABLED = _rgb("A9BBDF")
FADED = _rgb("A3ADBD")
PREVIEW = _rgb("101827")
WHITE = _rgb("FFFFFF")
CLEAR = (0.0, 0.0, 0.0, 0.0)

GOOD = _rgb("168653")
BAD = _rgb("CC3D3D")

# Tip level: (background, accent)
LEVELS = {
    "good": (_rgb("E2F5EA"), GOOD),
    "info": (_rgb("E8EFFE"), PRIMARY),
    "warning": (_rgb("FFF1D6"), _rgb("9A5B00")),
}
