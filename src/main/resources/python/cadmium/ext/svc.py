"""
Simple Voice Chat integration.

    from cadmium.ext import svc

    @svc.on(svc.VC_EVENTS.join_group)
    def no_secret_club(event):
        if event.group.name == "secret" and not event.player.raw.isOp():
            event.cancel()

Voicechat events fire on Simple Voice Chat's own threads, not the server
thread. Reading state and sending messages is fine; anything that changes the
world (teleporting, editing blocks/inventories, spawning...) has to go through
``svc.run_sync(fn)``. ``microphone_packet`` and ``voice_distance`` fire for
every audio packet (~50/s per speaking player) - keep those handlers cheap.

The voice server starts a moment after the server finishes loading, so
group/connection functions raise until then. Do setup like this, which also
works after /cad reload (server_started only fires once):

    def setup():
        svc.create_group("Staff", persistent=True)

    if svc.is_available():
        setup()
    else:
        svc.on(svc.VC_EVENTS.server_started)(lambda _: setup())
"""
from __future__ import annotations

import builtins
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Any, Callable, Iterator, Union

import java

from cadmium._async import is_async_callable
from cadmium.ext.base import CadmiumMissingExtensionDependencyException

if TYPE_CHECKING:
    from cadmium.player import Player

_Bukkit = java.type("org.bukkit.Bukkit")
_UUID = java.type("java.util.UUID")
_BukkitRunnable = java.type("org.bukkit.scheduler.BukkitRunnable")
_ByteArray = java.type("byte[]")

PlayerLike = Union["Player", Any]  # cadmium Player, Bukkit Player, UUID or str UUID


# Bridge / API access

def _bridge():
    bridge = getattr(builtins, "_svc_bridge", None)
    if bridge is None:
        raise CadmiumMissingExtensionDependencyException(
            "You need to have Simple Voice Chat (voicechat) installed to use this feature! "
            "If it is installed, check the startup log for why Cadmium couldn't hook into it."
        )
    return bridge


def _api():
    api = _bridge().getApi()
    if api is None:
        raise RuntimeError(
            "Simple Voice Chat's voice server hasn't started yet. Use "
            "@svc.on(svc.VC_EVENTS.server_started) to run setup code once it's ready."
        )
    return api


def is_available() -> bool:
    """True if Simple Voice Chat is installed and its voice server is running."""
    bridge = getattr(builtins, "_svc_bridge", None)
    return bridge is not None and bridge.getApi() is not None


def _uuid_of(player: PlayerLike):
    if isinstance(player, str):
        return _UUID.fromString(player)
    raw = getattr(player, "raw", player)
    if hasattr(raw, "getUniqueId"):
        return raw.getUniqueId()
    if hasattr(raw, "getMostSignificantBits"):
        return raw
    raise TypeError(f"expected a Player, UUID or UUID string, got {player!r}")


def _to_uuid(value):
    if isinstance(value, str):
        return _UUID.fromString(value)
    if isinstance(value, Group):
        return value.raw.getId()
    return value


def run_sync(func: Callable[[], Any]) -> None:
    """
    Runs func on the server thread on the next tick. Use this from voicechat
    handlers for anything that modifies the world.
    """
    class _Task(_BukkitRunnable):
        def run(self):
            try:
                func()
            except BaseException as e:
                _report_handler_error("run_sync", func, e)

    _Task().runTask(_plugin)


# Wrappers

def _player_from_uuid(uuid) -> Union["Player", None]:
    from cadmium.player import Player
    raw = _Bukkit.getPlayer(uuid)
    return Player(raw=raw) if raw is not None else None


@dataclass(eq=False)
class VoicechatConnection:
    """A player's voicechat connection. Exists for every online player, even without the mod."""
    raw: Any

    @property
    def uuid(self):
        return self.raw.getPlayer().getUuid()

    @property
    def player(self) -> Union["Player", None]:
        """The Bukkit player, or None if they already left the server."""
        return _player_from_uuid(self.uuid)

    @property
    def installed(self) -> bool:
        """Whether the player has the voicechat mod installed."""
        return self.raw.isInstalled()

    @property
    def connected(self) -> bool:
        """Whether the player is connected to the voice server right now."""
        return self.raw.isConnected()

    @property
    def disabled(self) -> bool:
        """Whether the player has turned voicechat off on their end."""
        return self.raw.isDisabled()

    @property
    def group(self) -> Union["Group", None]:
        return _wrap_group(self.raw.getGroup())

    @group.setter
    def group(self, value: Union["Group", None]):
        self.raw.setGroup(value.raw if value is not None else None)

    @property
    def in_group(self) -> bool:
        return self.raw.isInGroup()

    def __eq__(self, other):
        return isinstance(other, VoicechatConnection) and self.uuid.equals(other.uuid)

    def __hash__(self):
        return hash(str(self.uuid))

    def __repr__(self):
        player = self.player
        return f"VoicechatConnection({player.name if player else self.uuid})"


