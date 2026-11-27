package dev.wojtmic.cadmium;

import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.minimessage.MiniMessage;
import org.bukkit.Bukkit;
import org.bukkit.command.Command;
import org.bukkit.command.CommandMap;
import org.bukkit.command.CommandSender;

import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.logging.Logger;

import static dev.wojtmic.cadmium.Cadmium.namespacePrefix;

public class CommandManager {

    private final CommandMap commandMap;
    private final Map<String, CadmiumCommand> registered = new HashMap<>();
    private final Logger logger;

    private Set<String> reloadPending = null;
    private boolean structuralChange = false;

    private volatile boolean reloading = false;

    public CommandManager(Logger logger) {
        this.logger = logger;
        this.commandMap = Bukkit.getCommandMap();
    }

    public interface Executor {
        void execute(CommandSender sender, String label, String[] args);
    }

    public interface Completer {
        List<String> complete(CommandSender sender, String label, String[] args);
    }

    public void startReload() {
        reloadPending = new HashSet<>(registered.keySet());
        structuralChange = false;
        reloading = true;
        for (CadmiumCommand cmd : registered.values()) {
            cmd.executor = null;
            cmd.completer = null;
        }
    }

    public void register(String name, org.graalvm.polyglot.Value pyExecutor, org.graalvm.polyglot.Value pyCompleter) {
        register(name, pyExecutor, pyCompleter, null);
    }

    public void register(String name, org.graalvm.polyglot.Value pyExecutor, org.graalvm.polyglot.Value pyCompleter,
                         String permission) {
        if (commandMap == null) {
            logger.severe("Cannot register command '" + name + "': command map unavailable.");
            return;
        }

        String key = name.toLowerCase(Locale.ROOT);
        Executor executor = pyExecutor.as(Executor.class);
        Completer completer = (pyCompleter != null && !pyCompleter.isNull())
                ? pyCompleter.as(Completer.class)
                : null;
        String perm = (permission == null || permission.isEmpty()) ? null : permission;

        if (reloadPending != null) {
            reloadPending.remove(key);
        }

        CadmiumCommand existing = registered.get(key);
        if (existing != null) {
            existing.executor = executor;
            existing.completer = completer;
            if (!java.util.Objects.equals(existing.getPermission(), perm)) {
                // Clients cache the command tree, so a permission change needs a resync.
                existing.setPermission(perm);
                structuralChange = true;
            }
            return;
        }

        CadmiumCommand cmd = new CadmiumCommand(name, executor, completer);
        // Paper builds the Brigadier node's requirement from testPermissionSilent, so
        // senders without this permission won't see the command in the tree at all.
        cmd.setPermission(perm);
        commandMap.register(namespacePrefix, cmd);
        registered.put(key, cmd);
        structuralChange = true;
    }

    public boolean finishReload() {
        reloading = false;
        if (reloadPending == null) return false;
        for (String name : reloadPending) {
            CadmiumCommand existing = registered.remove(name);
            if (existing != null) {
                removeFromMap(existing);
                structuralChange = true;
            }
        }
        reloadPending = null;
        boolean changed = structuralChange;
        structuralChange = false;
        return changed;
    }

    public void unregister(String name) {
        CadmiumCommand existing = registered.remove(name.toLowerCase(Locale.ROOT));
        if (existing == null) return;
        removeFromMap(existing);
    }

    public void unregisterAll() {
        for (String name : List.copyOf(registered.keySet())) {
            unregister(name);
        }
    }

    private void removeFromMap(CadmiumCommand cmd) {
        cmd.unregister(commandMap);

        if (commandMap == null) return;
        Map<String, Command> known;
        try {
            known = commandMap.getKnownCommands();
        } catch (Throwable t) {
            logger.warning("Could not access known commands, '" + cmd.getName()
                    + "' may linger until restart: " + t);
            return;
        }
        if (known == null) return;

        String prefix = namespacePrefix.toLowerCase(Locale.ROOT) + ":";
        removeIfSame(known, cmd.getName().toLowerCase(Locale.ROOT), prefix, cmd);
        for (String alias : cmd.getAliases()) {
            removeIfSame(known, alias.toLowerCase(Locale.ROOT), prefix, cmd);
        }
    }

    private void removeIfSame(Map<String, Command> known, String label, String prefix, CadmiumCommand cmd) {
        known.remove(label, cmd);
        known.remove(prefix + label, cmd);
    }

    private class CadmiumCommand extends Command {
        volatile Executor executor;
        volatile Completer completer;

        protected CadmiumCommand(String name, Executor executor, Completer completer) {
            super(name);
            this.executor = executor;
            this.completer = completer;
        }

        @Override
        public boolean execute(CommandSender sender, String label, String[] args) {
            Executor e = this.executor;
            if (e == null) {
                Component msg = reloading
                        ? MiniMessage.miniMessage().deserialize(
                        "[<#FFD93D>Cadmium</#FFD93D>] <gold>This command is currently reloading, please try again.")
                        : MiniMessage.miniMessage().deserialize(
                        "[<#FFD93D>Cadmium</#FFD93D>] <red>This command failed to load. "
                                + "Check the console and run <white>/cad reload</white>.");
                sender.sendMessage(msg);
                return true;
            }
            e.execute(sender, label, args);
            return true;
        }

        @Override
        public List<String> tabComplete(CommandSender sender, String alias, String[] args) {
            Completer c = this.completer;
            if (c == null) return List.of();
            List<String> result = c.complete(sender, alias, args);
            return result == null ? List.of() : result;
        }
    }
}