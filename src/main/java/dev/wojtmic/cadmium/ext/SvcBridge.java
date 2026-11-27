package dev.wojtmic.cadmium.ext;

import de.maxhenkel.voicechat.api.BukkitVoicechatService;
import de.maxhenkel.voicechat.api.VoicechatApi;
import de.maxhenkel.voicechat.api.VoicechatPlugin;
import de.maxhenkel.voicechat.api.VoicechatServerApi;
import de.maxhenkel.voicechat.api.events.CreateGroupEvent;
import de.maxhenkel.voicechat.api.events.Event;
import de.maxhenkel.voicechat.api.events.EventRegistration;
import de.maxhenkel.voicechat.api.events.JoinGroupEvent;
import de.maxhenkel.voicechat.api.events.LeaveGroupEvent;
import de.maxhenkel.voicechat.api.events.MicrophonePacketEvent;
import de.maxhenkel.voicechat.api.events.PlayerConnectedEvent;
import de.maxhenkel.voicechat.api.events.PlayerDisconnectedEvent;
import de.maxhenkel.voicechat.api.events.PlayerStateChangedEvent;
import de.maxhenkel.voicechat.api.events.RemoveGroupEvent;
import de.maxhenkel.voicechat.api.events.VoiceDistanceEvent;
import de.maxhenkel.voicechat.api.events.VoicechatServerStartedEvent;
import de.maxhenkel.voicechat.api.events.VoicechatServerStoppedEvent;
import org.bukkit.plugin.Plugin;
import org.graalvm.polyglot.Value;

import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Consumer;
import java.util.logging.Level;
import java.util.logging.Logger;

/**
 * The single VoicechatPlugin Cadmium registers with Simple Voice Chat.
 *
 * SVC only initializes plugins registered during onEnable and has no way to
 * unregister one, so this lives for the whole server lifetime and forwards
 * events to whichever Python context is currently attached. Events nobody
 * subscribed to never enter Python, which matters for microphone packets.
 *
 * Only touch this class after checking that the voicechat plugin is present,
 * otherwise loading it fails with NoClassDefFoundError.
 */
public final class SvcBridge implements VoicechatPlugin {

    private final Logger logger;
    private final Set<String> subscribed = ConcurrentHashMap.newKeySet();
    private volatile VoicechatServerApi api;
    private volatile Value dispatcher;

    private SvcBridge(Logger logger) {
        this.logger = logger;
    }

    /** Registers with SVC. Returns null if its service isn't available. */
    public static SvcBridge register(Plugin cadmium) {
        BukkitVoicechatService service = cadmium.getServer().getServicesManager().load(BukkitVoicechatService.class);
        if (service == null) return null;
        SvcBridge bridge = new SvcBridge(cadmium.getLogger());
        service.registerPlugin(bridge);
        return bridge;
    }

    @Override
    public String getPluginId() {
        return "cadmium";
    }

    @Override
    public void initialize(VoicechatApi api) {
        if (api instanceof VoicechatServerApi serverApi) this.api = serverApi;
    }

    @Override
    public void registerEvents(EventRegistration registration) {
        on(registration, VoicechatServerStartedEvent.class, "server_started");
        on(registration, VoicechatServerStoppedEvent.class, "server_stopped");
        on(registration, PlayerConnectedEvent.class, "player_connected");
        on(registration, PlayerDisconnectedEvent.class, "player_disconnected");
        on(registration, PlayerStateChangedEvent.class, "player_state_changed");
        on(registration, CreateGroupEvent.class, "create_group");
        on(registration, RemoveGroupEvent.class, "remove_group");
        on(registration, JoinGroupEvent.class, "join_group");
        on(registration, LeaveGroupEvent.class, "leave_group");
        on(registration, MicrophonePacketEvent.class, "microphone_packet");
        on(registration, VoiceDistanceEvent.class, "voice_distance");
    }

    private <T extends Event> void on(EventRegistration registration, Class<T> type, String name) {
        // the server API is also handed to every server event; grab it in case
        // initialize() ran before the server side was up
        Consumer<T> handler = event -> {
            if (api == null && event instanceof de.maxhenkel.voicechat.api.events.ServerEvent se) {
                api = se.getVoicechat();
            }
            fire(name, event);
        };
        registration.registerEvent(type, handler);
    }

    private void fire(String name, Object event) {
        Value d = dispatcher;
        if (d == null || !subscribed.contains(name)) return;
        try {
            d.execute(name, event);
        } catch (Exception e) {
            // a closed/closing context during hard reload lands here too
            if (dispatcher == d) {
                logger.log(Level.WARNING, "Cadmium voicechat dispatch failed for '" + name + "'", e);
            }
        }
    }

    // called from Python

    public void attach(Value dispatcher) {
        this.dispatcher = dispatcher;
    }

    public void subscribe(String event) {
        subscribed.add(event);
    }

    public void clearSubscriptions() {
        subscribed.clear();
    }

    /** The server API, or null if SVC hasn't started its voice server yet. */
    public VoicechatServerApi getApi() {
        return api;
    }

    // called from Java when a Python context goes away

    public void detach() {
        dispatcher = null;
        subscribed.clear();
    }
}