def _wrap_connection(raw) -> Union[VoicechatConnection, None]:
    return VoicechatConnection(raw=raw) if raw is not None else None


class GroupType(Enum):
    NORMAL = "NORMAL"   # members hear each other and nobody else; others still hear them nearby
    OPEN = "OPEN"       # members hear each other and nearby non-members
    ISOLATED = "ISOLATED"  # members only hear and are heard by each other

    def _raw(self):
        return getattr(java.type("de.maxhenkel.voicechat.api.Group$Type"), self.value)

    @classmethod
    def _from_raw(cls, raw) -> "GroupType":
        Type = java.type("de.maxhenkel.voicechat.api.Group$Type")
        for member in cls:
            if getattr(Type, member.value).equals(raw):
                return member
        return cls.NORMAL


@dataclass(eq=False)
class Group:
    raw: Any

    @property
    def id(self) -> str:
        return str(self.raw.getId())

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
        return GroupType._from_raw(self.raw.getType())

    @property
    def connections(self) -> list[VoicechatConnection]:
        return [c for c in _all_connections() if c.raw.isInGroup() and c.raw.getGroup().getId().equals(self.raw.getId())]

    @property
    def players(self) -> list["Player"]:
        return [p for p in (c.player for c in self.connections) if p is not None]

    def add(self, player: PlayerLike, *, force: bool = False) -> bool:
        return join_group(player, self, force=force)

    def remove(self) -> bool:
        """Deletes the group, kicking everyone out of it."""
        return remove_group(self)

    def __contains__(self, player: PlayerLike) -> bool:
        conn = connection(player)
        return conn is not None and conn.in_group and conn.raw.getGroup().getId().equals(self.raw.getId())

    def __eq__(self, other):
        return isinstance(other, Group) and self.raw.getId().equals(other.raw.getId())

    def __hash__(self):
        return hash(self.id)

    def __repr__(self):
        return f"Group({self.name!r}, id={self.id})"


def _wrap_group(raw) -> Union[Group, None]:
    return Group(raw=raw) if raw is not None else None


# Events

class _VoicechatEvent:
    raw: Any
    cancellable = False

    @property
    def cancelled(self) -> bool:
        return self.raw.isCancelled()

    def cancel(self) -> None:
        if not self.cancellable:
            raise RuntimeError(f"{type(self).__name__} can't be cancelled")
        self.raw.cancel()


class _ConnectionEvent(_VoicechatEvent):
    @property
    def connection(self) -> Union[VoicechatConnection, None]:
        return _wrap_connection(self.raw.getConnection())

    @property
    def player(self) -> Union["Player", None]:
        conn = self.connection
        return conn.player if conn is not None else None


@dataclass
class ServerStartedEvent(_VoicechatEvent):
    """The voice server is up; the rest of this module is usable from here on."""
    raw: Any


@dataclass
class ServerStoppedEvent(_VoicechatEvent):
    raw: Any


@dataclass
class PlayerConnectedEvent(_ConnectionEvent):
    """A player connected to the voice server."""
    raw: Any


@dataclass
class PlayerDisconnectedEvent(_VoicechatEvent):
    """A player disconnected from the voice server (they may still be online)."""
    raw: Any

    @property
    def uuid(self):
        return self.raw.getPlayerUuid()

    @property
    def player(self) -> Union["Player", None]:
        return _player_from_uuid(self.uuid)


@dataclass
class PlayerStateChangedEvent(_ConnectionEvent):
    """A player toggled voicechat off/on, or connected/disconnected."""
    raw: Any

    @property
    def uuid(self):
        return self.raw.getPlayerUuid()

    @property
    def player(self) -> Union["Player", None]:
        return _player_from_uuid(self.uuid)

    @property
    def disabled(self) -> bool:
        return self.raw.isDisabled()

    @property
    def disconnected(self) -> bool:
        return self.raw.isDisconnected()


@dataclass
class _GroupEvent(_ConnectionEvent):
    raw: Any
    cancellable = True

    @property
    def group(self) -> Union[Group, None]:
        return _wrap_group(self.raw.getGroup())


@dataclass
class JoinGroupEvent(_GroupEvent):
    """A player is joining a group. Cancellable."""


