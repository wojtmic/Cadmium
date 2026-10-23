from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING, Union, Any
import java

from cadmium.ext.base import require_plugin_type, CadmiumMissingExtensionDependencyException

if TYPE_CHECKING:
    from cadmium.player import Player

_Bukkit = java.type("org.bukkit.Bukkit")
_UUID = java.type("java.util.UUID")

_VoicechatPlugin = java.type("de.maxhenkel.voicechat.api.VoicechatPlugin")
_BukkitVoicechatService = java.type("de.maxhenkel.voicechat.api.BukkitVoicechatService")
_GroupType = java.type("de.maxhenkel.voicechat.api.Group$Type")
_VoicechatConnection = java.type("de.maxhenkel.voicechat.api.VoicechatConnection")
_PlayerConnectedEvent = java.type("de.maxhenkel.voicechat.api.events.PlayerConnectedEvent")
_PlayerDisconnectedEvent = java.type("de.maxhenkel.voicechat.api.events.PlayerDisconnectedEvent")
_JoinGroupEvent = java.type("de.maxhenkel.voicechat.api.events.JoinGroupEvent")
_LeaveGroupEvent = java.type("de.maxhenkel.voicechat.api.events.LeaveGroupEvent")
_MicrophonePacketEvent = java.type("de.maxhenkel.voicechat.api.events.MicrophonePacketEvent")
_Group = java.type("de.maxhenkel.voicechat.api.Group")

def _require_voicechat_service():
    require_plugin_type("voicechat", "de.maxhenkel.voicechat.api.VoicechatPlugin")
    service = _Bukkit.getServer().getServicesManager().load(_BukkitVoicechatService)
    if service is None:
        raise CadmiumMissingExtensionDependencyException(
            "Simple Voice Chat is installed but its BukkitVoicechatService "
            "isn't available yet - it may not have finished loading."
        )
    return service

# Events

def _wrap_connection(raw_connection):
    if raw_connection is None:
        return None
    return VoicechatConnection(raw=raw_connection)

@dataclass
class VoicechatConnection:
    """Thin wrapper around a de.maxhenkel.voicechat.api.VoicechatConnection."""
    raw: Any

    @property
    def player(self) -> "Player":
        from cadmium.player import Player
        return Player(raw=_Bukkit.getPlayer(self.raw.getPlayer().getUuid()))

    @property
    def group(self) -> Union["Group", None]:
        g = self.raw.getGroup()
        return Group(raw=g) if g is not None else None

    def __repr__(self):
        return f"VoicechatConnection({self.player})"

@dataclass
class PlayerConnectedEvent:
    raw: Any

    @property
    def connection(self) -> VoicechatConnection:
        return _wrap_connection(self.raw.getConnection())

    def __repr__(self):
        return f"PlayerConnectedEvent({self.connection})"

@dataclass
class PlayerDisconnectedEvent:
    raw: Any

    @property
    def connection(self) -> VoicechatConnection:
        return _wrap_connection(self.raw.getConnection())

    def __repr__(self):
        return f"PlayerDisconnectedEvent({self.connection})"

@dataclass
class JoinGroupEvent:
    raw: Any

    @property
    def connection(self) -> VoicechatConnection:
        return _wrap_connection(self.raw.getConnection())

    @property
    def group(self) -> "Group":
        return Group(raw=self.raw.getGroup())

    def __repr__(self):
        return f"JoinGroupEvent({self.connection}, {self.group})"

@dataclass
class LeaveGroupEvent:
    raw: Any

    @property
    def connection(self) -> VoicechatConnection:
        return _wrap_connection(self.raw.getConnection())

    @property
    def group(self) -> "Group":
        return Group(raw=self.raw.getGroup())

    def __repr__(self):
        return f"LeaveGroupEvent({self.connection}, {self.group})"

@dataclass
class MicrophonePacketEvent:
    raw: Any
    _cancel_window_closed: bool = field(default=False, init=False, repr=False)

    @property
    def sender_connection(self) -> VoicechatConnection:
        return _wrap_connection(self.raw.getSenderConnection())

    def cancel(self):
        self.raw.cancel()

    def __repr__(self):
        return f"MicrophonePacketEvent({self.sender_connection})"

class VC_EVENTS(Enum):
    player_connected = "player_connected"
    player_disconnected = "player_disconnected"
    join_group = "join_group"
    leave_group = "leave_group"
    microphone_packet = "microphone_packet"

_event_classes = {
    VC_EVENTS.player_connected: PlayerConnectedEvent,
    VC_EVENTS.player_disconnected: PlayerDisconnectedEvent,
    VC_EVENTS.join_group: JoinGroupEvent,
    VC_EVENTS.leave_group: LeaveGroupEvent,
    VC_EVENTS.microphone_packet: MicrophonePacketEvent,
}

