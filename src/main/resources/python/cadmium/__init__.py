from enum import Enum
from cadmium.event import *
from cadmium.player import *
from cadmium.command import *
from cadmium.location import *
from cadmium.block import *
from cadmium.data import *
from cadmium.utils import *
from cadmium.inventory import *
from cadmium.schedule import *
from cadmium.event import *
from cadmium.entity import *
from cadmium.living_entity import *
from cadmium.virtual_inventory import *
from cadmium._async import is_async_callable
from cadmium.vector import *
from cadmium.server import *
from cadmium.world import *
from cadmium.team import *
from cadmium.bossbar import *
from cadmium._lifecycle import LifecycleEvent, lifecycle
import builtins

class EVENTS(Enum):
    player_join = "player_join"
    player_quit = "player_quit"
    player_death = "player_death"
    block_break = "block_break"
    block_place = "block_place"
    chat = "chat"
    entity_death = "entity_death"
    entity_damage = "entity_damage"
    player_interact_entity = "player_interact_entity"
    entity_knockback = "entity_knockback"
    entity_pushed_by_entity_attack = "entity_pushed_by_entity_attack"
    player_move = "player_move"
    item_damage_event = "entity_damage_item_event"
    player_interact = "player_interact"
    inventory_click = "inventory_click"
    player_drop_item = "player_drop_item"
    player_swap_hand_items = "player_swap_hand_items"
    command = "command"
    entity_spawn = "entity_spawn"
    player_fish = "player_fish"
    player_gamemode_change = "player_gamemode_change"
    food_level_change = "food_level_change"
    projectile_hit = "projectile_hit"
    block_physics = "block_physics"
    advancement_done = "advancement_done"

_registry: dict[EVENTS, list] = {}


def on(*events: EVENTS):
    def decorator(func):
        for event in events:
            _registry.setdefault(event, []).append(func)
        return func
    return decorator

_event_classes = {
    EVENTS.player_join: PlayerJoinEvent,
    EVENTS.player_quit: PlayerQuitEvent,
    EVENTS.command: CommandEvent,
    EVENTS.block_break: BlockBreakEvent,
    EVENTS.block_place: BlockPlaceEvent,
    EVENTS.entity_spawn: EntitySpawnEvent,
    EVENTS.player_fish: PlayerFishEvent,
    EVENTS.player_gamemode_change: PlayerGameModeChangeEvent,
    EVENTS.food_level_change: FoodLevelChangeEvent,
    EVENTS.entity_death: EntityDeathEvent,
    EVENTS.player_death: PlayerDeathEvent,
    EVENTS.entity_damage: EntityDamageEvent,
    EVENTS.player_interact_entity: PlayerInteractEntityEvent,
    EVENTS.entity_knockback: EntityKnockbackEvent,
    EVENTS.entity_pushed_by_entity_attack: EntityPushedByEntityAttackEvent,
    EVENTS.chat: ChatEvent,
    EVENTS.player_move: PlayerMoveEvent,
    EVENTS.item_damage_event: EntityDamageEvent,
    EVENTS.player_interact: PlayerInteractEvent,
    EVENTS.inventory_click: InventoryClickEvent,
    EVENTS.player_drop_item: PlayerDropItemEvent,
    EVENTS.player_swap_hand_items: PlayerSwapHandItemsEvent,
    EVENTS.projectile_hit: ProjectileHitEvent,
    EVENTS.block_physics: BlockPhysicsEvent,
    EVENTS.advancement_done: PlayerAdvancementDoneEvent
}

def _has_coroutine_manager():
    return hasattr(builtins, "_coroutine_manager")

def _dispatch(event: EVENTS, raw):
    cls = _event_classes.get(event)
    obj = cls(raw) if cls else Event(raw=raw)

    if event is EVENTS.player_quit and obj.player is not None:
        from cadmium.fastboard import _clear
        _clear(obj.player)

    if _has_coroutine_manager():
        _coroutine_manager.notify_event(event.value, obj)

    for handler in _registry.get(event, []):
        if is_async_callable(handler):
            if not _has_coroutine_manager():
                raise RuntimeError(
                    f"async handler {handler!r} registered but no coroutine "
                    "manager is available - this is a Cadmium internal error"
                )
            near = getattr(obj.player, "raw", None) if getattr(obj, "player", None) else None
            _coroutine_manager.start(handler, obj, near)
        else:
            try:
                handler(obj)
            except BaseException as e:
                _report_handler_error(event, handler, e)

def _report_handler_error(event, handler, exc: BaseException):
    import traceback
    name = getattr(handler, "__name__", repr(handler))
    frames = traceback.extract_tb(exc.__traceback__)
    frames = [f for f in frames if "cadmium/__init__.py" not in f.filename]
    formatted = "".join(traceback.format_list(frames))
    formatted += f"{type(exc).__name__}: {exc}\n"

    _plugin.getComponentLogger().error(
        f"Unhandled exception in handler '{name}' for event '{event.value}':\n{formatted}"
    )