@dataclass
class LeaveGroupEvent(_GroupEvent):
    """A player is leaving their group. Cancellable."""


@dataclass
class CreateGroupEvent(_GroupEvent):
    """A group is being created. connection is None if a plugin created it. Cancellable."""


@dataclass
class RemoveGroupEvent(_GroupEvent):
    """A group is being removed. Cancellable."""

    @property
    def connection(self):
        return None

    @property
    def player(self):
        return None


@dataclass
class MicrophonePacketEvent(_VoicechatEvent):
    """
    A player sent a packet of microphone audio. Cancel it to mute them for
    that packet. Fires very often - keep handlers fast.
    """
    raw: Any
    cancellable = True

    @property
    def connection(self) -> Union[VoicechatConnection, None]:
        return _wrap_connection(self.raw.getSenderConnection())

    sender_connection = connection  # backwards compat

    @property
    def player(self) -> Union["Player", None]:
        conn = self.connection
        return conn.player if conn is not None else None

    @property
    def whispering(self) -> bool:
        return self.raw.getPacket().isWhispering()

    @property
    def opus_data(self) -> bytes:
        """The Opus-encoded audio frame. Assign to replace it."""
        return bytes(b & 0xFF for b in self.raw.getPacket().getOpusEncodedData())

    @opus_data.setter
    def opus_data(self, value: bytes):
        arr = _ByteArray(len(value))
        for i, b in enumerate(value):
            arr[i] = b - 256 if b > 127 else b
        self.raw.getPacket().setOpusEncodedData(arr)


@dataclass
class VoiceDistanceEvent(_VoicechatEvent):
    """Decides how far a single microphone packet carries. Fires very often."""
    raw: Any

    @property
    def connection(self) -> Union[VoicechatConnection, None]:
        return _wrap_connection(self.raw.getSenderConnection())

    @property
    def player(self) -> Union["Player", None]:
        conn = self.connection
        return conn.player if conn is not None else None

    @property
    def whispering(self) -> bool:
        return self.raw.getPacket().isWhispering()

    @property
    def distance(self) -> float:
        return self.raw.getDistance()

    @distance.setter
    def distance(self, value: float):
        self.raw.setDistance(float(value))


class VC_EVENTS(Enum):
    server_started = "server_started"
    server_stopped = "server_stopped"
    player_connected = "player_connected"
    player_disconnected = "player_disconnected"
    player_state_changed = "player_state_changed"
    create_group = "create_group"
    remove_group = "remove_group"
    join_group = "join_group"
    leave_group = "leave_group"
    microphone_packet = "microphone_packet"
    voice_distance = "voice_distance"


_event_classes = {
    VC_EVENTS.server_started: ServerStartedEvent,
    VC_EVENTS.server_stopped: ServerStoppedEvent,
    VC_EVENTS.player_connected: PlayerConnectedEvent,
    VC_EVENTS.player_disconnected: PlayerDisconnectedEvent,
    VC_EVENTS.player_state_changed: PlayerStateChangedEvent,
    VC_EVENTS.create_group: CreateGroupEvent,
    VC_EVENTS.remove_group: RemoveGroupEvent,
    VC_EVENTS.join_group: JoinGroupEvent,
    VC_EVENTS.leave_group: LeaveGroupEvent,
    VC_EVENTS.microphone_packet: MicrophonePacketEvent,
    VC_EVENTS.voice_distance: VoiceDistanceEvent,
}

_vc_registry: dict[VC_EVENTS, list] = {}


def on(*events: VC_EVENTS):
    """
    Registers a voicechat event handler. Handlers run synchronously on
    Simple Voice Chat's threads, so they can cancel events but can't be async.
    """
    if not events:
        raise TypeError("svc.on() needs at least one VC_EVENTS member")
    for event in events:
        if not isinstance(event, VC_EVENTS):
            raise TypeError(f"svc.on() expects VC_EVENTS members, got {event!r}")

    def decorator(func):
        if is_async_callable(func):
            raise TypeError(
                f"voicechat handler {func.__name__!r} can't be async: voicechat events "
                "fire off the server thread. Use a regular function, and svc.run_sync() "
                "for anything that touches the world."
            )
        bridge = _bridge()
        bridge.attach(_dispatch)
        for event in events:
            _vc_registry.setdefault(event, []).append(func)
            bridge.subscribe(event.value)
        return func
    return decorator


def _dispatch(name: str, raw):
    event = VC_EVENTS(name)
    handlers = _vc_registry.get(event)
    if not handlers:
        return
    obj = _event_classes[event](raw)
    for handler in list(handlers):
        try:
            handler(obj)
        except BaseException as e:
            _report_handler_error(event.value, handler, e)


