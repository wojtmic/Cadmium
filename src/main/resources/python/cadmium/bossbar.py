from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional
import java

if TYPE_CHECKING:
    from java_types import JBossBar, JBossBar_Color, JBossBar_Overlay, JBossBar_Flag

_BossBar = java.type("net.kyori.adventure.bossbar.BossBar")
BossBarColor = java.type("net.kyori.adventure.bossbar.BossBar$Color")
BossBarOverlay = java.type("net.kyori.adventure.bossbar.BossBar$Overlay")
BossBarFlag = java.type("net.kyori.adventure.bossbar.BossBar$Flag")


@dataclass
class BossBar:
    raw: "JBossBar"

    @property
    def title(self) -> str:
        from cadmium.utils import serialize_mini_message
        return serialize_mini_message(self.raw.name())

    @title.setter
    def title(self, value: str):
        from cadmium.utils import mm
        self.raw.name(mm(value))

    @property
    def progress(self) -> float:
        return self.raw.progress()

    @progress.setter
    def progress(self, value: float):
        self.raw.progress(value)

    @property
    def color(self) -> "JBossBar_Color":
        return self.raw.color()

    @color.setter
    def color(self, value: "JBossBar_Color"):
        self.raw.color(value)

    @property
    def overlay(self) -> "JBossBar_Overlay":
        return self.raw.overlay()

    @overlay.setter
    def overlay(self, value: "JBossBar_Overlay"):
        self.raw.overlay(value)

    def add_flag(self, flag: "JBossBar_Flag"):
        self.raw.addFlag(flag)

    def remove_flag(self, flag: "JBossBar_Flag"):
        self.raw.removeFlag(flag)

    def has_flag(self, flag: "JBossBar_Flag") -> bool:
        return self.raw.hasFlag(flag)

    def show(self, player):
        player.raw.showBossBar(self.raw)

    def hide(self, player):
        player.raw.hideBossBar(self.raw)

    def __repr__(self):
        return f"BossBar({self.title!r}, {self.progress})"


def create_bossbar(
    title: str,
    progress: float = 1.0,
    color: Optional["JBossBar_Color"] = None,
    overlay: Optional["JBossBar_Overlay"] = None,
) -> BossBar:
    from cadmium.utils import mm
    raw = _BossBar.bossBar(
        mm(title),
        progress,
        color if color is not None else BossBarColor.WHITE,
        overlay if overlay is not None else BossBarOverlay.PROGRESS,
    )
    return BossBar(raw=raw)


def bossbar_from(raw) -> BossBar | None:
    if raw is None:
        return None
    return BossBar(raw=raw)


def get_bossbar(player) -> list:
    return [bossbar_from(b) for b in player.raw.activeBossBars()]
