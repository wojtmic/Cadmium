package dev.wojtmic.cadmium;

import io.papermc.paper.event.entity.EntityDamageItemEvent;
import io.papermc.paper.event.player.AsyncPlayerSpawnLocationEvent;
import org.bukkit.event.Event;
import org.bukkit.event.EventHandler;
import org.bukkit.event.EventPriority;
import org.bukkit.event.HandlerList;
import org.bukkit.event.Listener;
import org.bukkit.event.block.BlockBreakEvent;
import org.bukkit.event.block.BlockFadeEvent;
import org.bukkit.event.block.BlockPhysicsEvent;
import org.bukkit.event.block.BlockPlaceEvent;
import org.bukkit.event.inventory.InventoryClickEvent;
import org.bukkit.event.player.PlayerDropItemEvent;
import org.bukkit.event.player.PlayerSwapHandItemsEvent;
import io.papermc.paper.event.player.AsyncChatEvent;
import org.bukkit.event.entity.EntityDamageEvent;
import org.bukkit.event.entity.EntityDeathEvent;
import org.bukkit.event.entity.EntityInteractEvent;
import org.bukkit.event.entity.EntityRegainHealthEvent;
import org.bukkit.event.entity.EntitySpawnEvent;
import org.bukkit.event.entity.FoodLevelChangeEvent;
import org.bukkit.event.entity.PlayerDeathEvent;
import org.bukkit.event.entity.ProjectileHitEvent;
import org.bukkit.event.player.*;
import org.bukkit.plugin.Plugin;
import org.graalvm.polyglot.Context;
import org.graalvm.polyglot.Value;
import io.papermc.paper.event.entity.EntityKnockbackEvent;
import io.papermc.paper.event.entity.EntityPushedByEntityAttackEvent;

import java.util.HashSet;
import java.util.Set;

public class Bridge implements Listener {

    private final Plugin plugin;
    private final Value dispatch;
    private final Value dispatchRaw;
    private final Value eventsEnum;

    // separate listener so raw registrations can be dropped on soft reload
    // without unregistering the built-in handlers above
    private final Listener rawListener = new Listener() {};
    private final Set<Class<?>> rawRegistered = new HashSet<>();

    public Bridge(Context context, Plugin plugin) {
        this.plugin = plugin;
        Value cadmium = context.eval("python", "import cadmium; cadmium");
        this.dispatch = cadmium.getMember("_dispatch");
        this.dispatchRaw = cadmium.getMember("_dispatch_raw");
        this.eventsEnum = cadmium.getMember("EVENTS");
    }

    private void dispatch(String eventName, Object event) {
        Value enumValue = eventsEnum.getMember(eventName);
        if (enumValue == null) {
            throw new IllegalStateException(
                    "Cadmium internal error: Bridge dispatched event name '" + eventName
                            + "' but cadmium.EVENTS has no matching member. Add it to the EVENTS "
                            + "enum in cadmium/__init__.py.");
        }
        dispatch.execute(enumValue, event);
    }

    /**
     * Registers a listener for an arbitrary Bukkit event class (used by cadmium.on_raw).
     * Returns the class name, which Python uses as the registry key.
     */
    public String registerRaw(Value type) {
        Object host = type.isHostObject() ? type.asHostObject() : null;
        if (!(host instanceof Class<?> cls)) {
            throw new IllegalArgumentException("on_raw expects a Java class (from java.type), got " + type);
        }
        if (!Event.class.isAssignableFrom(cls)) {
            throw new IllegalArgumentException(cls.getName() + " is not a Bukkit event");
        }
        @SuppressWarnings("unchecked")
        Class<? extends Event> eventClass = (Class<? extends Event>) cls;
        String name = eventClass.getName();
        if (rawRegistered.add(eventClass)) {
            // subclasses sharing a HandlerList also reach this executor, so filter by type
            plugin.getServer().getPluginManager().registerEvent(
                    eventClass, rawListener, EventPriority.NORMAL,
                    (listener, event) -> {
                        if (eventClass.isInstance(event)) dispatchRaw.execute(name, event);
                    },
                    plugin);
        }
        return name;
    }

    public void clearRaw() {
        HandlerList.unregisterAll(rawListener);
        rawRegistered.clear();
    }