def _clear():
    """Called on soft reload."""
    _vc_registry.clear()
    bridge = getattr(builtins, "_svc_bridge", None)
    if bridge is not None:
        bridge.clearSubscriptions()


def _report_handler_error(label: str, handler, exc: BaseException):
    import traceback
    name = getattr(handler, "__name__", repr(handler))
    frames = traceback.extract_tb(exc.__traceback__)
    frames = [f for f in frames if "cadmium/ext/svc.py" not in f.filename]
    formatted = "".join(traceback.format_list(frames))
    formatted += f"{type(exc).__name__}: {exc}\n"
    _plugin.getComponentLogger().error(
        f"Unhandled exception in voicechat handler '{name}' for '{label}':\n{formatted}"
    )


# Connections

def connection(player: PlayerLike) -> Union[VoicechatConnection, None]:
    """The player's voicechat connection, or None if they're offline."""
    return _wrap_connection(_api().getConnectionOf(_uuid_of(player)))


def _all_connections() -> Iterator[VoicechatConnection]:
    api = _api()
    for p in _Bukkit.getOnlinePlayers():
        conn = api.getConnectionOf(p.getUniqueId())
        if conn is not None:
            yield VoicechatConnection(raw=conn)


def is_installed(player: PlayerLike) -> bool:
    """Whether the player has the voicechat mod installed."""
    conn = connection(player)
    return conn is not None and conn.installed


def is_connected(player: PlayerLike) -> bool:
    """Whether the player is connected to the voice server right now."""
    conn = connection(player)
    return conn is not None and conn.connected


def is_disabled(player: PlayerLike) -> bool:
    """Whether the player has turned voicechat off on their end."""
    conn = connection(player)
    return conn is not None and conn.disabled


def voice_distance() -> float:
    """The server's configured proximity voice distance, in blocks."""
    return _api().getVoiceChatDistance()


def players_in_range(location, radius: float) -> list["Player"]:
    """Players with an active voicechat connection within radius of a cadmium Location."""
    api = _api()
    raw_loc = getattr(location, "raw", location)
    level = api.fromServerLevel(raw_loc.getWorld())
    pos = api.createPosition(raw_loc.getX(), raw_loc.getY(), raw_loc.getZ())
    found = []
    for sp in api.getPlayersInRange(level, pos, float(radius), lambda _: True):
        p = _player_from_uuid(sp.getUuid())
        if p is not None:
            found.append(p)
    return found


# Groups

def create_group(name: str, *, password: Union[str, None] = None, persistent: bool = False,
                 hidden: bool = False, type: GroupType = GroupType.NORMAL) -> Group:
    """
    Creates a voicechat group. Non-persistent groups only appear once someone
    joins them and vanish when the last member leaves; persistent ones stick
    around until removed.
    """
    builder = (
        _api().groupBuilder()
        .setName(name)
        .setPersistent(persistent)
        .setHidden(hidden)
        .setType(type._raw())
    )
    if password is not None:
        builder = builder.setPassword(password)
    return Group(raw=builder.build())


def get_group(group_id) -> Union[Group, None]:
    """group_id may be a UUID or its string form."""
    return _wrap_group(_api().getGroup(_to_uuid(group_id)))


def get_group_by_name(name: str) -> Union[Group, None]:
    for g in _api().getGroups():
        if g.getName() == name:
            return Group(raw=g)
    return None


def get_groups() -> list[Group]:
    return [Group(raw=g) for g in _api().getGroups()]


def group_of(player: PlayerLike) -> Union[Group, None]:
    conn = connection(player)
    return conn.group if conn is not None else None


def join_group(player: PlayerLike, group: Group, *, force: bool = False) -> bool:
    """
    Puts player in group. Returns False if they're offline or already in a
    group - pass force=True to move them out of their current group instead.
    Players without the mod can be put in groups too; they just won't hear it.
    """
    conn = connection(player)
    if conn is None:
        return False
    if conn.in_group:
        if not force:
            return False
        if conn.raw.getGroup().getId().equals(group.raw.getId()):
            return True
    conn.raw.setGroup(group.raw)
    return True


def leave_group(player: PlayerLike) -> bool:
    """Removes player from their group. Returns False if they weren't in one."""
    conn = connection(player)
    if conn is None or not conn.in_group:
        return False
    conn.raw.setGroup(None)
    return True


def remove_group(group) -> bool:
    """Deletes a group (Group, UUID or UUID string), kicking everyone out of it."""
    return _api().removeGroup(_to_uuid(group))
