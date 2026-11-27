package dev.wojtmic.cadmium.tools;

import java.io.FileWriter;
import java.io.IOException;
import java.lang.reflect.*;
import java.util.*;

public class StubDumper {

    private static final String[] CLASSES = {
            "org.bukkit.Bukkit",
            "org.bukkit.Server",
            "org.bukkit.GameMode",
            "org.bukkit.Location",
            "org.bukkit.Material",
            "org.bukkit.NamespacedKey",
            "org.bukkit.Color",
            "org.bukkit.GameRule",
            "org.bukkit.Registry",
            "org.bukkit.Particle$DustOptions",
            "org.bukkit.World",
            "org.bukkit.attribute.Attribute",
            "org.bukkit.attribute.AttributeModifier",
            "org.bukkit.attribute.AttributeModifier$Operation",
            "org.bukkit.enchantments.Enchantment",
            "org.bukkit.entity.Entity",
            "org.bukkit.entity.EntityType",
            "org.bukkit.entity.LivingEntity",
            "org.bukkit.entity.Player",
            "org.bukkit.event.Event",
            "org.bukkit.event.inventory.InventoryType",
            "org.bukkit.block.Block",
            "org.bukkit.block.data.Lightable",
            "org.bukkit.scoreboard.Team",
            "org.bukkit.scoreboard.Team$Option",
            "org.bukkit.scoreboard.Team$OptionStatus",
            "org.bukkit.scoreboard.NameTagVisibility",
            "org.bukkit.inventory.EquipmentSlotGroup",
            "org.bukkit.inventory.Inventory",
            "org.bukkit.inventory.ItemFlag",
            "org.bukkit.inventory.ItemStack",
            "org.bukkit.persistence.PersistentDataType",
            "org.bukkit.scheduler.BukkitRunnable",
            "org.bukkit.util.BoundingBox",
            "org.bukkit.util.Vector",
            "io.papermc.paper.datacomponent.DataComponentType",
            "io.papermc.paper.datacomponent.DataComponentTypes",
            "java.io.File",
            "java.io.FileInputStream",
            "java.io.FileOutputStream",
            "java.net.URI",
            "java.time.Duration",
            "java.util.Date",
            "java.util.UUID",
            "net.kyori.adventure.bossbar.BossBar",
            "net.kyori.adventure.bossbar.BossBar$Color",
            "net.kyori.adventure.bossbar.BossBar$Overlay",
            "net.kyori.adventure.bossbar.BossBar$Flag",
            "net.kyori.adventure.resource.ResourcePackInfo",
            "net.kyori.adventure.resource.ResourcePackRequest",
            "net.kyori.adventure.text.minimessage.MiniMessage",
            "net.kyori.adventure.title.Title",
            "net.kyori.adventure.title.Title$Times",

            "org.bukkit.event.entity.EntityDeathEvent",
            "org.bukkit.event.entity.EntityDamageEvent",
            "org.bukkit.event.player.PlayerInteractEntityEvent",
            "org.bukkit.event.player.PlayerInteractEvent",
            "org.bukkit.event.player.PlayerMoveEvent",
            "io.papermc.paper.event.entity.EntityKnockbackEvent",
            "io.papermc.paper.event.entity.EntityPushedByEntityAttackEvent",
            "io.papermc.paper.event.entity.EntityDamageItemEvent",
            "io.papermc.paper.event.player.AsyncChatEvent",
            "org.bukkit.event.player.PlayerJoinEvent",
            "org.bukkit.event.player.PlayerQuitEvent",
            "org.bukkit.event.entity.PlayerDeathEvent",
            "org.bukkit.event.player.PlayerCommandPreprocessEvent",
            "org.bukkit.event.entity.EntitySpawnEvent",
            "org.bukkit.event.player.PlayerFishEvent",
            "org.bukkit.event.player.PlayerFishEvent$State",
            "org.bukkit.event.player.PlayerGameModeChangeEvent",
            "org.bukkit.event.entity.FoodLevelChangeEvent",
            "org.bukkit.event.entity.ProjectileHitEvent",
            "org.bukkit.event.block.BlockBreakEvent",
            "org.bukkit.event.block.BlockPlaceEvent",
            "org.bukkit.event.block.BlockPhysicsEvent",
            "org.bukkit.event.block.BlockFadeEvent",
            "org.bukkit.block.BlockState",
            "org.bukkit.event.entity.EntityRegainHealthEvent",
            "org.bukkit.event.entity.EntityInteractEvent",
            "org.bukkit.event.entity.EntityRegainHealthEvent$RegainReason",
            "io.papermc.paper.event.player.AsyncPlayerSpawnLocationEvent",
            "org.bukkit.event.inventory.InventoryClickEvent",
            "org.bukkit.event.player.PlayerDropItemEvent",
            "org.bukkit.event.player.PlayerSwapHandItemsEvent",
            "org.bukkit.event.player.PlayerAdvancementDoneEvent",
            "org.bukkit.event.player.PlayerChangedWorldEvent",

            // Simple Voice Chat (optional soft-dependency; skipped if not installed)
            "de.maxhenkel.voicechat.api.VoicechatPlugin",
            "de.maxhenkel.voicechat.api.BukkitVoicechatService",
            "de.maxhenkel.voicechat.api.Group",
            "de.maxhenkel.voicechat.api.Group$Type",
            "de.maxhenkel.voicechat.api.VoicechatConnection",
            "de.maxhenkel.voicechat.api.events.PlayerConnectedEvent",
            "de.maxhenkel.voicechat.api.events.PlayerDisconnectedEvent",
            "de.maxhenkel.voicechat.api.events.JoinGroupEvent",
            "de.maxhenkel.voicechat.api.events.LeaveGroupEvent",
            "de.maxhenkel.voicechat.api.events.MicrophonePacketEvent",
            "de.maxhenkel.voicechat.api.VoicechatServerApi",
            "de.maxhenkel.voicechat.api.events.VoicechatServerStartedEvent",
            "de.maxhenkel.voicechat.api.events.VoicechatServerStoppedEvent",
            "de.maxhenkel.voicechat.api.events.PlayerStateChangedEvent",
            "de.maxhenkel.voicechat.api.events.CreateGroupEvent",
            "de.maxhenkel.voicechat.api.events.RemoveGroupEvent",
            "de.maxhenkel.voicechat.api.events.VoiceDistanceEvent",
            "de.maxhenkel.voicechat.api.packets.MicrophonePacket",

            // FastBoard / WorldEdit / PlaceholderAPI (optional soft-dependencies)
            "fr.mrmicky.fastboard.adventure.FastBoard",
            "com.sk89q.worldedit.WorldEdit",
            "com.sk89q.worldedit.bukkit.BukkitAdapter",
            "com.sk89q.worldedit.extension.factory.parser.ParserContext",
            "com.sk89q.worldedit.extent.clipboard.BlockArrayClipboard",
            "com.sk89q.worldedit.extent.clipboard.io.BuiltInClipboardFormat",
            "com.sk89q.worldedit.extent.clipboard.io.ClipboardFormats",
            "com.sk89q.worldedit.function.operation.ForwardExtentCopy",
            "com.sk89q.worldedit.function.operation.Operations",
            "com.sk89q.worldedit.math.BlockVector3",
            "com.sk89q.worldedit.regions.CuboidRegion",
            "com.sk89q.worldedit.session.ClipboardHolder",
    };