_raw_event_classes = {
    VC_EVENTS.player_connected: "de.maxhenkel.voicechat.api.events.PlayerConnectedEvent",
    VC_EVENTS.player_disconnected: "de.maxhenkel.voicechat.api.events.PlayerDisconnectedEvent",
    VC_EVENTS.join_group: "de.maxhenkel.voicechat.api.events.JoinGroupEvent",
    VC_EVENTS.leave_group: "de.maxhenkel.voicechat.api.events.LeaveGroupEvent",
    VC_EVENTS.microphone_packet: "de.maxhenkel.voicechat.api.events.MicrophonePacketEvent",
}

_vc_registry: dict[VC_EVENTS, list] = {}

def on(*events: VC_EVENTS):
    def decorator(func):
        for event in events:
            _vc_registry.setdefault(event, []).append(func)
        return func
    return decorator

def _dispatch(event: VC_EVENTS, raw):
    cls = _event_classes[event]
    obj = cls(raw)
    for handler in _vc_registry.get(event, []):
        try:
            handler(obj)
        except BaseException as e:
            _report_handler_error(event, handler, e)

def _report_handler_error(event: VC_EVENTS, handler, exc: BaseException):
    import traceback
    name = getattr(handler, "__name__", repr(handler))
    frames = traceback.extract_tb(exc.__traceback__)
    frames = [f for f in frames if "cadmium/ext/svc.py" not in f.filename]
    formatted = "".join(traceback.format_list(frames))
    formatted += f"{type(exc).__name__}: {exc}\n"
    print(f"Unhandled exception in voicechat handler '{name}' for event '{event.value}':\n{formatted}")

# Plugin registration

class _CadmiumVoicechatPlugin(_VoicechatPlugin):  # type: ignore[misc,valid-type]
    _instance = None
    _registered_with_svc = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def getPluginId(self):
        return "cadmium"

    def initialize(self, api):
        self.api = api

    def registerEvents(self, registration):
        for event, class_path in _raw_event_classes.items():
            event_class = java.type(class_path)
            registration.registerEvent(event_class, lambda raw, e=event: _dispatch(e, raw))

def _ensure_registered():
    plugin = _CadmiumVoicechatPlugin()
    if plugin._registered_with_svc:
        return plugin
    service = _require_voicechat_service()
    service.registerPlugin(plugin)
    plugin._registered_with_svc = True
    return plugin

def _api():
    """Returns the cached VoicechatApi, registering with SVC on first use."""
    plugin = _ensure_registered()
    return plugin.api


# Groups

class GroupType(Enum):
    NORMAL = "NORMAL"
    OPEN = "OPEN"
    ISOLATED = "ISOLATED"

@dataclass
class Group:
    raw: Any

    @property
    def id(self):
        return self.raw.getId()

    @property
    def name(self) -> str:
        return self.raw.getName()

    @property
    def has_password(self) -> bool:
        return self.raw.hasPassword()

    @property
    def persistent(self) -> bool:
        return self.raw.isPersistent()

    @property
    def hidden(self) -> bool:
        return self.raw.isHidden()

    @property
    def type(self) -> GroupType:
        return GroupType(self.raw.getType().name())

    def __repr__(self):
        return f"Group({self.name!r}, id={self.id})"

def create_group(name: str, *, password: str = None, persistent: bool = False, hidden: bool = False, type: GroupType = GroupType.NORMAL,) -> Group:
    """
    Creates a new voicechat group. Non-persistent groups are created once the
    first player joins them; persistent groups are created immediately.
    """
    api = _api()
    builder = (
        api.groupBuilder()
        .setName(name)
        .setPersistent(persistent)
        .setHidden(hidden)
        .setType(getattr(_GroupType, type.value))
    )
    if password is not None:
        builder = builder.setPassword(password)
    return Group(raw=builder.build())

def get_group(group_id) -> Union[Group, None]:
    """group_id may be a UUID object or its string form."""
    api = _api()
    if isinstance(group_id, str):
        group_id = _UUID.fromString(group_id)
    g = api.getGroup(group_id)
    return Group(raw=g) if g is not None else None

def get_groups() -> list[Group]:
    api = _api()
    return [Group(raw=g) for g in api.getGroups()]

def _connection_of(player: "Player") -> Union[VoicechatConnection, None]:
    api = _api()
    connection = api.getConnectionOf(player.raw.getUniqueId())
    return _wrap_connection(connection)

def join_group(player: "Player", group: Group) -> bool:
    """
    Adds player to group. Returns False if the player has no active
    voicechat connection (mod not installed / not connected) or is already
    in a group.
    """
    connection = _connection_of(player)
    if connection is None or connection.raw.getGroup() is not None:
        return False
    connection.raw.setGroup(group.raw)
    return True

def leave_group(player: "Player") -> bool:
    """Removes player from whatever group they're currently in."""
    connection = _connection_of(player)
    if connection is None or connection.raw.getGroup() is None:
        return False
    connection.raw.setGroup(None)
    return True