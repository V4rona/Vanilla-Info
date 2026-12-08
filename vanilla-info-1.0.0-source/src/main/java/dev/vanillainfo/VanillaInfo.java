package dev.vanillainfo;

import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.rendering.v1.hud.HudElementRegistry;
import net.fabricmc.fabric.api.client.rendering.v1.hud.VanillaHudElements;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.gui.DrawContext;
import net.minecraft.client.render.RenderTickCounter;
import net.minecraft.util.Identifier;
import net.minecraft.util.math.BlockPos;

public final class VanillaInfo implements ClientModInitializer {
    private int fps = -1, x, y, z;
    private long day = Long.MIN_VALUE;
    private String fpsText = "", coordsText = "", dayText = "";
    private int dayWidth;
    private boolean ready;

    @Override public void onInitializeClient() {
        ClientTickEvents.END_CLIENT_TICK.register(this::update);
        HudElementRegistry.attachElementBefore(VanillaHudElements.CHAT,
                Identifier.of("vanillainfo", "indicators"), this::render);
    }

    private void update(MinecraftClient client) {
        if (client.world == null || client.player == null) { ready = false; return; }
        int currentFps = client.getCurrentFps();
        if (!ready || fps != currentFps) {
            fps = currentFps;
            fpsText = fps + " FPS";
        }
        BlockPos p = client.player.getBlockPos();
        if (!ready || x != p.getX() || y != p.getY() || z != p.getZ()) {
            x = p.getX(); y = p.getY(); z = p.getZ();
            coordsText = "X " + x + "  Y " + y + "  Z " + z;
        }
        long currentDay = Math.floorDiv(client.world.getTimeOfDay(), 24000L) + 1;
        if (!ready || day != currentDay) {
            day = currentDay;
            dayText = "Day " + day;
            dayWidth = client.textRenderer.getWidth(dayText);
        }
        ready = true;
    }

    private void render(DrawContext context, RenderTickCounter ticks) {
        MinecraftClient client = MinecraftClient.getInstance();
        if (!ready || client.world == null || client.player == null || client.options.hudHidden) return;
        context.drawTextWithShadow(client.textRenderer, fpsText, 4, 4, 0xFFFFFFFF);
        context.drawTextWithShadow(client.textRenderer, coordsText, 4, 15, 0xFFFFFFFF);
        context.drawTextWithShadow(client.textRenderer, dayText,
                (context.getScaledWindowWidth() - dayWidth) / 2,
                context.getScaledWindowHeight() - 74, 0xFFFFFFFF);
    }
}