    public static void dump(String outputPath) throws IOException {
        StringBuilder json = new StringBuilder("{\"classes\":[");
        boolean firstClass = true;

        for (String className : CLASSES) {
            Class<?> cls;
            try {
                cls = Class.forName(className);
            } catch (ClassNotFoundException e) {
                System.err.println("SKIP (not found): " + className);
                continue;
            }

            if (!firstClass) json.append(",");
            firstClass = false;

            json.append("{");
            json.append("\"name\":\"").append(escape(cls.getName())).append("\",");
            json.append("\"is_enum\":").append(cls.isEnum()).append(",");
            json.append("\"is_interface\":").append(cls.isInterface()).append(",");

            Class<?> sup = cls.getSuperclass();
            json.append("\"superclass\":");
            json.append(sup != null && sup != Object.class ? "\"" + escape(sup.getName()) + "\"" : "null");
            json.append(",");

            json.append("\"interfaces\":[");
            Class<?>[] ifaces = cls.getInterfaces();
            for (int i = 0; i < ifaces.length; i++) {
                if (i > 0) json.append(",");
                json.append("\"").append(escape(ifaces[i].getName())).append("\"");
            }
            json.append("],");

            json.append("\"enum_constants\":[");
            if (cls.isEnum()) {
                Object[] constants = cls.getEnumConstants();
                for (int i = 0; i < constants.length; i++) {
                    if (i > 0) json.append(",");
                    json.append("\"").append(escape(((Enum<?>) constants[i]).name())).append("\"");
                }
            }
            json.append("],");

            json.append("\"methods\":[");
            boolean firstMethod = true;
            Set<String> seen = new HashSet<>();
            for (Method m : cls.getMethods()) {
                if (m.getDeclaringClass() == Object.class) continue;
                if (!Modifier.isPublic(m.getModifiers())) continue;
                if (m.isBridge() || m.isSynthetic()) continue;
                String sig = m.getName() + Arrays.toString(m.getParameterTypes());
                if (!seen.add(sig)) continue;

                if (!firstMethod) json.append(",");
                firstMethod = false;

                json.append("{");
                json.append("\"name\":\"").append(escape(m.getName())).append("\",");
                json.append("\"return_type\":\"").append(escape(typeName(m.getGenericReturnType()))).append("\",");
                json.append("\"static\":").append(Modifier.isStatic(m.getModifiers())).append(",");
                json.append("\"varargs\":").append(m.isVarArgs()).append(",");
                json.append("\"params\":[");
                Type[] ptypes = m.getGenericParameterTypes();
                Parameter[] params = m.getParameters();
                for (int i = 0; i < ptypes.length; i++) {
                    if (i > 0) json.append(",");
                    json.append("{\"type\":\"").append(escape(typeName(ptypes[i]))).append("\"");
                    if (i < params.length && params[i].isNamePresent()) {
                        json.append(",\"name\":\"").append(escape(params[i].getName())).append("\"");
                    }
                    json.append("}");
                }
                json.append("]");
                json.append("}");
            }
            json.append("],");

            json.append("\"constructors\":[");
            boolean firstCtor = true;
            for (Constructor<?> c : cls.getConstructors()) {
                if (c.isSynthetic()) continue;
                if (!firstCtor) json.append(",");
                firstCtor = false;
                json.append("{\"params\":[");
                Type[] ctypes = c.getGenericParameterTypes();
                Parameter[] cparams = c.getParameters();
                for (int i = 0; i < ctypes.length; i++) {
                    if (i > 0) json.append(",");
                    json.append("{\"type\":\"").append(escape(typeName(ctypes[i]))).append("\"");
                    if (i < cparams.length && cparams[i].isNamePresent()) {
                        json.append(",\"name\":\"").append(escape(cparams[i].getName())).append("\"");
                    }
                    json.append("}");
                }
                json.append("],\"varargs\":").append(c.isVarArgs()).append("}");
            }
            json.append("],");

            json.append("\"fields\":[");
            boolean firstField = true;
            for (Field f : cls.getFields()) {
                if (f.getDeclaringClass() == Object.class) continue;
                if (!firstField) json.append(",");
                firstField = false;
                json.append("{");
                json.append("\"name\":\"").append(escape(f.getName())).append("\",");
                json.append("\"type\":\"").append(escape(typeName(f.getGenericType()))).append("\",");
                json.append("\"static\":").append(Modifier.isStatic(f.getModifiers()));
                json.append("}");
            }
            json.append("]");

            json.append("}");
        }
        json.append("]}");

        try (FileWriter w = new FileWriter(outputPath)) {
            w.write(json.toString());
        }
    }

    private static String typeName(Type t) {
        if (t instanceof Class<?> c) {
            if (c.isArray()) return typeName(c.getComponentType()) + "[]";
            return c.getName();
        }
        if (t instanceof ParameterizedType pt) {
            return typeName(pt.getRawType());
        }
        return t.getTypeName();
    }

    private static String escape(String s) {
        return s.replace("\\", "\\\\").replace("\"", "\\\"");
    }
}