    public void unregister() {
        HandlerList.unregisterAll(this);
        clearRaw();
    }

    @EventHandler
    public void onPlayerJoin(PlayerJoinEvent event) {
        dispatch("player_join", event);
    }

    @EventHandler
    public void onPlayerQuit(PlayerQuitEvent event) {
        dispatch("player_quit", event);
    }

    @EventHandler
    public void onPlayerDeath(PlayerDeathEvent event) {
        dispatch("player_death", event);
    }

    @EventHandler
    public void onBlockBreak(BlockBreakEvent event) {
        dispatch("block_break", event);
    }

    @EventHandler
    public void onBlockPlace(BlockPlaceEvent event) {
        dispatch("block_place", event);
    }

    @EventHandler
    public void onChat(AsyncChatEvent event) {
        dispatch("chat", event);
    }

    @EventHandler
    public void onEntityDeath(EntityDeathEvent event) {
        dispatch("entity_death", event);
    }

    @EventHandler
    public void onEntityDamage(EntityDamageEvent event) {
        dispatch("entity_damage", event);
    }

    @EventHandler
    public void onPlayerInteractEntity(PlayerInteractEntityEvent event) {
        dispatch("player_interact_entity", event);
    }

    @EventHandler
    public void onEntityKnockback(EntityKnockbackEvent event) {
        dispatch("entity_knockback", event);
    }

    @EventHandler
    public void onEntityPushedByEntityAttack(EntityPushedByEntityAttackEvent event) {
        dispatch("entity_pushed_by_entity_attack", event);
    }

    @EventHandler
    public void onPlayerMove(PlayerMoveEvent event) {
        dispatch("player_move", event);
    }

    @EventHandler
    public void onItemDamage(EntityDamageItemEvent event) {
        dispatch("entity_damage_item_event", event);
    }

    @EventHandler
    public void onPlayerInteract(PlayerInteractEvent event) {
        dispatch("player_interact", event);
    }

    @EventHandler
    public void onPlayerCommandPreprocess(PlayerCommandPreprocessEvent event) {
        dispatch("command", event);
    }

    @EventHandler
    public void onEntitySpawn(EntitySpawnEvent event) {
        dispatch("entity_spawn", event);
    }

    @EventHandler
    public void onPlayerFish(PlayerFishEvent event) {
        dispatch("player_fish", event);
    }

    @EventHandler
    public void onPlayerGameModeChange(PlayerGameModeChangeEvent event) {
        dispatch("player_gamemode_change", event);
    }

    @EventHandler
    public void onInventoryClick(InventoryClickEvent event) {
        dispatch("inventory_click", event);
    }

    @EventHandler
    public void onPlayerDropItem(PlayerDropItemEvent event) {
        dispatch("player_drop_item", event);
    }

    @EventHandler
    public void onPlayerSwapHandItems(PlayerSwapHandItemsEvent event) {
        dispatch("player_swap_hand_items", event);
    }

    @EventHandler
    public void onProjectileHit(ProjectileHitEvent event) {
        dispatch("projectile_hit", event);
    }

    @EventHandler
    public void onBlockPhysics(BlockPhysicsEvent event) {
        dispatch("block_physics", event);
    }

    @EventHandler
    public void onBlockFade(BlockFadeEvent event) {
        dispatch("block_fade", event);
    }

    @EventHandler
    public void onEntityRegainHealth(EntityRegainHealthEvent event) {
        dispatch("entity_regain_health", event);
    }

    @EventHandler
    public void onEntityInteract(EntityInteractEvent event) {
        dispatch("entity_interact", event);
    }

    @EventHandler
    public void onAsyncPlayerSpawnLocation(AsyncPlayerSpawnLocationEvent event) {
        dispatch("player_spawn_location", event);
    }

    @EventHandler
    public void onPlayerAdvancementDone(PlayerAdvancementDoneEvent event) {
        dispatch("advancement_done", event);
    }

    @EventHandler
    public void onPlayerChangedWorld(PlayerChangedWorldEvent event) {
        dispatch("player_changed_world", event);
    }

    @EventHandler
    public void onFoodLevelChange(FoodLevelChangeEvent event) {
        dispatch("food_level_change", event);
    }
}